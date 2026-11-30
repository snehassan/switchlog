import pytest

from switchlog import storage, sync
from switchlog.models import Snapshot


class FakeServer:
    def __init__(self):
        self.items = {}

    def request(self, method, path, body=None):
        if method == "POST":
            if body["uuid"] in self.items:
                return {"status": "exists", "uuid": body["uuid"]}
            self.items[body["uuid"]] = body
            return {"status": "created", "uuid": body["uuid"]}
        return list(self.items.values())


def test_push_is_idempotent(monkeypatch):
    monkeypatch.setattr(sync, "_request", FakeServer().request)
    conn = storage.connect()
    storage.save(conn, Snapshot(task="a"))
    assert sync.push(conn) == (1, 0)
    assert sync.push(conn) == (0, 1)


def test_pull_adds_only_new_snapshots(monkeypatch, tmp_path):
    monkeypatch.setattr(sync, "_request", FakeServer().request)
    laptop = storage.connect(tmp_path / "laptop.db")
    original = storage.save(laptop, Snapshot(task="from laptop"))
    sync.push(laptop)

    desktop = storage.connect(tmp_path / "desktop.db")
    assert sync.pull(desktop) == 1
    assert sync.pull(desktop) == 0
    pulled = storage.list_snapshots(desktop)[0]
    assert pulled.uuid == original.uuid


def test_missing_url_gives_helpful_error(monkeypatch):
    monkeypatch.delenv("SWITCHLOG_API_URL", raising=False)
    conn = storage.connect()
    storage.save(conn, Snapshot(task="a"))
    with pytest.raises(sync.SyncError, match="SWITCHLOG_API_URL"):
        sync.push(conn)