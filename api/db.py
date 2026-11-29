from __future__ import annotations

import os

from sqlalchemy import JSON, Column, DateTime, Integer, MetaData, String, Table, Text, create_engine

metadata = MetaData()

snapshots = Table(
    "snapshots",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("uuid", String(36), nullable=False, unique=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("task", Text, nullable=False),
    Column("next_step", Text),
    Column("notes", Text),
    Column("links", JSON, nullable=False, default=list),
    Column("tags", JSON, nullable=False, default=list),
    Column("device", String(255), nullable=False),
)

def database_url() -> str:
    url = os.environ.get("POSTGRESQL_DB_CONNECT_STRING") or os.environ.get("DATABASE_URL")
    if not url:
        return "sqlite:///./switchlog-server.db"
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url
engine = create_engine(database_url())
metadata.create_all(engine)