"""Titik masuk Vercel (serverless Python) untuk backend PeluangKu. [EXP-AI]

Vercel menjalankan objek ASGI `app` dari file ini. Rahasia (AI_API_KEY, CLASS_KEYS, TEACHER_TOKEN)
diisi di dashboard Vercel → Settings → Environment Variables, tidak pernah di repo.
"""

import os
import sys
from pathlib import Path

# Folder backend/ (berisi paket `app`) agar `import app.main` berhasil di lingkungan Vercel.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Nilai bawaan untuk hosting (bukan rahasia). Bisa ditimpa lewat Environment Variables di Vercel.
# Sistem berkas serverless hanya bisa ditulis di /tmp; SQLite di sana terhapus saat instance berganti.
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/peluangku.db")
os.environ.setdefault("FRONTEND_ORIGIN", "https://hanisarinurahman.github.io")

from app.main import app  # noqa: E402,F401
