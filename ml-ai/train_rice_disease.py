"""
Script training model Rice Disease Classifier (Stage 2b).

Script ini mendukung jumlah kelas dinamis berdasarkan folder pada:
    dataset/rice/train/<nama_kelas>

Contoh kelas saat ini:
  - Bacterial Leaf Blight
  - Brown Spot
  - Healthy Rice Leaf
  - Leaf Blast
  - Leaf scald
  - Sheath Blight

Cara pakai:
    python train_rice_disease.py

Output:
    - model/rice_disease_model.keras
    - model/rice_disease_labels.json  (metadata label untuk inference)
"""

import json
import re
import argparse
from datetime import datetime, timezone
from pathlib import Path

import tensorflow as tf
from tensorflow.keras import layers
from tensorflow.keras.applications import MobileNetV2
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

# ── Konfigurasi ──────────────────────────────────────────────────────────────

IMG_SIZE = 224
BATCH_SIZE = 32
EPOCHS_HEAD = 20
EPOCHS_FINETUNE = 12
FINE_TUNE_LAST_N = 40

TRAIN_DIR = Path("dataset/rice/train")
VAL_DIR = Path("dataset/rice/validation")
TEST_DIR = Path("dataset/rice/test")
MODEL_OUTPUT = Path("model/rice_disease_model.keras")
LABELS_OUTPUT = Path("model/rice_disease_labels.json")


# ── Utilitas ─────────────────────────────────────────────────────────────────

def to_key(class_name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", class_name.strip().lower()).strip("_")


def discover_class_names(train_dir: Path) -> list[str]:
    if not train_dir.exists():
        raise FileNotFoundError(f"Folder train tidak ditemukan: {train_dir}")
    classes = sorted([p.name for p in train_dir.iterdir() if p.is_dir()])
    if len(classes) < 2:
        raise ValueError("Kelas pada dataset/rice/train minimal harus 2 folder.")
    return classes


def validate_split_structure(class_names: list[str]):
    for split_dir in [VAL_DIR, TEST_DIR]:
        if not split_dir.exists():
            raise FileNotFoundError(f"Folder tidak ditemukan: {split_dir}")
        missing = [name for name in class_names if not (split_dir / name).exists()]
        if missing:
            raise ValueError(
                f"Folder kelas pada {split_dir} tidak lengkap. "
                f"Missing: {missing}"
            )


def count_images(directory: Path) -> int:
    exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".JPG", ".JPEG", ".PNG", ".WEBP", ".BMP"}
    return sum(1 for p in directory.rglob("*") if p.is_file() and p.suffix in exts)


def print_dataset_summary(class_names: list[str]):
    print("\nRingkasan dataset:")
    for split_name, split_dir in [("train", TRAIN_DIR), ("validation", VAL_DIR), ("test", TEST_DIR)]:
        print(f"[{split_name}]")
        total = 0
        for cls in class_names:
            n = count_images(split_dir / cls)
            total += n
            print(f"  - {cls}: {n}")
        print(f"  total {split_name}: {total}")


def load_dataset(directory: Path, class_names: list[str], shuffle: bool = True):
    return tf.keras.utils.image_dataset_from_directory(
        directory,
        labels="inferred",
        label_mode="categorical",
        class_names=class_names,
        image_size=(IMG_SIZE, IMG_SIZE),
        batch_size=BATCH_SIZE,
        shuffle=shuffle,
        seed=42,
    )


# ── Persiapan data ───────────────────────────────────────────────────────────

parser = argparse.ArgumentParser()
parser.add_argument(
    "--dry-run",
    action="store_true",
    help="Validasi struktur dataset dan class mapping tanpa training.",
)
parser.add_argument("--epochs-head", type=int, default=EPOCHS_HEAD)
parser.add_argument("--epochs-finetune", type=int, default=EPOCHS_FINETUNE)
parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
args = parser.parse_args()

EPOCHS_HEAD = args.epochs_head
EPOCHS_FINETUNE = args.epochs_finetune
BATCH_SIZE = args.batch_size

CLASS_NAMES = discover_class_names(TRAIN_DIR)
validate_split_structure(CLASS_NAMES)
CLASS_KEYS = [to_key(name) for name in CLASS_NAMES]
NUM_CLASSES = len(CLASS_NAMES)

