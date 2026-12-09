"""Uji titik masuk Vercel (api/index.py): alamat asli dipulihkan dari parameter __p."""

import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ENTRY = Path(__file__).resolve().parent.parent / "api" / "index.py"


@pytest.fixture(scope="module")
def entry():
    spec = importlib.util.spec_from_file_location("vercel_entry", ENTRY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "url",
    [
        "/api/health",  # runtime meneruskan path asli
        "/api/index?__p=api/health",  # runtime meneruskan path tujuan rewrite
        "/api/index?__p=/api/health",
    ],
)
def test_health_lewat_semua_bentuk_path(entry, url):
    with TestClient(entry.app) as c:
        r = c.get(url)
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_query_lain_tetap_utuh(entry):
    scope = {"type": "http", "path": "/api/index", "query_string": b"__p=api/teacher/logs&format=csv&class_code=8A"}
    out = entry.restore_path(scope)
    assert out["path"] == "/api/teacher/logs"
    assert out["query_string"] == b"format=csv&class_code=8A"


def test_tanpa_parameter_tidak_diubah(entry):
    scope = {"type": "http", "path": "/api/chat", "query_string": b""}
    assert entry.restore_path(scope) is scope


def test_docs_tersedia(entry):
    with TestClient(entry.app) as c:
        assert c.get("/api/index?__p=docs").status_code == 200
