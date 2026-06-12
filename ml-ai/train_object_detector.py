"""
Train object detector (YOLO) untuk deteksi area penyakit daun.

Prasyarat:
1) Export dataset dulu:
   python export_detection_dataset.py

2) Install dependency detector:
   pip install ultralytics

Output:
- model/disease_detector.pt
- model/disease_detector_labels.json
"""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

try:
    from ultralytics import YOLO
except Exception as err:  # pragma: no cover - tergantung environment
    YOLO = None
    ULTRALYTICS_IMPORT_ERROR = err
else:
    ULTRALYTICS_IMPORT_ERROR = None


def _resolve_best_weights_path(train_result, project: Path, run_name: str) -> Path:
    save_dir = getattr(train_result, "save_dir", None)
    if save_dir is None:
        save_dir = getattr(getattr(train_result, "trainer", None), "save_dir", None)
    if save_dir is None:
        save_dir = project / run_name
    save_dir = Path(save_dir)
    best = save_dir / "weights" / "best.pt"
    if best.exists():
        return best
    last = save_dir / "weights" / "last.pt"
    if last.exists():
        return last
    raise FileNotFoundError(f"File weights tidak ditemukan di {save_dir / 'weights'}")


def _load_class_keys(classes_meta_path: Path, model_obj) -> list[str]:
    if classes_meta_path.exists():
        try:
            payload = json.loads(classes_meta_path.read_text(encoding="utf-8"))
            keys = payload.get("class_keys")
            if isinstance(keys, list) and keys and all(isinstance(x, str) for x in keys):
                return keys
        except Exception:
            pass

    names = getattr(model_obj, "names", None)
    if isinstance(names, dict):
        out = []
        for idx in sorted(names.keys()):
            out.append(str(names[idx]))
        return out
    if isinstance(names, list):
        return [str(x) for x in names]
    return []


def main():
    parser = argparse.ArgumentParser(description="Train YOLO object detector untuk penyakit daun.")
    parser.add_argument("--data", default="dataset/detector/data.yaml", help="Path data.yaml YOLO.")
    parser.add_argument("--classes-meta", default="dataset/detector/classes.json", help="Path classes.json hasil export.")
    parser.add_argument("--model", default="yolov8n.pt", help="Base model YOLO.")
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="", help="Contoh: cpu, 0, 0,1. Kosong = auto.")
    parser.add_argument("--patience", type=int, default=20)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--project", default="model/runs/detect", help="Folder output run YOLO.")
    parser.add_argument("--name", default="disease_detector", help="Nama run YOLO.")
    parser.add_argument("--output-model", default="model/disease_detector.pt", help="Path output model final.")
    parser.add_argument(
        "--output-labels",
        default="model/disease_detector_labels.json",
        help="Path metadata label detector.",
    )
    args = parser.parse_args()

    if YOLO is None:
        raise RuntimeError(
            "ultralytics belum tersedia. Install dulu dengan `pip install ultralytics`. "
            f"Detail error: {ULTRALYTICS_IMPORT_ERROR}"
        )

    script_dir = Path(__file__).resolve().parent
    data_path = (script_dir / args.data).resolve()
    classes_meta_path = (script_dir / args.classes_meta).resolve()
    project_path = (script_dir / args.project).resolve()
    output_model_path = (script_dir / args.output_model).resolve()
    output_labels_path = (script_dir / args.output_labels).resolve()

    if not data_path.exists():
        raise FileNotFoundError(f"data.yaml tidak ditemukan: {data_path}")

    project_path.mkdir(parents=True, exist_ok=True)
    output_model_path.parent.mkdir(parents=True, exist_ok=True)
    output_labels_path.parent.mkdir(parents=True, exist_ok=True)

    print("[INFO] Memuat base model:", args.model)
    model = YOLO(args.model)

    train_kwargs = {
        "data": str(data_path),
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "patience": args.patience,
        "project": str(project_path),
        "name": args.name,
        "workers": args.workers,
        "exist_ok": True,
        "verbose": True,
    }
    if args.device.strip():
        train_kwargs["device"] = args.device.strip()

    print("[INFO] Training detector...")
    result = model.train(**train_kwargs)

    best_path = _resolve_best_weights_path(result, project_path, args.name)
    shutil.copy2(best_path, output_model_path)

    trained_model = YOLO(str(output_model_path))
    class_keys = _load_class_keys(classes_meta_path, trained_model)

    labels_payload = {
        "class_keys": class_keys,
        "num_classes": len(class_keys),
        "source_data_yaml": str(data_path),
        "source_weights": str(best_path),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    output_labels_path.write_text(json.dumps(labels_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n✅ Training object detector selesai")
    print(f"- Best weights source      : {best_path}")
    print(f"- Output model             : {output_model_path}")
    print(f"- Output label metadata    : {output_labels_path}")
    print(f"- Num classes              : {len(class_keys)}")


if __name__ == "__main__":
    main()

