"""Titik masuk Vercel (serverless Python) untuk backend PeluangKu. [EXP-AI]

Vercel menjalankan objek ASGI `app` dari file ini. Rahasia (AI_API_KEY, CLASS_KEYS, TEACHER_TOKEN)
diisi di dashboard Vercel → Settings → Environment Variables, tidak pernah di repo.

vercel.json menulis ulang semua alamat ke /api/index?__p=<alamat asli>. Pembungkus di bawah
memulihkan alamat asli sebelum diteruskan ke FastAPI, sehingga /api/health, /api/chat, /docs, dll.
tetap cocok dengan rutenya, apa pun path yang diteruskan Vercel ke fungsi.
"""

import os
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

# Folder backend/ (berisi paket `app`) agar `import app.main` berhasil di lingkungan Vercel.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Nilai bawaan untuk hosting (bukan rahasia). Bisa ditimpa lewat Environment Variables di Vercel.
# Sistem berkas serverless hanya bisa ditulis di /tmp; SQLite di sana terhapus saat instance berganti.
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/peluangku.db")
os.environ.setdefault("FRONTEND_ORIGIN", "https://hanisarinurahman.github.io")

from app.main import app as fastapi_app  # noqa: E402

PATH_PARAM = "__p"


def restore_path(scope: dict) -> dict:
    """Bila query berisi __p (dari rewrite vercel.json), jadikan itu path permintaan dan buang dari query."""
    if scope.get("type") not in ("http", "websocket"):
        return scope
    query = parse_qsl(scope.get("query_string", b"").decode("latin-1"), keep_blank_values=True)
    original = [v for k, v in query if k == PATH_PARAM]
    if not original:
        return scope
    path = "/" + original[0].lstrip("/")
    rest = urlencode([(k, v) for k, v in query if k != PATH_PARAM])
    return {**scope, "path": path, "raw_path": path.encode("utf-8"), "query_string": rest.encode("latin-1")}


async def app(scope, receive, send):  # ASGI: dipanggil oleh runtime Python Vercel
    await fastapi_app(restore_path(scope), receive, send)
