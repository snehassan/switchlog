from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import asdict
from datetime import datetime

from . import storage
from .models import Snapshot


class SyncError(Exception):
    """Raised when the sync server cannot be reached or rejects a request."""


def _config() -> tuple[str, str | None]:
    url = os.environ.get("SWITCHLOG_API_URL")
    if not url:
        raise SyncError("Set SWITCHLOG_API_URL to your sync server, e.g. http://localhost:8000")
    return url.rstrip("/"), os.environ.get("SWITCHLOG_API_TOKEN")


def _request(method: str, path: str, body: dict | None = None):
    base, token = _config()
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as err:
        detail = err.read().decode(errors="replace")
        raise SyncError(f"Server returned {err.code}: {detail}") from err
    except urllib.error.URLError as err:
        raise SyncError(f"Could not reach {base}: {err.reason}") from err


def _to_payload(snap: Snapshot) -> dict:
    data = asdict(snap)
    data.pop("id")
    data["created_at"] = snap.created_at.isoformat()
    return data


def push(conn) -> tuple[int, int]:
    created = existing = 0
    for snap in storage.list_snapshots(conn):
        result = _request("POST", "/snapshots", _to_payload(snap))
        if result["status"] == "created":
            created += 1
        else:
            existing += 1
    return created, existing


def pull(conn) -> int:
    added = 0
    for item in _request("GET", "/snapshots?limit=1000"):
        if storage.has_uuid(conn, item["uuid"]):
            continue
        snap = Snapshot(
            task=item["task"],
            next_step=item["next_step"],
            notes=item["notes"],
            links=item["links"],
            tags=item["tags"],
            device=item["device"],
            uuid=item["uuid"],
            created_at=datetime.fromisoformat(item["created_at"].replace("Z", "+00:00")),
        )
        storage.save(conn, snap)
        added += 1
    return added