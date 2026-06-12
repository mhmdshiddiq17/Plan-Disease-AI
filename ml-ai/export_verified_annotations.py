"""
Export data anotasi manager (status=verified) ke folder dataset training.

Tujuan:
- Menjadikan hasil upload supervisor yang sudah diverifikasi manager
  sebagai data training tambahan.
- Idempotent: nama file deterministik berdasarkan analysis_id, sehingga
  tidak membuat duplikasi liar jika script dijalankan berulang.

Contoh:
    python export_verified_annotations.py
    python export_verified_annotations.py --dry-run
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select

from db import analyses_table, get_database_url, get_engine, to_iso
from storage import get_storage, key_from_upload_path

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def to_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def stable_split(analysis_id: str, train_ratio: float) -> str:
    digest = hashlib.sha1(analysis_id.encode("utf-8")).digest()
    bucket = int.from_bytes(digest[:2], "big") % 100
    return "train" if bucket < int(train_ratio * 100) else "validation"


def safe_ext(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in IMAGE_EXTS:
        return ext
    return ".jpg"


def resolve_source_path(image_path: str, uploads_dir: Path, root_uploads_dir: Path) -> Path | None:
    if not image_path:
        return None

    cleaned = image_path.strip()
    if cleaned.startswith("/uploads/"):
        filename = cleaned.split("/uploads/", 1)[1]
        candidate_a = uploads_dir / filename
        candidate_b = root_uploads_dir / filename
        if candidate_a.exists():
            return candidate_a
        if candidate_b.exists():
            return candidate_b
        return candidate_a

    as_path = Path(cleaned)
    if as_path.is_absolute():
        return as_path

    candidate = uploads_dir / as_path
    if candidate.exists():
        return candidate

    root_candidate = root_uploads_dir / as_path.name
    if root_candidate.exists():
        return root_candidate

    return candidate


def materialize_source_path(
    image_path: str,
    *,
    uploads_dir: Path,
    root_uploads_dir: Path,
    temp_dir: Path,
) -> Path | None:
    local_path = resolve_source_path(image_path, uploads_dir, root_uploads_dir)
    if local_path is not None and local_path.exists():
        return local_path

    object_key = key_from_upload_path(image_path)
    if not object_key:
        return local_path

    try:
        stored = get_storage().read_bytes(object_key)
    except Exception:
        return local_path

    ext = Path(object_key).suffix
    if ext.lower() not in IMAGE_EXTS:
        ext = mimetypes.guess_extension(stored.content_type) or ".jpg"
    temp_path = temp_dir / f"{Path(object_key).stem}{ext}"
    temp_path.write_bytes(stored.body)
    return temp_path


def ensure_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)


def copy_once(src: Path, dst: Path, dry_run: bool) -> bool:
    if dst.exists():
        return False
    if dry_run:
        return True
    ensure_dir(dst.parent)
    shutil.copy2(src, dst)
    return True


@dataclass
class ExportStats:
    total_verified_rows: int = 0
    exported_rows: int = 0
    total_invalid_rows: int = 0
    exported_invalid_rows: int = 0
    skipped_invalid_label: int = 0
    skipped_missing_file: int = 0
    copied_tomato: int = 0
    copied_rice: int = 0
    copied_plant_classifier: int = 0
    copied_non_plant: int = 0
    copied_raw_archive: int = 0


def fetch_verified_rows():
    stmt = (
        select(
            analyses_table.c.id,
            analyses_table.c.image_path,
            analyses_table.c.plant_type,
            analyses_table.c.final_label,
            analyses_table.c.annotation_status,
            analyses_table.c.is_valid_input,
            analyses_table.c.created_at,
        )
        .where(
            analyses_table.c.annotation_status == "verified",
            analyses_table.c.is_valid_input.is_(True),
            analyses_table.c.final_label.is_not(None),
            func.trim(analyses_table.c.final_label) != "",
        )
        .order_by(analyses_table.c.created_at.asc())
    )
    with get_engine().connect() as conn:
        return conn.execute(stmt).mappings().all()


def fetch_invalid_rows():
    stmt = (
        select(
            analyses_table.c.id,
            analyses_table.c.image_path,
            analyses_table.c.created_at,
        )
        .where(analyses_table.c.is_valid_input.is_(False))
        .order_by(analyses_table.c.created_at.asc())
    )
    with get_engine().connect() as conn:
        return conn.execute(stmt).mappings().all()


def main():
    parser = argparse.ArgumentParser(description="Export verified annotations ke dataset training.")
    parser.add_argument("--train-ratio", type=float, default=0.85, help="Rasio data train (0-1). Default: 0.85")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi tanpa copy file.")
    parser.add_argument(
        "--include-invalid-non-plant",
        action="store_true",
        help="Sertakan hasil is_valid_input=0 sebagai kelas non_plant untuk plant classifier.",
    )
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    uploads_dir = script_dir / "uploads"
    root_uploads_dir = script_dir.parent / "uploads"

    tomato_dir = script_dir / "dataset"
    rice_dir = script_dir / "dataset" / "rice"
    plant_classifier_dir = script_dir / "dataset" / "plant_classifier"
    feedback_archive_dir = script_dir / "dataset" / "manager_feedback" / "raw"
    manifest_path = script_dir / "dataset" / "manager_feedback" / "export_manifest.json"

    allowed_tomato_labels = {"healthy", "diseased"}
    rice_train_dir = rice_dir / "train"
    rice_class_lookup: dict[str, str] = {}
    if rice_train_dir.exists():
        for p in rice_train_dir.iterdir():
            if not p.is_dir():
                continue
            rice_class_lookup[p.name] = p.name
            rice_class_lookup[to_key(p.name)] = p.name

    rows = fetch_verified_rows()
    invalid_rows = fetch_invalid_rows() if args.include_invalid_non_plant else []

    stats = ExportStats(total_verified_rows=len(rows))
    stats.total_invalid_rows = len(invalid_rows)
    manifest_items: list[dict] = []

    temp_context = tempfile.TemporaryDirectory()
    temp_dir = Path(temp_context.name)

    for row in rows:
        analysis_id = str(row["id"])
        plant_type = str(row["plant_type"] or "").strip().lower()
        final_label = to_key(str(row["final_label"] or ""))

        if not analysis_id or plant_type not in {"tomato", "rice"} or not final_label:
            stats.skipped_invalid_label += 1
            continue

        src = materialize_source_path(
            str(row["image_path"] or ""),
            uploads_dir=uploads_dir,
            root_uploads_dir=root_uploads_dir,
            temp_dir=temp_dir,
        )
        if src is None or not src.exists():
            stats.skipped_missing_file += 1
            continue

        split = stable_split(analysis_id, args.train_ratio)
        ext = safe_ext(src)
        filename = f"mgr_{analysis_id}{ext}"

        if plant_type == "tomato":
            if final_label not in allowed_tomato_labels:
                stats.skipped_invalid_label += 1
                continue
            disease_dst = tomato_dir / split / final_label / filename
            if copy_once(src, disease_dst, args.dry_run):
                stats.copied_tomato += 1
        else:
            resolved_rice_label = rice_class_lookup.get(final_label)
            if rice_class_lookup and not resolved_rice_label:
                stats.skipped_invalid_label += 1
                continue
            target_label = resolved_rice_label or final_label
            disease_dst = rice_dir / split / target_label / filename
            if copy_once(src, disease_dst, args.dry_run):
                stats.copied_rice += 1

        plant_dst = plant_classifier_dir / split / plant_type / filename
        if copy_once(src, plant_dst, args.dry_run):
            stats.copied_plant_classifier += 1

        archive_dst = feedback_archive_dir / plant_type / final_label / filename
        if copy_once(src, archive_dst, args.dry_run):
            stats.copied_raw_archive += 1

        stats.exported_rows += 1
        manifest_items.append(
            {
                "analysis_id": analysis_id,
                "plant_type": plant_type,
                "final_label": final_label,
                "split": split,
                "source": str(src),
                "created_at": to_iso(row["created_at"]),
            }
        )

    for row in invalid_rows:
        analysis_id = str(row["id"])
        if not analysis_id:
            continue

        src = materialize_source_path(
            str(row["image_path"] or ""),
            uploads_dir=uploads_dir,
            root_uploads_dir=root_uploads_dir,
            temp_dir=temp_dir,
        )
        if src is None or not src.exists():
            stats.skipped_missing_file += 1
            continue

        split = stable_split(analysis_id, args.train_ratio)
        ext = safe_ext(src)
        filename = f"inv_{analysis_id}{ext}"

        non_plant_dst = plant_classifier_dir / split / "non_plant" / filename
        if copy_once(src, non_plant_dst, args.dry_run):
            stats.copied_non_plant += 1

        archive_dst = feedback_archive_dir / "non_plant" / "invalid_input" / filename
        if copy_once(src, archive_dst, args.dry_run):
            stats.copied_raw_archive += 1

        stats.exported_invalid_rows += 1
        manifest_items.append(
            {
                "analysis_id": analysis_id,
                "plant_type": "non_plant",
                "final_label": "non_plant",
                "split": split,
                "source": str(src),
                "created_at": to_iso(row["created_at"]),
            }
        )

    if not args.dry_run:
        ensure_dir(manifest_path.parent)
        payload = {
            "database_url": get_database_url(),
            "total_verified_rows": stats.total_verified_rows,
            "exported_rows": stats.exported_rows,
            "items": manifest_items,
        }
        manifest_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    temp_context.cleanup()

    mode = "DRY-RUN" if args.dry_run else "EXPORT"
    print(f"[{mode}] selesai")
    print(f"- Total verified rows      : {stats.total_verified_rows}")
    print(f"- Rows diproses            : {stats.exported_rows}")
    print(f"- Total invalid rows       : {stats.total_invalid_rows}")
    print(f"- Invalid rows diproses    : {stats.exported_invalid_rows}")
    print(f"- Skip label tidak valid   : {stats.skipped_invalid_label}")
    print(f"- Skip file tidak ditemukan: {stats.skipped_missing_file}")
    print(f"- Copy tomato dataset      : {stats.copied_tomato}")
    print(f"- Copy rice dataset        : {stats.copied_rice}")
    print(f"- Copy plant classifier    : {stats.copied_plant_classifier}")
    print(f"- Copy non_plant dataset   : {stats.copied_non_plant}")
    print(f"- Copy raw archive         : {stats.copied_raw_archive}")
    print(f"- Manifest                : {manifest_path}")


if __name__ == "__main__":
    main()
