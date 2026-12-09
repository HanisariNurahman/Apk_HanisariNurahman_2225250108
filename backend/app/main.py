"""PeluangKu API: mengumpulkan log penelitian, plus chatbot eksperimen [EXP-AI].
Aplikasi belajar tetap berjalan tanpa server."""

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .ai_client import AIClient
from .config import Settings, get_settings
from .db import Database
from .deps import get_session
from .routers import chat, logs, teacher
from .vercel_compat import VercelPathMiddleware, apply_vercel_defaults


def create_app(settings: Settings | None = None, ai_transport: httpx.BaseTransport | None = None) -> FastAPI:
    """`ai_transport` hanya diisi saat tes (httpx.MockTransport) agar tidak ada panggilan jaringan."""
    settings = settings or get_settings()
    db = Database(settings.database_url)

    app = FastAPI(title="PeluangKu API", version="0.1.0")
    app.state.db = db
    app.state.ai = AIClient(settings, transport=ai_transport)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_session] = db.session
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Class-Key", "Authorization"],
    )
    # Ditambahkan terakhir = lapisan terluar: path asli dipulihkan sebelum CORS dan routing (hosting Vercel).
    app.add_middleware(VercelPathMiddleware)

    @app.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(logs.router)
    app.include_router(teacher.router)
    app.include_router(chat.router)
    return app


apply_vercel_defaults()  # hanya berpengaruh bila env VERCEL diset (di server Vercel)
app = create_app()
