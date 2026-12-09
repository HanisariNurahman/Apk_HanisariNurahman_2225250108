# Image backend PeluangKu untuk hosting kontainer (mis. Hugging Face Spaces, port 7860).
# Rahasia TIDAK ada di image: AI_API_KEY, CLASS_KEYS, TEACHER_TOKEN diberikan sebagai env/secret oleh hosting.
FROM python:3.12-slim

# Hugging Face Spaces menjalankan kontainer sebagai user dengan UID 1000.
RUN useradd -m -u 1000 user
USER user
ENV PATH="/home/user/.local/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # SQLite di /tmp: bisa ditulis, tetapi terhapus saat kontainer dimulai ulang.
    # Untuk log penelitian sungguhan, set DATABASE_URL ke PostgreSQL di pengaturan hosting.
    DATABASE_URL=sqlite:////tmp/peluangku.db \
    PORT=7860

WORKDIR /home/user/app
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt
COPY --chown=user app ./app

EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
