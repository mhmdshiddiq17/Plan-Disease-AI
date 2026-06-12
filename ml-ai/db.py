from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    Index,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Engine

load_dotenv()

DEFAULT_DATABASE_URL = "postgresql+psycopg://plantdisease:plantdisease@localhost:5432/plantdisease"

metadata = MetaData()

analyses_table = Table(
    "analyses",
    metadata,
    Column("id", String, primary_key=True),
    Column("filename", Text, nullable=False),
    Column("image_path", Text, nullable=False),
    Column("annotated_image_path", Text),
    Column("plant_type", Text),
    Column("label", Text),
    Column("label_display", Text),
    Column("disease_name", Text),
    Column("confidence", Float),
    Column("is_valid_input", Boolean),
    Column("bbox_json", JSONB),
    Column("annotation_status", Text, nullable=False, server_default="pending"),
    Column("final_label", Text),
    Column("reviewed_at", DateTime(timezone=True)),
    Column("latitude", Float),
    Column("longitude", Float),
    Column("result_json", JSONB, nullable=False),
    Column("manager_note", Text),
    Column("created_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "annotation_status IN ('pending', 'verified', 'rejected')",
        name="ck_analyses_annotation_status",
    ),
    Index("ix_analyses_created_at", "created_at"),
    Index("ix_analyses_annotation_status", "annotation_status"),
)

_engine: Engine | None = None


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_engine(get_database_url(), pool_pre_ping=True, future=True)
    return _engine


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_utc_datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        normalized = value.strip()
        if not normalized:
            return None
        if normalized.endswith("Z"):
            normalized = f"{normalized[:-1]}+00:00"
        parsed = datetime.fromisoformat(normalized)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    raise TypeError(f"Unsupported datetime value: {value!r}")


def to_iso(value: Any) -> str | None:
    if value is None:
        return None
    dt = to_utc_datetime(value)
    return dt.isoformat() if dt else None
