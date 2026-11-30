import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

AUTH = {"Authorization": "Bearer test-token"}
SNAP = {"uuid": "u1", "created_at": "2026-11-30T10:00:00Z", "task": "t", "device": "d"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'server.db'}")
    monkeypatch.setenv("SWITCHLOG_API_TOKEN", "test-token")
    monkeypatch.delenv("POSTGRESQL_DB_CONNECT_STRING", raising=False)
    monkeypatch.syspath_prepend(str(Path(__file__).parent.parent / "api"))
    for name in ("app", "db"):
        sys.modules.pop(name, None)
    import app

    return TestClient(app.app)


def test_health_needs_no_token(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_snapshots_require_token(client):
    assert client.get("/snapshots").status_code == 401


def test_push_twice_is_idempotent(client):
    assert client.post("/snapshots", json=SNAP, headers=AUTH).json()["status"] == "created"
    assert client.post("/snapshots", json=SNAP, headers=AUTH).json()["status"] == "exists"
    assert len(client.get("/snapshots", headers=AUTH).json()) == 1


def test_latest_is_404_when_empty(client):
    assert client.get("/snapshots/latest", headers=AUTH).status_code == 404