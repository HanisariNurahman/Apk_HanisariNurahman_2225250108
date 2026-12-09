"""Deploy backend PeluangKu ke Hugging Face Spaces (Docker), tanpa kartu pembayaran. [EXP-AI]

Prasyarat (sekali saja, dilakukan sendiri di terminal):
    backend\\.venv\\Scripts\\hf auth login        # tempel token "Write" dari huggingface.co/settings/tokens

Jalankan dari root proyek:
    backend\\.venv\\Scripts\\python scripts\\deploy_hf.py

Yang dilakukan:
- Membuat Space publik "<username>/peluangku-api" (bila belum ada).
- Mengisi Secrets Space dari backend/.env: AI_API_KEY, CLASS_KEYS, TEACHER_TOKEN.
  Nilai rahasia TIDAK pernah dicetak.
- Mengisi Variables Space (bukan rahasia): FRONTEND_ORIGIN, AI_BASE_URL, AI_MODEL, AI_TIMEOUT.
- Mengunggah Dockerfile, requirements.txt, dan folder app/ (tanpa .env, tanpa .venv, tanpa DB).
- Menunggu Space berjalan lalu menguji /api/health. Mencetak alamat API untuk .env.production.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import httpx
from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
SPACE_NAME = os.environ.get("HF_SPACE_NAME", "peluangku-api")
FRONTEND_ORIGIN = "https://hanisarinurahman.github.io"

README = """---
title: PeluangKu API
emoji: 🎲
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

Backend PeluangKu (FastAPI): log penelitian dan chatbot uji coba [EXP-AI].
Frontend: https://hanisarinurahman.github.io/Apk_HanisariNurahman_2225250108/
Rahasia disimpan di Settings → Variables and secrets, bukan di repo ini.
"""


def load_settings():
    sys.path.insert(0, str(BACKEND))
    cwd = os.getcwd()
    os.chdir(BACKEND)  # Settings membaca .env relatif terhadap folder kerja
    try:
        from app.config import Settings

        return Settings()
    finally:
        os.chdir(cwd)


def build_bundle(dst: Path) -> None:
    (dst / "README.md").write_text(README, encoding="utf-8")
    shutil.copy2(BACKEND / "Dockerfile", dst / "Dockerfile")
    shutil.copy2(BACKEND / "requirements.txt", dst / "requirements.txt")
    shutil.copytree(BACKEND / "app", dst / "app", ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.db"))
    # Pengaman: jangan pernah mengunggah file rahasia atau database.
    bad = [p for p in dst.rglob("*") if p.name.startswith(".env") or p.suffix == ".db"]
    if bad:
        raise SystemExit(f"BATAL: file terlarang ikut terkemas: {[p.name for p in bad]}")


def main() -> None:
    api = HfApi()
    try:
        user = api.whoami()["name"]
    except Exception:
        raise SystemExit("Belum login ke Hugging Face. Jalankan dulu: backend\\.venv\\Scripts\\hf auth login")

    s = load_settings()
    secrets = {
        "AI_API_KEY": s.ai_api_key.get_secret_value().strip(),
        "CLASS_KEYS": s.class_keys.strip(),
        "TEACHER_TOKEN": s.teacher_token.strip(),
    }
    missing = [k for k, v in secrets.items() if not v]
    if missing:
        raise SystemExit(f"BATAL: belum diisi di backend/.env: {', '.join(missing)}")
    variables = {
        "FRONTEND_ORIGIN": FRONTEND_ORIGIN,
        "AI_BASE_URL": s.ai_base_url,
        "AI_MODEL": s.ai_model,
        "AI_TIMEOUT": str(s.ai_timeout),
    }

    repo_id = f"{user}/{SPACE_NAME}"
    print(f"Akun Hugging Face: {user}")
    print(f"Space: {repo_id}")
    api.create_repo(repo_id, repo_type="space", space_sdk="docker", private=False, exist_ok=True)

    for key, value in secrets.items():
        api.add_space_secret(repo_id, key, value)
        print(f"  secret {key}: diisi (nilai disembunyikan)")
    for key, value in variables.items():
        api.add_space_variable(repo_id, key, value)
        print(f"  variable {key} = {value}")

    with tempfile.TemporaryDirectory() as tmp:
        bundle = Path(tmp)
        build_bundle(bundle)
        api.upload_folder(
            folder_path=str(bundle),
            repo_id=repo_id,
            repo_type="space",
            commit_message="deploy backend PeluangKu",
        )
    print("Kode terunggah. Menunggu Space selesai dibangun (biasanya 2–5 menit)...")

    info = api.space_info(repo_id)
    host = getattr(info, "host", None) or f"https://{user.lower().replace('_', '-').replace('.', '-')}-{SPACE_NAME}.hf.space"
    host = host.rstrip("/")
    if not host.startswith("http"):
        host = "https://" + host

    deadline = time.time() + 15 * 60
    last = ""
    while time.time() < deadline:
        stage = str(api.get_space_runtime(repo_id).stage)
        if stage != last:
            print(f"  status: {stage}")
            last = stage
        if "ERROR" in stage.upper():
            raise SystemExit(f"Space gagal dibangun ({stage}). Lihat tab Logs di https://huggingface.co/spaces/{repo_id}")
        if "RUNNING" in stage.upper():
            try:
                r = httpx.get(f"{host}/api/health", timeout=20)
                if r.status_code == 200:
                    print(f"\nBERHASIL. Backend online: {host}")
                    print(f"VITE_API_URL={host}/api")
                    return
            except httpx.HTTPError:
                pass
        time.sleep(10)
    raise SystemExit(f"Belum siap setelah 15 menit. Cek https://huggingface.co/spaces/{repo_id}")


if __name__ == "__main__":
    main()
