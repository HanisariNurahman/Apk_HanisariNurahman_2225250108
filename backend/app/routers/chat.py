"""POST /api/chat: chatbot eksperimen lewat penyedia AI (saat ini Gemini) [EXP-AI].

- Dilindungi X-Class-Key agar saldo API tidak dipakai pihak luar.
- System prompt dasar ditetapkan di server. Prompt dan alur bimbingan akan disesuaikan
  setelah ringkasan RMT dari dosen tersedia.
- Fitur belajar utama tidak bergantung pada endpoint ini (offline-first).
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..ai_client import AIClient, AIError
from ..schemas import ChatReply, ChatRequest
from ..security import require_class_key

router = APIRouter(prefix="/api", tags=["chat"])

SYSTEM_PROMPT = (
    "Kamu adalah pendamping belajar untuk siswa SMP kelas VIII yang belajar peluang sederhana. "
    "Gunakan Bahasa Indonesia baku yang ramah, kalimat pendek, dan sapaan 'kamu'. "
    "Bimbing langkah demi langkah dengan urutan: ruang sampel, titik sampel, kejadian, lalu peluang. "
    "Jangan langsung memberikan jawaban akhir; beri satu petunjuk atau satu pertanyaan pancingan setiap kali. "
    "Tulis pecahan dalam bentuk a/b. "
    "Jika pertanyaan di luar materi peluang, arahkan kembali ke materi dengan sopan. "
    "Jangan meminta data pribadi seperti nama, alamat, atau nomor telepon."
)

# Pesan aman untuk klien. Detail galat dari penyedia AI tidak pernah diteruskan.
_ERRORS: dict[str, tuple[int, str]] = {
    "not_configured": (status.HTTP_503_SERVICE_UNAVAILABLE, "Layanan AI belum diatur di server."),
    "timeout": (status.HTTP_504_GATEWAY_TIMEOUT, "Layanan AI terlalu lama menjawab. Coba lagi."),
    "rate_limited": (status.HTTP_429_TOO_MANY_REQUESTS, "Terlalu banyak permintaan. Tunggu sebentar."),
    "upstream": (status.HTTP_502_BAD_GATEWAY, "Layanan AI sedang bermasalah. Coba lagi nanti."),
}


def get_ai_client(request: Request) -> AIClient:
    return request.app.state.ai


@router.post("/chat", response_model=ChatReply)
def post_chat(
    body: ChatRequest,
    _classes: set[str] = Depends(require_class_key),
    client: AIClient = Depends(get_ai_client),
) -> ChatReply:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += [{"role": m.role, "content": m.content} for m in body.messages]
    try:
        result = client.chat(messages)
    except AIError as exc:
        code, detail = _ERRORS.get(exc.kind, _ERRORS["upstream"])
        raise HTTPException(code, detail) from None
    return ChatReply(reply=result.reply, model=result.model)
