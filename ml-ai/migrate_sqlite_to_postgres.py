"""
Migrasi satu kali dari data/analyses.db ke PostgreSQL + object storage.

Contoh:
    python migrate_sqlite_to_postgres.py --dry-run
    python migrate_sqlite_to_postgres.py

Prasyarat:
    alembic upgrade head
    DATABASE_URL=postgresql+psycopg://...
    STORAGE_BACKEND=s3
    S3_ENDPOINT_URL=http://localhost:9000
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from db import analyses_table, get_database_url, get_engine, to_utc_datetime, utc_now
from storage import get_storage, key_from_upload_path, upload_path_for_key


def row_get(row: sqlite3.Row, key: str, default: Any = None) -> Any:
    return row[key] if key in row.keys() else default


def parse_json(value: Any, fallback: Any) -> Any:
    if value is None or value == "":
        return fallback
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(str(value))
    except Exception:
        return fallback


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def normalize_upload_path(path_like: str | None) -> str | None:
    key = key_from_upload_path(path_like)
    return upload_path_for_key(key) if key else None


def resolve_local_upload(path_like: str | None, uploads_dir: Path) -> Path | None:
    key = key_from_upload_path(path_like)
    if not key:
        return None

    candidates = [
        uploads_dir / key,
        uploads_dir / Path(key).name,
    ]
    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return candidate
    return candidates[0]


def upload_existing_file(path_like: str | None, uploads_dir: Path, *, dry_run: bool) -> bool:
    key = key_from_upload_path(path_like)
    if not key:
        return False

    source = resolve_local_upload(path_like, uploads_dir)
    if source is None or not source.exists():
        return False

    if dry_run:
        return True

    content_type = mimetypes.guess_type(source.name)[0] or "application/octet-stream"
    get_storage().save_bytes(key, source.read_bytes(), content_type)
    return True


def normalize_status(value: Any) -> str:
    status = str(value or "pending").strip().lower()
    return status if status in {"pending", "verified", "rejected"} else "pending"


def build_values(row: sqlite3.Row) -> dict[str, Any]:
    bbox_json = parse_json(row_get(row, "bbox_json"), [])
    if not isinstance(bbox_json, list):
        bbox_json = []

    result_json = parse_json(row_get(row, "result_json"), {})
    if not isinstance(result_json, dict):
        result_json = {}

    created_at = to_utc_datetime(row_get(row, "created_at")) or utc_now()
    reviewed_at = to_utc_datetime(row_get(row, "reviewed_at"))

    return {
        "id": str(row_get(row, "id")),
        "filename": row_get(row, "filename") or "unknown",
        "image_path": normalize_upload_path(row_get(row, "image_path")) or str(row_get(row, "image_path") or ""),
        "annotated_image_path": normalize_upload_path(row_get(row, "annotated_image_path")),
        "plant_type": row_get(row, "plant_type"),
        "label": row_get(row, "label"),
        "label_display": row_get(row, "label_display"),
        "disease_name": row_get(row, "disease_name"),
        "confidence": row_get(row, "confidence"),
        "is_valid_input": parse_bool(row_get(row, "is_valid_input")),
        "bbox_json": bbox_json,
        "annotation_status": normalize_status(row_get(row, "annotation_status")),
        "final_label": row_get(row, "final_label"),
        "reviewed_at": reviewed_at,
        "latitude": row_get(row, "latitude"),
        "longitude": row_get(row, "longitude"),
        "result_json": result_json,
        "manager_note": row_get(row, "manager_note"),
        "created_at": created_at,
    }


def upsert_analysis(values: dict[str, Any]) -> None:
    stmt = pg_insert(analyses_table).values(**values)
    updates = {key: stmt.excluded[key] for key in values.keys() if key != "id"}
    stmt = stmt.on_conflict_do_update(index_elements=[analyses_table.c.id], set_=updates)
    with get_engine().begin() as conn:
        conn.execute(stmt)


def fetch_sqlite_rows(sqlite_path: Path) -> list[sqlite3.Row]:
    if not sqlite_path.exists():
        raise FileNotFoundError(f"SQLite database tidak ditemukan: {sqlite_path}")
    conn = sqlite3.connect(str(sqlite_path))
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute("SELECT * FROM analyses ORDER BY created_at ASC").fetchall()
    finally:
        conn.close()


def count_target_rows(ids: list[str]) -> tuple[int, Counter]:
    if not ids:
        return 0, Counter()
    stmt = (
        select(analyses_table.c.annotation_status)
        .where(analyses_table.c.id.in_(ids))
    )
    with get_engine().connect() as conn:
        statuses = conn.execute(stmt).scalars().all()
    return len(statuses), Counter(statuses)


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrasi analyses.db ke PostgreSQL + object storage.")
    parser.add_argument(
        "--sqlite-path",
        default=None,
        help="Path SQLite analyses.db. Default: ./data/analyses.db relatif folder ml-ai.",
    )
    parser.add_argument(
        "--uploads-dir",
        default=None,
        help="Folder uploads lama. Default: ./uploads relatif folder ml-ai.",
    )
    parser.add_argument("--skip-images", action="store_true", help="Jangan upload file gambar ke storage.")
    parser.add_argument("--dry-run", action="store_true", help="Validasi tanpa menulis PostgreSQL/storage.")
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    sqlite_path = Path(args.sqlite_path).resolve() if args.sqlite_path else script_dir / "data" / "analyses.db"
    uploads_dir = Path(args.uploads_dir).resolve() if args.uploads_dir else script_dir / "uploads"

    rows = fetch_sqlite_rows(sqlite_path)
    source_status_counts = Counter(normalize_status(row_get(row, "annotation_status")) for row in rows)

    migrated_ids: list[str] = []
    uploaded_images = 0
    missing_images = 0

    for row in rows:
        values = build_values(row)
        if not values["id"]:
            continue

        if not args.skip_images:
            for path_like in [row_get(row, "image_path"), row_get(row, "annotated_image_path")]:
                if not path_like:
                    continue
                if upload_existing_file(path_like, uploads_dir, dry_run=args.dry_run):
                    uploaded_images += 1
                else:
                    missing_images += 1

        if not args.dry_run:
            upsert_analysis(values)
        migrated_ids.append(values["id"])

    target_count = 0
    target_status_counts = Counter()
    if not args.dry_run:
        target_count, target_status_counts = count_target_rows(migrated_ids)

    mode = "DRY-RUN" if args.dry_run else "MIGRATE"
    print(f"[{mode}] SQLite -> PostgreSQL selesai")
    print(f"- SQLite path        : {sqlite_path}")
    print(f"- Uploads dir        : {uploads_dir}")
    print(f"- Database URL       : {get_database_url()}")
    print(f"- Source rows        : {len(rows)}")
    print(f"- Migrated IDs       : {len(migrated_ids)}")
    print(f"- Uploaded images    : {uploaded_images}")
    print(f"- Missing images     : {missing_images}")
    print(f"- Source statuses    : {dict(source_status_counts)}")
    if not args.dry_run:
        print(f"- Target rows        : {target_count}")
        print(f"- Target statuses    : {dict(target_status_counts)}")


if __name__ == "__main__":
    main()
