"""Kompatibilitas hosting Vercel [EXP-AI].

vercel.json menulis ulang semua alamat ke /api/index?__p=<alamat asli>. Tergantung deteksi Vercel,
yang dijalankan bisa api/index.py atau langsung app/main.py (preset FastAPI). Middleware ini dipasang
di dalam aplikasi FastAPI, sehingga alamat asli selalu dipulihkan sebelum routing, apa pun titik masuknya.

Di luar Vercel middleware ini tidak berpengaruh: tanpa parameter __p dan tanpa root_path, scope tidak diubah.
"""

import json
import os
from urllib.parse import parse_qsl, urlencode

PATH_PARAM = "__p"
DEBUG_PATH = "/__vercel_debug"
VERSION = "4"


def apply_vercel_defaults() -> None:
    """Nilai bawaan saat berjalan di Vercel (env VERCEL=1). Bukan rahasia; bisa ditimpa lewat dashboard."""
    if os.environ.get("VERCEL"):
        # Sistem berkas serverless hanya bisa ditulis di /tmp (terhapus saat instance berganti).
        os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/peluangku.db")
        os.environ.setdefault("FRONTEND_ORIGIN", "https://hanisarinurahman.github.io")


def restore_path(scope: dict) -> dict:
    """Pulihkan path asli dari ?__p= dan kosongkan root_path (agar Starlette tidak memotong path)."""
    if scope.get("type") not in ("http", "websocket"):
        return scope
    query = parse_qsl(scope.get("query_string", b"").decode("latin-1"), keep_blank_values=True)
    original = [v for k, v in query if k == PATH_PARAM]
    if not original:
        if not scope.get("root_path"):
            return scope
        return {**scope, "root_path": ""}
    path = "/" + original[0].lstrip("/")
    rest = urlencode([(k, v) for k, v in query if k != PATH_PARAM])
    return {
        **scope,
        "path": path,
        "raw_path": path.encode("utf-8"),
        "root_path": "",
        "query_string": rest.encode("latin-1"),
    }


class VercelPathMiddleware:
    """Middleware ASGI murni (berjalan sebelum routing)."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        fixed = restore_path(scope)
        if fixed.get("type") == "http" and fixed.get("path") == DEBUG_PATH:
            # Diagnosis: apa yang diterima dari hosting. Tanpa header dan tanpa rahasia.
            body = json.dumps(
                {
                    "version": VERSION,
                    "vercel": bool(os.environ.get("VERCEL")),
                    "received": {
                        "path": scope.get("path"),
                        "root_path": scope.get("root_path"),
                        "query": scope.get("query_string", b"").decode("latin-1"),
                    },
                }
            ).encode()
            await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(fixed, receive, send)
