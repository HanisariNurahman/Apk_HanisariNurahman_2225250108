"""Konfigurasi dari variabel lingkungan / .env. Rahasia tidak pernah ditulis di kode."""

from functools import lru_cache

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./peluangku.db"
    # Format: "8A:kunci-a,8B:kunci-b"
    class_keys: str = ""
    teacher_token: str = ""
    frontend_origin: str = "http://localhost:5174,http://localhost:5173"

    # Chatbot AI (eksperimen [EXP-AI], opsional). Penyedia apa pun yang punya endpoint kompatibel OpenAI
    # (POST {AI_BASE_URL}/chat/completions), saat ini Gemini. Kunci kosong = /api/chat membalas 503.
    # SecretStr: nilai kunci tidak tampil di repr/log ("**********").
    # Nama env lama (GEMINI_API_KEY, DEEPSEEK_*) tetap diterima agar .env lama tidak rusak.
    ai_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("AI_API_KEY", "GEMINI_API_KEY", "DEEPSEEK_API_KEY", "ai_api_key"),
    )
    ai_base_url: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta/openai",
        validation_alias=AliasChoices("AI_BASE_URL", "DEEPSEEK_BASE_URL", "ai_base_url"),
    )
    ai_model: str = Field(
        default="gemini-3.5-flash-lite",
        validation_alias=AliasChoices("AI_MODEL", "DEEPSEEK_MODEL", "ai_model"),
    )
    ai_timeout: float = Field(
        default=20.0, gt=0, le=120, validation_alias=AliasChoices("AI_TIMEOUT", "DEEPSEEK_TIMEOUT", "ai_timeout")
    )
    ai_max_tokens: int = Field(
        default=400, ge=1, le=4000, validation_alias=AliasChoices("AI_MAX_TOKENS", "DEEPSEEK_MAX_TOKENS", "ai_max_tokens")
    )
    ai_temperature: float = Field(
        default=0.7, ge=0, le=2, validation_alias=AliasChoices("AI_TEMPERATURE", "DEEPSEEK_TEMPERATURE", "ai_temperature")
    )

    @property
    def class_key_map(self) -> dict[str, str]:
        pairs: dict[str, str] = {}
        for item in self.class_keys.split(","):
            code, sep, key = item.strip().partition(":")
            if sep and code.strip() and key.strip():
                pairs[code.strip()] = key.strip()
        return pairs

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origin.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

