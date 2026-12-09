"""Klien kecil untuk penyedia AI dengan endpoint kompatibel OpenAI (POST {AI_BASE_URL}/chat/completions), saat ini Gemini.

Aturan keamanan:
- API key hanya dibaca dari Settings (AI_API_KEY atau GEMINI_API_KEY di backend/.env) dan hanya dipakai di header Authorization.
- Isi balasan galat dari penyedia AI tidak pernah diteruskan ke klien; hanya jenis galat yang dicatat di log server.
- Yang dikirim ke penyedia AI hanya teks pesan. Kode siswa dan kode kelas tidak dikirim.
"""

import logging
from dataclasses import dataclass

import httpx

from .config import Settings

logger = logging.getLogger(__name__)


class AIError(Exception):
    """Galat internal. `kind` dipetakan ke status HTTP di router; pesannya aman ditampilkan."""

    def __init__(self, kind: str, upstream_status: int | None = None) -> None:
        super().__init__(kind)
        self.kind = kind  # "not_configured" | "timeout" | "rate_limited" | "upstream"
        self.upstream_status = upstream_status


@dataclass(frozen=True)
class ChatResult:
    reply: str
    model: str


class AIClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None:
        self._settings = settings
        self._transport = transport  # diisi MockTransport saat tes; None = jaringan sungguhan

    @property
    def configured(self) -> bool:
        return bool(self._settings.ai_api_key.get_secret_value().strip())

    def chat(self, messages: list[dict[str, str]]) -> ChatResult:
        if not self.configured:
            raise AIError("not_configured")

        s = self._settings
        payload = {
            "model": s.ai_model,
            "messages": messages,
            "max_tokens": s.ai_max_tokens,
            "temperature": s.ai_temperature,
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {s.ai_api_key.get_secret_value().strip()}",
            "Content-Type": "application/json",
        }
        url = s.ai_base_url.rstrip("/") + "/chat/completions"

        try:
            with httpx.Client(transport=self._transport, timeout=s.ai_timeout) as client:
                resp = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException:
            logger.warning("AI: timeout setelah %ss", s.ai_timeout)
            raise AIError("timeout") from None
        except httpx.HTTPError as exc:
            logger.warning("AI: galat jaringan (%s)", type(exc).__name__)
            raise AIError("upstream") from None

        if resp.status_code == 429:
            logger.warning("AI: batas laju (429)")
            raise AIError("rate_limited", 429)
        if resp.status_code != 200:
            # Badan respons sengaja tidak dicatat agar tidak ada data sensitif yang ikut tersimpan.
            logger.warning("AI: status %s", resp.status_code)
            raise AIError("upstream", resp.status_code)

        try:
            data = resp.json()
            choice = data["choices"][0]
            content = choice["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("isi balasan kosong")
            model = data.get("model") or s.ai_model
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            logger.warning("AI: balasan tidak sesuai format (%s)", type(exc).__name__)
            raise AIError("upstream", resp.status_code) from None

        return ChatResult(reply=content.strip(), model=str(model))
