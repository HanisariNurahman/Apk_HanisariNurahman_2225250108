"""Titik masuk Vercel (serverless Python) untuk backend PeluangKu. [EXP-AI]

Rahasia (AI_API_KEY, CLASS_KEYS, TEACHER_TOKEN) diisi di dashboard Vercel → Settings →
Environment Variables, tidak pernah di repo. Pemulihan path (rewrite ?__p=) dan nilai bawaan
khusus Vercel ada di app/vercel_compat.py, sehingga berlaku juga bila Vercel langsung
menjalankan app/main.py.
"""

import sys
from pathlib import Path

# Folder backend/ (berisi paket `app`) agar `import app.main` berhasil di lingkungan Vercel.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.vercel_compat import apply_vercel_defaults  # noqa: E402

apply_vercel_defaults()

from app.main import app  # noqa: E402,F401
