"""
Pipeline retrain + evaluasi + rollback model otomatis.

Alur:
1) Export dataset verified dari manager (opsional)
2) Backup model aktif
3) Evaluasi baseline model aktif
4) Retrain model
5) Evaluasi model baru
6) Jika performa turun melewati ambang -> rollback dari backup

Contoh:
    python retrain_pipeline.py
    python retrain_pipeline.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np
import tensorflow as tf

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
PREFERRED_PLANT_CLASS_ORDER = ["tomato", "rice", "non_plant"]


@dataclass
class ModelTarget:
    name: str
    model_path: Path
    train_cmd: list[str]


def count_images(directory: Path) -> int:
    if not directory.exists():
        return 0
    return sum(
        1
        for p in directory.rglob("*")
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )


def load_binary_dataset(directory: Path, class_names: list[str], image_size: int = 224, batch_size: int = 32):
    return tf.keras.utils.image_dataset_from_directory(
        directory,
        labels="inferred",
        label_mode="binary",
        class_names=class_names,
        image_size=(image_size, image_size),
        batch_size=batch_size,
        shuffle=False,
    )


def load_categorical_dataset(
    directory: Path,
    class_names: list[str],
    image_size: int = 224,
    batch_size: int = 32,
):
    return tf.keras.utils.image_dataset_from_directory(
        directory,
        labels="inferred",
        label_mode="categorical",
        class_names=class_names,
        image_size=(image_size, image_size),
        batch_size=batch_size,
        shuffle=False,
    )


def load_integer_dataset(
    directory: Path,
    class_names: list[str],
    image_size: int = 224,
    batch_size: int = 32,
):
    return tf.keras.utils.image_dataset_from_directory(
        directory,
        labels="inferred",
        label_mode="int",
        class_names=class_names,
        image_size=(image_size, image_size),
        batch_size=batch_size,
        shuffle=False,
    )


def evaluate_binary(model_path: Path, test_dir: Path, class_names: list[str]) -> Optional[dict]:
    if not model_path.exists() or not test_dir.exists():
        return None
    if any(not (test_dir / cls).exists() for cls in class_names):
        return None

    ds = load_binary_dataset(test_dir, class_names)
    ds = ds.prefetch(tf.data.AUTOTUNE)
    model = tf.keras.models.load_model(str(model_path))
    loss, accuracy = model.evaluate(ds, verbose=0)
    return {
        "loss": float(loss),
        "accuracy": float(accuracy),
        "samples": count_images(test_dir),
        "classes": class_names,
    }


def evaluate_rice(model_path: Path, train_dir: Path, test_dir: Path) -> Optional[dict]:
    if not model_path.exists() or not train_dir.exists() or not test_dir.exists():
        return None

    class_names = sorted([p.name for p in train_dir.iterdir() if p.is_dir()])
    if len(class_names) < 2:
        return None
    if any(not (test_dir / cls).exists() for cls in class_names):
        return None

    ds = load_categorical_dataset(test_dir, class_names)
    ds = ds.prefetch(tf.data.AUTOTUNE)
    model = tf.keras.models.load_model(str(model_path))
    loss, accuracy = model.evaluate(ds, verbose=0)
    return {
        "loss": float(loss),
        "accuracy": float(accuracy),
        "samples": count_images(test_dir),
        "classes": class_names,
    }


def load_plant_class_names(model_dir: Path, dataset_dir: Path) -> Optional[list[str]]:
    meta_path = model_dir / "plant_classifier_labels.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            class_names = meta.get("class_names")
            if isinstance(class_names, list) and class_names and all(isinstance(x, str) for x in class_names):
                return class_names
        except Exception:
            pass

    train_dir = dataset_dir / "plant_classifier" / "train"
    if train_dir.exists():
        available = sorted([p.name for p in train_dir.iterdir() if p.is_dir()])
        if len(available) >= 2:
            ordered = [name for name in PREFERRED_PLANT_CLASS_ORDER if name in available]
            ordered.extend([name for name in available if name not in ordered])
            return ordered

    # Fallback legacy 2 kelas
    return ["tomato", "rice"]


def evaluate_plant_classifier(model_path: Path, model_dir: Path, dataset_dir: Path) -> Optional[dict]:
    test_dir = dataset_dir / "plant_classifier" / "test"
    if not model_path.exists() or not test_dir.exists():
        return None

    class_names = load_plant_class_names(model_dir, dataset_dir)
    if not class_names or len(class_names) < 2:
        return None
    if any(not (test_dir / cls).exists() for cls in class_names):
        return None

    ds = load_integer_dataset(test_dir, class_names)
    model = tf.keras.models.load_model(str(model_path))
    probs = np.array(model.predict(ds, verbose=0))

    y_true_batches = []
    for _, labels in ds:
        y_true_batches.append(labels.numpy().astype(np.int64))
    if not y_true_batches:
        return None
    y_true = np.concatenate(y_true_batches).reshape(-1)
    if y_true.size == 0:
        return None

    if probs.ndim == 1:
        probs = probs.reshape(-1, 1)

    if probs.shape[0] != y_true.shape[0]:
        return None

    if probs.shape[-1] == 1:
        y_prob = np.clip(probs.reshape(-1), 1e-7, 1.0 - 1e-7)
        y_pred = (y_prob >= 0.5).astype(np.int64)
        y_float = y_true.astype(np.float32)
        loss = float(-np.mean(y_float * np.log(y_prob) + (1.0 - y_float) * np.log(1.0 - y_prob)))
    else:
        row_sum = np.sum(probs, axis=1, keepdims=True)
        safe_sum = np.where(row_sum <= 0, 1.0, row_sum)
        y_prob = np.clip(probs / safe_sum, 1e-8, 1.0)
        y_pred = np.argmax(y_prob, axis=1).astype(np.int64)
        idx = np.arange(y_true.shape[0])
        picked = y_prob[idx, y_true]
        loss = float(-np.mean(np.log(np.clip(picked, 1e-8, 1.0))))

    accuracy = float(np.mean(y_pred == y_true))
    return {
        "loss": loss,
        "accuracy": accuracy,
        "samples": int(y_true.shape[0]),
        "classes": class_names,
    }


def evaluate_all(script_dir: Path) -> dict:
    model_dir = script_dir / "model"
    dataset_dir = script_dir / "dataset"
    return {
        "tomato_binary": evaluate_binary(
            model_dir / "plant_binary_model.keras",
            dataset_dir / "test",
            ["diseased", "healthy"],
        ),
        "plant_classifier": evaluate_plant_classifier(
            model_dir / "plant_classifier.keras",
            model_dir,
            dataset_dir,
        ),
        "rice_disease": evaluate_rice(
            model_dir / "rice_disease_model.keras",
            dataset_dir / "rice" / "train",
            dataset_dir / "rice" / "test",
        ),
    }


def backup_models(paths: list[Path], backup_dir: Path):
    backup_dir.mkdir(parents=True, exist_ok=True)
    copied = []
    for src in paths:
        if src.exists():
            dst = backup_dir / src.name
            shutil.copy2(src, dst)
            copied.append((src, dst))
    return copied


def rollback_from_backup(paths: list[Path], backup_dir: Path):
    for dst in paths:
        src = backup_dir / dst.name
        if src.exists():
            shutil.copy2(src, dst)


def run_command(cmd: list[str], cwd: Path):
    print(f"[RUN] {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=str(cwd), check=False)


def compare_metrics(baseline: dict, candidate: dict, tolerance: float):
    decisions = []
    rollback_needed = False

    for key, base_metric in baseline.items():
        cand_metric = candidate.get(key)
        if base_metric is None or cand_metric is None:
            decisions.append(
                {
                    "model": key,
                    "status": "skip",
                    "reason": "baseline/candidate metric tidak tersedia",
                }
            )
            continue

        base_acc = float(base_metric["accuracy"])
        cand_acc = float(cand_metric["accuracy"])
        delta = cand_acc - base_acc
        accepted = cand_acc >= (base_acc - tolerance)
        decisions.append(
            {
                "model": key,
                "baseline_accuracy": base_acc,
                "candidate_accuracy": cand_acc,
                "delta": delta,
                "accepted": accepted,
            }
        )
        if not accepted:
            rollback_needed = True

    return rollback_needed, decisions


def main():
    parser = argparse.ArgumentParser(description="Pipeline retrain + evaluasi + rollback model.")
    parser.add_argument("--dry-run", action="store_true", help="Jalankan evaluasi & export dry-run tanpa retrain.")
    parser.add_argument("--skip-export", action="store_true", help="Lewati langkah export verified annotations.")
    parser.add_argument("--skip-train", action="store_true", help="Lewati retrain, hanya evaluasi baseline/candidate.")
    parser.add_argument(
        "--degradation-tolerance",
        type=float,
        default=0.01,
        help="Toleransi penurunan accuracy absolut sebelum rollback. Default: 0.01 (1%).",
    )
    parser.add_argument(
        "--export-train-ratio",
        type=float,
        default=0.85,
        help="Train ratio saat export verified annotations. Default: 0.85",
    )
    parser.add_argument(
        "--include-invalid-non-plant",
        action="store_true",
        help="Saat export, sertakan sampel is_valid_input=0 ke kelas non_plant plant-classifier.",
    )
    parser.add_argument(
        "--train-detector",
        action="store_true",
        help="Aktifkan retrain object detector YOLO (membutuhkan ultralytics).",
    )
    parser.add_argument(
        "--skip-detector-export",
        action="store_true",
        help="Lewati export dataset detector walaupun --train-detector aktif.",
    )
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    model_dir = script_dir / "model"
    backup_root = model_dir / "backups"
    run_root = model_dir / "training_runs"
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    model_targets = [
        ModelTarget("tomato_binary", model_dir / "plant_binary_model.keras", [sys.executable, "train.py"]),
        ModelTarget("plant_classifier", model_dir / "plant_classifier.keras", [sys.executable, "train_plant_classifier.py"]),
        ModelTarget("rice_disease", model_dir / "rice_disease_model.keras", [sys.executable, "train_rice_disease.py"]),
    ]
    if args.train_detector:
        model_targets.append(
            ModelTarget(
                "disease_detector",
                model_dir / "disease_detector.pt",
                [sys.executable, "train_object_detector.py"],
            )
        )
    model_files = [
        target.model_path for target in model_targets
    ] + [
        model_dir / "rice_disease_labels.json",
        model_dir / "plant_classifier_labels.json",
        model_dir / "disease_detector_labels.json",
    ]

    if not args.skip_export:
        export_cmd = [
            sys.executable,
            "export_verified_annotations.py",
            "--train-ratio",
            str(args.export_train_ratio),
        ]
        if args.include_invalid_non_plant:
            export_cmd.append("--include-invalid-non-plant")
        if args.dry_run:
            export_cmd.append("--dry-run")
        export_proc = run_command(export_cmd, script_dir)
        if export_proc.returncode != 0:
            raise RuntimeError("Export verified annotations gagal.")

    if args.train_detector and not args.skip_detector_export:
        detector_export_cmd = [
            sys.executable,
            "export_detection_dataset.py",
            "--train-ratio",
            str(args.export_train_ratio),
        ]
        if args.dry_run:
            detector_export_cmd.append("--dry-run")
        detector_export_proc = run_command(detector_export_cmd, script_dir)
        if detector_export_proc.returncode != 0:
            raise RuntimeError("Export detector dataset gagal.")

    baseline_metrics = evaluate_all(script_dir)
    print("[BASELINE METRICS]")
    print(json.dumps(baseline_metrics, indent=2, ensure_ascii=False))

    if args.dry_run:
        print("Dry-run selesai. Tidak ada retrain/rollback.")
        return

    backup_dir = backup_root / run_id
    backup_models(model_files, backup_dir)
    print(f"[BACKUP] Model aktif dibackup ke: {backup_dir}")

    training_failed = False
    if not args.skip_train:
        for target in model_targets:
            proc = run_command(target.train_cmd, script_dir)
            if proc.returncode != 0:
                print(f"[ERROR] Training gagal pada target: {target.name}")
                training_failed = True
                break

    candidate_metrics = evaluate_all(script_dir)
    print("[CANDIDATE METRICS]")
    print(json.dumps(candidate_metrics, indent=2, ensure_ascii=False))

    rollback_needed = training_failed
    decisions = []
    if not training_failed:
        rollback_needed, decisions = compare_metrics(
            baseline_metrics,
            candidate_metrics,
            tolerance=args.degradation_tolerance,
        )

    if rollback_needed:
        rollback_from_backup(model_files, backup_dir)
        outcome = "rollback"
        print("[ROLLBACK] Model dikembalikan ke versi backup karena training gagal / metrik turun.")
    else:
        outcome = "accept"
        print("[ACCEPT] Model baru diterima.")

    run_root.mkdir(parents=True, exist_ok=True)
    report_path = run_root / f"{run_id}.json"
    report = {
        "run_id": run_id,
        "outcome": outcome,
        "degradation_tolerance": args.degradation_tolerance,
        "baseline_metrics": baseline_metrics,
        "candidate_metrics": candidate_metrics,
        "decisions": decisions,
        "backup_dir": str(backup_dir),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[REPORT] {report_path}")


if __name__ == "__main__":
    main()
