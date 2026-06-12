"""
Script training model Plant Classifier (Stage 1).

Model ini menentukan jenis input:
  - tomato
  - rice
  - non_plant (opsional, jika dataset tersedia)

Cara pakai:
    python train_plant_classifier.py

Output:
    - model/plant_classifier.keras
    - model/plant_classifier_labels.json
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import tensorflow as tf
from tensorflow.keras import layers
from tensorflow.keras.applications import MobileNetV2
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

# ── Konfigurasi ──────────────────────────────────────────────────────────────

IMG_SIZE = 224
BATCH_SIZE = 32
EPOCHS_HEAD = 15
EPOCHS_FINETUNE = 10
FINE_TUNE_LAST_N = 30

TRAIN_DIR = Path("dataset/plant_classifier/train")
VAL_DIR = Path("dataset/plant_classifier/validation")
TEST_DIR = Path("dataset/plant_classifier/test")
MODEL_OUTPUT = Path("model/plant_classifier.keras")
LABELS_OUTPUT = Path("model/plant_classifier_labels.json")

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".JPG", ".JPEG", ".PNG", ".WEBP", ".BMP"}
PREFERRED_CLASS_ORDER = ["tomato", "rice", "non_plant"]


# ── Utilitas ─────────────────────────────────────────────────────────────────

def to_key(class_name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", class_name.strip().lower()).strip("_")


def discover_class_names(train_dir: Path) -> list[str]:
    if not train_dir.exists():
        raise FileNotFoundError(f"Folder train tidak ditemukan: {train_dir}")

    available = sorted([p.name for p in train_dir.iterdir() if p.is_dir()])
    if len(available) < 2:
        raise ValueError("Minimal dibutuhkan 2 kelas pada dataset/plant_classifier/train.")

    ordered = [name for name in PREFERRED_CLASS_ORDER if name in available]
    ordered.extend([name for name in available if name not in ordered])
    return ordered


def validate_split_structure(class_names: list[str]):
    for split_dir in [VAL_DIR, TEST_DIR]:
        if not split_dir.exists():
            raise FileNotFoundError(f"Folder tidak ditemukan: {split_dir}")
        missing = [name for name in class_names if not (split_dir / name).exists()]
        if missing:
            raise ValueError(
                f"Folder kelas pada {split_dir} tidak lengkap. Missing: {missing}"
            )


def count_images(directory: Path) -> int:
    return sum(
        1
        for p in directory.rglob("*")
        if p.is_file() and p.suffix in IMAGE_EXTS
    )


def print_dataset_summary(class_names: list[str]):
    print("\nRingkasan dataset plant classifier:")
    for split_name, split_dir in [("train", TRAIN_DIR), ("validation", VAL_DIR), ("test", TEST_DIR)]:
        print(f"[{split_name}]")
        total = 0
        for cls in class_names:
            n = count_images(split_dir / cls)
            total += n
            print(f"  - {cls}: {n}")
        print(f"  total {split_name}: {total}")


def compute_class_weight(class_names: list[str]) -> dict[int, float]:
    counts = [count_images(TRAIN_DIR / cls) for cls in class_names]
    if any(c == 0 for c in counts):
        raise ValueError(f"Ada kelas dengan jumlah 0 gambar: {dict(zip(class_names, counts))}")

    total = float(sum(counts))
    num_classes = float(len(class_names))
    return {
        idx: total / (num_classes * float(count))
        for idx, count in enumerate(counts)
    }


def load_dataset(directory: Path, class_names: list[str], label_mode: str, batch_size: int, shuffle: bool):
    return tf.keras.utils.image_dataset_from_directory(
        directory,
        labels="inferred",
        label_mode=label_mode,
        class_names=class_names,
        image_size=(IMG_SIZE, IMG_SIZE),
        batch_size=batch_size,
        shuffle=shuffle,
        seed=42,
    )


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Train model plant classifier (tomato/rice/non_plant).")
    parser.add_argument("--epochs-head", type=int, default=EPOCHS_HEAD)
    parser.add_argument("--epochs-finetune", type=int, default=EPOCHS_FINETUNE)
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validasi struktur dataset tanpa training.",
    )
    args = parser.parse_args()

    class_names = discover_class_names(TRAIN_DIR)
    validate_split_structure(class_names)
    class_keys = [to_key(name) for name in class_names]
    num_classes = len(class_names)
    is_binary = num_classes == 2
    label_mode = "binary" if is_binary else "int"

    print("Class names:", class_names)
    print("Class keys :", class_keys)
    print_dataset_summary(class_names)

    if "non_plant" not in class_names:
        print(
            "\n[WARN] Kelas 'non_plant' belum ditemukan. "
            "Model tetap dilatih, tetapi belum bisa menolak gambar non-tanaman secara optimal."
        )

    if args.dry_run:
        print("\n✅ Dry run selesai. Dataset siap untuk training.")
        return

    train_ds = load_dataset(TRAIN_DIR, class_names, label_mode, args.batch_size, shuffle=True)
    val_ds = load_dataset(VAL_DIR, class_names, label_mode, args.batch_size, shuffle=False)
    test_ds = load_dataset(TEST_DIR, class_names, label_mode, args.batch_size, shuffle=False)

    print("Dataset class order:", train_ds.class_names)

    class_weight = compute_class_weight(class_names)
    print("Class weight:", {class_names[i]: round(w, 4) for i, w in class_weight.items()})

    AUTOTUNE = tf.data.AUTOTUNE
    train_ds = train_ds.prefetch(AUTOTUNE)
    val_ds = val_ds.prefetch(AUTOTUNE)
    test_ds = test_ds.prefetch(AUTOTUNE)

    data_augmentation = tf.keras.Sequential([
        layers.RandomFlip("horizontal"),
        layers.RandomRotation(0.15),
        layers.RandomZoom(0.1),
        layers.RandomBrightness(0.1),
        layers.RandomContrast(0.1),
    ])

    base_model = MobileNetV2(
        input_shape=(IMG_SIZE, IMG_SIZE, 3),
        include_top=False,
        weights="imagenet",
    )
    base_model.trainable = False

    inputs = tf.keras.Input(shape=(IMG_SIZE, IMG_SIZE, 3))
    x = data_augmentation(inputs)
    x = preprocess_input(x)
    x = base_model(x, training=False)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dropout(0.35)(x)

    if is_binary:
        outputs = layers.Dense(1, activation="sigmoid")(x)
        loss_name = "binary_crossentropy"
    else:
        outputs = layers.Dense(num_classes, activation="softmax")(x)
        loss_name = "sparse_categorical_crossentropy"

    model = tf.keras.Model(inputs, outputs)
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=1e-4),
        loss=loss_name,
        metrics=["accuracy"],
    )
    model.summary()

    print("\n[Phase 1] Training classification head (base frozen)...")
    model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=args.epochs_head,
        class_weight=class_weight,
        callbacks=[
            tf.keras.callbacks.EarlyStopping(
                monitor="val_accuracy",
                patience=5,
                restore_best_weights=True,
                verbose=1,
            ),
            tf.keras.callbacks.ReduceLROnPlateau(
                monitor="val_loss",
                factor=0.5,
                patience=2,
                verbose=1,
            ),
        ],
    )

    print(f"\n[Phase 2] Fine-tuning {FINE_TUNE_LAST_N} layer terakhir base model...")
    base_model.trainable = True
    for layer in base_model.layers[:-FINE_TUNE_LAST_N]:
        layer.trainable = False

    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=1e-5),
        loss=loss_name,
        metrics=["accuracy"],
    )

    model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=args.epochs_finetune,
        class_weight=class_weight,
        callbacks=[
            tf.keras.callbacks.EarlyStopping(
                monitor="val_accuracy",
                patience=4,
                restore_best_weights=True,
                verbose=1,
            ),
        ],
    )

    test_loss, test_acc = model.evaluate(test_ds, verbose=0)
    print(f"\nTest accuracy: {test_acc * 100:.2f}%")
    print(f"Test loss: {test_loss:.4f}")

    MODEL_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    model.save(str(MODEL_OUTPUT))

    metadata = {
        "class_names": class_names,
        "class_keys": class_keys,
        "label_mode": label_mode,
        "has_non_plant": "non_plant" in class_names,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    LABELS_OUTPUT.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\n✅ Plant classifier tersimpan di: {MODEL_OUTPUT}")
    print(f"✅ Metadata label tersimpan di: {LABELS_OUTPUT}")
    for i, (name, key) in enumerate(zip(class_names, class_keys)):
        print(f"   {i}: {name} -> {key}")


if __name__ == "__main__":
    main()
