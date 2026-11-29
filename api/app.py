from __future__ import annotations

import os
import secrets
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import insert, select

import db

app = FastAPI(title="switchlog sync API", version="0.2.0")

class SnapshotIn(BaseModel):
    uuid: str
    created_at: datetime
    task: str
    next_step: str | None = None
    notes: str | None = None
    links: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    device: str


class SnapshotOut(SnapshotIn):
    id: int

def require_token(authorization: str | None = Header(default=None)) -> None:
    expected = os.environ.get("SWITCHLOG_API_TOKEN")
    if not expected:
        return
    given = (authorization or "").removeprefix("Bearer ").strip()
    if not secrets.compare_digest(given, expected):
        raise HTTPException(status_code=401, detail="Missing or invalid token.")
def to_out(row) -> SnapshotOut:
    data = dict(row._mapping)
    if data["created_at"].tzinfo is None:
        data["created_at"] = data["created_at"].replace(tzinfo=timezone.utc)
    return SnapshotOut(**data)
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
@app.post("/snapshots", dependencies=[Depends(require_token)])
def push_snapshot(snap: SnapshotIn) -> dict[str, str]:
    with db.engine.begin() as conn:
        existing = conn.execute(
            select(db.snapshots.c.id).where(db.snapshots.c.uuid == snap.uuid)
        ).first()
        if existing:
            return {"status": "exists", "uuid": snap.uuid}
        conn.execute(insert(db.snapshots).values(**snap.model_dump()))
    return {"status": "created", "uuid": snap.uuid}
@app.get("/snapshots", dependencies=[Depends(require_token)])
def list_snapshots(limit: int = Query(100, ge=1, le=1000)) -> list[SnapshotOut]:
    query = (
        select(db.snapshots)
        .order_by(db.snapshots.c.created_at.desc(), db.snapshots.c.id.desc())
        .limit(limit)
    )
    with db.engine.connect() as conn:
        return [to_out(row) for row in conn.execute(query)]
@app.get("/snapshots/latest", dependencies=[Depends(require_token)])
def latest_snapshot() -> SnapshotOut:
    snaps = list_snapshots(limit=1)
    if not snaps:
        raise HTTPException(status_code=404, detail="No snapshots on the server yet.")
    return snaps[0]
    