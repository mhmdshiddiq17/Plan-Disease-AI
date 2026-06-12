"""
Export anotasi bbox verified ke format dataset YOLO untuk object detection.

Sumber data:
- PostgreSQL analyses (kolom bbox_json + final_label/label)
- Gambar upload supervisor dari local storage atau S3/MinIO

Output:
- dataset/detector/images/train, dataset/detector/images/val
- dataset/detector/labels/train, dataset/detector/labels/val
- dataset/detector/data.yaml
- dataset/detector/classes.json

Contoh:
    python export_detection_dataset.py
    python export_detection_dataset.py --dry-run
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
from typing import Optional

from PIL import Image
from sqlalchemy import select

from db import analyses_table, get_database_url, get_engine
from storage import get_storage, key_from_upload_path

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
PREFERRED_CLASS_ORDER = ["tomato_disease"]


def to_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def stable_split(analysis_id: str, train_ratio: float) -> str:
    digest = hashlib.sha1(analysis_id.encode("utf-8")).digest()
    bucket = int.from_bytes(digest[:2], "big") % 100
    return "train" if bucket < int(train_ratio * 100) else "val"


def safe_ext(path: Path) -> str:
    ext = path.suffix.lower()
    return ext if ext in IMAGE_EXTS else ".jpg"


def ensure_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)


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


def normalize_detector_label(plant_type: str, final_label: str, fallback_label: str) -> Optional[str]:
    key = to_key(final_label or fallback_label or "")
    if not key:
        return None

    if plant_type == "tomato":
        if key in {"diseased", "tomato_disease", "tomato_diseased", "sakit"}:
            return "tomato_disease"
        return None

    if plant_type == "rice":
        if key == "unknown" or "healthy" in key:
            return None
        return key

    return None


def clamp_bbox(x: float, y: float, w: float, h: float, img_w: int, img_h: int):
    x1 = max(0.0, min(float(img_w - 1), x))
    y1 = max(0.0, min(float(img_h - 1), y))
    x2 = max(0.0, min(float(img_w), x + w))
    y2 = max(0.0, min(float(img_h), y + h))
    bw = max(0.0, x2 - x1)
    bh = max(0.0, y2 - y1)
    if bw < 1.0 or bh < 1.0:
        return None
    return x1, y1, bw, bh


def to_yolo_xywh(x: float, y: float, w: float, h: float, img_w: int, img_h: int):
    cx = (x + (w / 2.0)) / float(img_w)
    cy = (y + (h / 2.0)) / float(img_h)
    nw = w / float(img_w)
    nh = h / float(img_h)
    return cx, cy, nw, nh


@dataclass
class ExportStats:
    total_rows: int = 0
    usable_rows: int = 0
    skipped_missing_file: int = 0
    skipped_invalid_label: int = 0
    skipped_invalid_bbox: int = 0
    exported_images: int = 0
    exported_boxes: int = 0


def ordered_class_keys(keys: list[str]) -> list[str]:
    out = []
    for k in PREFERRED_CLASS_ORDER:
        if k in keys:
            out.append(k)
    out.extend([k for k in sorted(keys) if k not in out])
    return out


def fetch_rows():
    stmt = (
        select(
            analyses_table.c.id,
            analyses_table.c.image_path,
            analyses_table.c.plant_type,
            analyses_table.c.final_label,
            analyses_table.c.label,
            analyses_table.c.bbox_json,
            analyses_table.c.annotation_status,
            analyses_table.c.is_valid_input,
            analyses_table.c.created_at,
        )
        .where(
            analyses_table.c.annotation_status == "verified",
            analyses_table.c.is_valid_input.is_(True),
            analyses_table.c.bbox_json.is_not(None),
        )
        .order_by(analyses_table.c.created_at.asc())
    )
    with get_engine().connect() as conn:
        return conn.execute(stmt).mappings().all()


def main():
    parser = argparse.ArgumentParser(description="Export YOLO dataset dari verified bbox annotations.")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi tanpa menulis file.")
    parser.add_argument("--train-ratio", type=float, default=0.85, help="Rasio split train. Default: 0.85")
    parser.add_argument(
        "--out-dir",
        default="dataset/detector",
        help="Folder output dataset YOLO. Default: dataset/detector",
    )
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    uploads_dir = script_dir / "uploads"
    root_uploads_dir = script_dir.parent / "uploads"
    out_dir = (script_dir / args.out_dir).resolve()

    image_dirs = {
        "train": out_dir / "images" / "train",
        "val": out_dir / "images" / "val",
    }
    label_dirs = {
        "train": out_dir / "labels" / "train",
        "val": out_dir / "labels" / "val",
    }
    data_yaml_path = out_dir / "data.yaml"
    classes_json_path = out_dir / "classes.json"

    rows = fetch_rows()

    stats = ExportStats(total_rows=len(rows))
    prepared_samples: list[dict] = []
    class_keys_set: set[str] = set()

    temp_context = tempfile.TemporaryDirectory()
    temp_dir = Path(temp_context.name)

    for row in rows:
        analysis_id = str(row["id"] or "").strip()
        if not analysis_id:
            continue

        plant_type = str(row["plant_type"] or "").strip().lower()
        final_label = str(row["final_label"] or "").strip()
        fallback_label = str(row["label"] or "").strip()
        class_key = normalize_detector_label(plant_type, final_label, fallback_label)
        if not class_key:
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

        try:
            with Image.open(src) as img:
                img_w, img_h = img.size
        except Exception:
            stats.skipped_missing_file += 1
            continue

        if img_w <= 1 or img_h <= 1:
            stats.skipped_invalid_bbox += 1
            continue

        try:
            bbox_value = row["bbox_json"] or []
            raw_boxes = json.loads(bbox_value) if isinstance(bbox_value, str) else bbox_value
        except Exception:
            raw_boxes = []

        if not isinstance(raw_boxes, list) or not raw_boxes:
            stats.skipped_invalid_bbox += 1
            continue

        yolo_boxes = []
        for box in raw_boxes:
            if not isinstance(box, dict):
                continue
            try:
                x = float(box.get("x", 0))
                y = float(box.get("y", 0))
                w = float(box.get("w", 0))
                h = float(box.get("h", 0))
            except Exception:
                continue

            clamped = clamp_bbox(x, y, w, h, img_w, img_h)
            if clamped is None:
                continue
            cx, cy, nw, nh = to_yolo_xywh(*clamped, img_w, img_h)
            yolo_boxes.append((cx, cy, nw, nh))

        if not yolo_boxes:
            stats.skipped_invalid_bbox += 1
            continue

        split = stable_split(analysis_id, args.train_ratio)
        ext = safe_ext(src)
        dst_image_name = f"det_{analysis_id}{ext}"

        prepared_samples.append(
            {
                "analysis_id": analysis_id,
                "class_key": class_key,
                "split": split,
                "src": src,
                "dst_image_name": dst_image_name,
                "yolo_boxes": yolo_boxes,
            }
        )
        class_keys_set.add(class_key)

    class_keys = ordered_class_keys(list(class_keys_set))
    class_to_idx = {key: idx for idx, key in enumerate(class_keys)}

    # Pastikan train/val sama-sama terisi saat jumlah data sangat kecil.
    if len(prepared_samples) >= 2:
        train_count = sum(1 for s in prepared_samples if s["split"] == "train")
        val_count = sum(1 for s in prepared_samples if s["split"] == "val")
        if train_count == 0:
            prepared_samples[0]["split"] = "train"
        if val_count == 0:
            prepared_samples[-1]["split"] = "val"

    if not args.dry_run:
        # Bersihkan export lama agar split tidak menyisakan file stale.
        for directory in [image_dirs["train"], image_dirs["val"], label_dirs["train"], label_dirs["val"]]:
            if directory.exists():
                shutil.rmtree(directory)

    for sample in prepared_samples:
        split = sample["split"]
        src = sample["src"]
        class_key = sample["class_key"]
        class_idx = class_to_idx[class_key]
        yolo_boxes = sample["yolo_boxes"]
        image_name = sample["dst_image_name"]

        dst_img = image_dirs[split] / image_name
        dst_lbl = label_dirs[split] / f"{Path(image_name).stem}.txt"

        label_lines = [
            f"{class_idx} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}"
            for (cx, cy, nw, nh) in yolo_boxes
        ]

        if not args.dry_run:
            ensure_dir(dst_img.parent)
            ensure_dir(dst_lbl.parent)
            if not dst_img.exists():
                shutil.copy2(src, dst_img)
            dst_lbl.write_text("\n".join(label_lines) + "\n", encoding="utf-8")

        stats.usable_rows += 1
        stats.exported_images += 1
        stats.exported_boxes += len(label_lines)

    yaml_lines = [
        f"path: {out_dir}",
        "train: images/train",
        "val: images/val",
        "names:",
    ]
    for idx, class_key in enumerate(class_keys):
        yaml_lines.append(f"  {idx}: {class_key}")

    classes_payload = {
        "class_keys": class_keys,
        "num_classes": len(class_keys),
        "total_rows": stats.total_rows,
        "usable_rows": stats.usable_rows,
    }

    if not args.dry_run:
        ensure_dir(out_dir)
        data_yaml_path.write_text("\n".join(yaml_lines) + "\n", encoding="utf-8")
        classes_json_path.write_text(json.dumps(classes_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    mode = "DRY-RUN" if args.dry_run else "EXPORT"
    print(f"[{mode}] YOLO dataset export selesai")
    print(f"- Database URL            : {get_database_url()}")
    print(f"- Output dir              : {out_dir}")
    print(f"- Total rows              : {stats.total_rows}")
    print(f"- Usable rows             : {stats.usable_rows}")
    print(f"- Skip missing file       : {stats.skipped_missing_file}")
    print(f"- Skip invalid label      : {stats.skipped_invalid_label}")
    print(f"- Skip invalid bbox       : {stats.skipped_invalid_bbox}")
    print(f"- Exported images         : {stats.exported_images}")
    print(f"- Exported boxes          : {stats.exported_boxes}")
    print(f"- Num classes             : {len(class_keys)}")
    print(f"- data.yaml               : {data_yaml_path}")
    print(f"- classes.json            : {classes_json_path}")
    temp_context.cleanup()


if __name__ == "__main__":
    main()