print("Class names:", CLASS_NAMES)
print("Class keys :", CLASS_KEYS)
print_dataset_summary(CLASS_NAMES)

if args.dry_run:
    print("\n✅ Dry run selesai. Dataset siap untuk retrain.")
    raise SystemExit(0)

train_ds = load_dataset(TRAIN_DIR, CLASS_NAMES, shuffle=True)
val_ds = load_dataset(VAL_DIR, CLASS_NAMES, shuffle=False)
test_ds = load_dataset(TEST_DIR, CLASS_NAMES, shuffle=False)

AUTOTUNE = tf.data.AUTOTUNE
train_ds = train_ds.prefetch(AUTOTUNE)
val_ds = val_ds.prefetch(AUTOTUNE)
test_ds = test_ds.prefetch(AUTOTUNE)


# ── Augmentasi ───────────────────────────────────────────────────────────────

data_augmentation = tf.keras.Sequential([
    layers.RandomFlip("horizontal_and_vertical"),
    layers.RandomRotation(0.2),
    layers.RandomZoom(0.2),
    layers.RandomBrightness(0.15),
    layers.RandomContrast(0.1),
])


# ── Model: Transfer Learning MobileNetV2 ────────────────────────────────────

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
x = layers.Dense(192, activation="relu")(x)
x = layers.Dropout(0.4)(x)
outputs = layers.Dense(NUM_CLASSES, activation="softmax")(x)

model = tf.keras.Model(inputs, outputs)
model.compile(
    optimizer=tf.keras.optimizers.Adam(learning_rate=1e-4),
    loss="categorical_crossentropy",
    metrics=["accuracy"],
)
model.summary()


# ── Training Phase 1: Frozen base ────────────────────────────────────────────

print("\n[Phase 1] Training classification head (base frozen)...")
model.fit(
    train_ds,
    validation_data=val_ds,
    epochs=EPOCHS_HEAD,
    callbacks=[
        tf.keras.callbacks.EarlyStopping(
            monitor="val_accuracy",
            patience=6,
            restore_best_weights=True,
            verbose=1,
        ),
        tf.keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss",
            factor=0.5,
            patience=3,
            verbose=1,
        ),
    ],
)


# ── Training Phase 2: Fine-tuning ───────────────────────────────────────────

print(f"\n[Phase 2] Fine-tuning {FINE_TUNE_LAST_N} layer terakhir base model...")
base_model.trainable = True
for layer in base_model.layers[:-FINE_TUNE_LAST_N]:
    layer.trainable = False

model.compile(
    optimizer=tf.keras.optimizers.Adam(learning_rate=1e-5),
    loss="categorical_crossentropy",
    metrics=["accuracy"],
)

model.fit(
    train_ds,
    validation_data=val_ds,
    epochs=EPOCHS_FINETUNE,
    callbacks=[
        tf.keras.callbacks.EarlyStopping(
            monitor="val_accuracy",
            patience=4,
            restore_best_weights=True,
            verbose=1,
        ),
    ],
)


# ── Evaluasi ─────────────────────────────────────────────────────────────────

test_loss, test_acc = model.evaluate(test_ds, verbose=0)
print(f"\nTest accuracy: {test_acc * 100:.2f}%")
print(f"Test loss: {test_loss:.4f}")


# ── Simpan model & metadata label ───────────────────────────────────────────

MODEL_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
model.save(str(MODEL_OUTPUT))

metadata = {
    "class_names": CLASS_NAMES,
    "class_keys": CLASS_KEYS,
    "healthy_class_keys": [key for key in CLASS_KEYS if "healthy" in key],
    "generated_at": datetime.now(timezone.utc).isoformat(),
}
LABELS_OUTPUT.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

print(f"\n✅ Rice disease model tersimpan di: {MODEL_OUTPUT}")
print(f"✅ Metadata label tersimpan di: {LABELS_OUTPUT}")
print("   Kelas output (index):")
for i, (name, key) in enumerate(zip(CLASS_NAMES, CLASS_KEYS)):
    print(f"   {i}: {name}  ->  {key}")
