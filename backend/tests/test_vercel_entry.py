"""Uji kompatibilitas Vercel: path asli dipulihkan di DALAM aplikasi FastAPI (app/vercel_compat.py),
sehingga berlaku baik bila Vercel menjalankan api/index.py maupun langsung app/main.py."""

import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.vercel_compat import restore_path

ENTRY = Path(__file__).resolve().parent.parent / "api" / "index.py"

URLS = [
    "/api/health",  # path asli diteruskan
    "/api/index?__p=api/health",  # path tujuan rewrite diteruskan
    "/api/index?__p=/api/health",
]


@pytest.mark.parametrize("url", URLS)
def test_app_utama_memulihkan_path(client, url):
    # `client` dari conftest memakai create_app() dari app/main.py (titik masuk preset FastAPI Vercel)
    r = client.get(url)
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


@pytest.fixture(scope="module")
def entry():
    spec = importlib.util.spec_from_file_location("vercel_entry", ENTRY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("url", URLS)
def test_api_index_memulihkan_path(entry, url):
    with TestClient(entry.app) as c:
        assert c.get(url).json() == {"status": "ok"}


def test_query_lain_tetap_utuh():
    scope = {"type": "http", "path": "/api/index", "query_string": b"__p=api/teacher/logs&format=csv&class_code=8A"}
    out = restore_path(scope)
    assert out["path"] == "/api/teacher/logs"
    assert out["query_string"] == b"format=csv&class_code=8A"


def test_tanpa_parameter_tidak_diubah():
    scope = {"type": "http", "path": "/api/chat", "query_string": b""}
    assert restore_path(scope) is scope


def test_root_path_dari_runtime_dikosongkan():
    scope = {"type": "http", "path": "/api/health", "root_path": "/api/health", "query_string": b""}
    assert restore_path(scope)["root_path"] == ""


def test_chat_lewat_rewrite_tetap_dilindungi_kunci_kelas(client):
    r = client.post("/api/index?__p=api/chat", json={"messages": [{"role": "user", "content": "hai"}]})
    assert r.status_code == 401


def test_preflight_cors_lewat_rewrite(client):
    r = client.options(
        "/api/index?__p=api/chat",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-class-key",
        },
    )
    assert r.status_code == 200


def test_alamat_diagnosis(client):
    data = client.get("/api/index?__p=__vercel_debug").json()
    assert data["version"] and "headers" not in data


def test_docs_tersedia(client):
    assert client.get("/api/index?__p=docs").status_code == 200
