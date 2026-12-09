#!/usr/bin/env bash
# Build aplikasi lalu kirim isi dist/ ke branch gh-pages (GitHub Pages).
# Pakai: npm run deploy   (dari Git Bash)
# Hasil: https://hanisarinurahman.github.io/Apk_HanisariNurahman_2225250108/
set -euo pipefail
cd "$(dirname "$0")/.."
REMOTE=$(git remote get-url origin)
npm run build
# Pengaman: situs publik tidak boleh memakai alamat API laptop (dari .env.local).
# Alamat backend publik diisi di .env.production (VITE_API_URL=https://...onrender.com/api).
if grep -rqE "https?://(127\.0\.0\.1|localhost)(:[0-9]+)?/api" dist/assets; then
  echo "BATAL: build berisi alamat API lokal (127.0.0.1/localhost)." >&2
  echo "Isi VITE_API_URL di .env.production dengan alamat backend publik, lalu ulangi." >&2
  exit 1
fi
cd dist
touch .nojekyll
rm -rf .git
git init -q -b gh-pages
git add -A
git commit -q -m "deploy: $(date -u +%Y-%m-%dT%H:%MZ)"
git push -f "$REMOTE" gh-pages
rm -rf .git
echo "Terkirim. Situs diperbarui dalam 1–3 menit."
