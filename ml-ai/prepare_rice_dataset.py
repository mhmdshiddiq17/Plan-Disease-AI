import shutil
import random
from pathlib import Path

# Lokasi dataset rice yang sudah didownload manual
RAW_DATASET_DIR = Path(__file__).resolve().parent.parent.parent / "rice_leaf_diseases"

# Folder output — path absolut relatif terhadap lokasi script ini
SCRIPT_DIR = Path(__file__).resolve().parent
RICE_OUTPUT_DIR = SCRIPT_DIR / "dataset/rice"
PLANT_CLASSIFIER_DIR = SCRIPT_DIR / "dataset/plant_classifier"

# Pembagian dataset
TRAIN_RATIO = 0.7
VALIDATION_RATIO = 0.15
TEST_RATIO = 0.15

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG"}

# Mapping nama folder asli → nama kelas output (snake_case)
DISEASE_MAP = {
    "Bacterial leaf blight": "bacterial_leaf_blight",
    "Brown spot": "brown_spot",
    "Leaf smut": "leaf_smut",
}

# Maks gambar tomat per split agar seimbang dengan jumlah gambar padi
MAX_TOMATO_PER_SPLIT = 120
MAX_NON_PLANT_PER_SPLIT = 120
NON_PLANT_SOURCE_DIR = SCRIPT_DIR / "dataset/non_plant_raw"

random.seed(42)


def prepare_output_dirs():
    for split in ["train", "validation", "test"]:
        for class_name in DISEASE_MAP.values():
            (RICE_OUTPUT_DIR / split / class_name).mkdir(parents=True, exist_ok=True)
        for plant in ["tomato", "rice", "non_plant"]:
            (PLANT_CLASSIFIER_DIR / split / plant).mkdir(parents=True, exist_ok=True)


def split_data(files):
    random.shuffle(files)
    total = len(files)
    train_end = int(total * TRAIN_RATIO)
    val_end = train_end + int(total * VALIDATION_RATIO)
    return {
        "train": files[:train_end],
        "validation": files[train_end:val_end],
        "test": files[val_end:],
    }


def copy_files(files, dst_dir):
    dst_dir.mkdir(parents=True, exist_ok=True)
    for f in files:
        dst = dst_dir / f.name
        if dst.exists():
            dst = dst_dir / f"{f.stem}_{random.randint(1000, 9999)}{f.suffix}"
        shutil.copy2(f, dst)


def prepare_rice_dataset():
    """Siapkan dataset padi ke dataset/rice/"""
    if not RAW_DATASET_DIR.exists():
        print(f"[ERROR] Folder tidak ditemukan: {RAW_DATASET_DIR}")
        return False

    print(f"\n[1/2] Menyiapkan dataset padi dari: {RAW_DATASET_DIR}")
    total = 0

    for folder_name, class_name in DISEASE_MAP.items():
        src_dir = RAW_DATASET_DIR / folder_name
        if not src_dir.exists():
            print(f"  [SKIP] Folder tidak ditemukan: {src_dir}")
            continue

        files = [f for f in src_dir.rglob("*") if f.is_file() and f.suffix in IMAGE_EXTENSIONS]
        print(f"  {folder_name} → {class_name} ({len(files)} gambar)")

        splits = split_data(files)
        for split, split_files in splits.items():
            copy_files(split_files, RICE_OUTPUT_DIR / split / class_name)
            print(f"    {split}: {len(split_files)}")
            total += len(split_files)

    print(f"  Total padi: {total} gambar → {RICE_OUTPUT_DIR}")
    return True


def prepare_plant_classifier_dataset():
    """
    Siapkan dataset plant_classifier (tomat vs padi vs non_plant) ke dataset/plant_classifier/

    Tomat: ambil dari dataset/train|validation|test (healthy + diseased digabung)
    Padi:  ambil dari dataset/rice/train|validation|test (semua kelas digabung)
    non_plant: ambil dari dataset/non_plant_raw (opsional)
    """
    print(f"\n[2/2] Menyiapkan dataset plant_classifier...")

    tomato_base = SCRIPT_DIR / "dataset"
    rice_base = RICE_OUTPUT_DIR

    for split in ["train", "validation", "test"]:
        # ── Tomat ──
        tomato_files = []
        for cls in ["healthy", "diseased"]:
            src = tomato_base / split / cls
            if src.exists():
                tomato_files += [f for f in src.iterdir() if f.suffix in IMAGE_EXTENSIONS]

        random.shuffle(tomato_files)
        selected_tomato = tomato_files[:MAX_TOMATO_PER_SPLIT]
        copy_files(selected_tomato, PLANT_CLASSIFIER_DIR / split / "tomato")
        print(f"  {split}/tomato: {len(selected_tomato)} gambar")

        # ── Padi ──
        rice_files = []
        rice_split_dir = rice_base / split
        if rice_split_dir.exists():
            for cls_dir in rice_split_dir.iterdir():
                if cls_dir.is_dir():
                    for f in cls_dir.iterdir():
                        if f.suffix in IMAGE_EXTENSIONS:
                            # Prefix nama file dengan nama kelas agar unik
                            dst = PLANT_CLASSIFIER_DIR / split / "rice" / f"{cls_dir.name}_{f.name}"
                            if not dst.exists():
                                shutil.copy2(f, dst)
                            rice_files.append(f)

        print(f"  {split}/rice:   {len(rice_files)} gambar")

    non_plant_count = {"train": 0, "validation": 0, "test": 0}
    if NON_PLANT_SOURCE_DIR.exists():
        split_dirs_exist = all((NON_PLANT_SOURCE_DIR / split).exists() for split in ["train", "validation", "test"])

        if split_dirs_exist:
            for split in ["train", "validation", "test"]:
                files = [
                    f for f in (NON_PLANT_SOURCE_DIR / split).rglob("*")
                    if f.is_file() and f.suffix in IMAGE_EXTENSIONS
                ]
                random.shuffle(files)
                selected = files[:MAX_NON_PLANT_PER_SPLIT]
                copy_files(selected, PLANT_CLASSIFIER_DIR / split / "non_plant")
                non_plant_count[split] = len(selected)
        else:
            files = [
                f for f in NON_PLANT_SOURCE_DIR.rglob("*")
                if f.is_file() and f.suffix in IMAGE_EXTENSIONS
            ]
            split_map = split_data(files)
            for split, split_files in split_map.items():
                selected = split_files[:MAX_NON_PLANT_PER_SPLIT]
                copy_files(selected, PLANT_CLASSIFIER_DIR / split / "non_plant")
                non_plant_count[split] = len(selected)

        print("  non_plant source:", NON_PLANT_SOURCE_DIR)
    else:
        print(f"  [WARN] non_plant source belum ada: {NON_PLANT_SOURCE_DIR}")

    for split in ["train", "validation", "test"]:
        print(f"  {split}/non_plant: {non_plant_count[split]} gambar")

    print(f"  Dataset plant_classifier siap di: {PLANT_CLASSIFIER_DIR}")


def main():
    prepare_output_dirs()

    # Step 1: siapkan dataset padi (skip jika sudah ada)
    rice_train = RICE_OUTPUT_DIR / "train" / "bacterial_leaf_blight"
    if rice_train.exists() and any(rice_train.iterdir()):
        print("[SKIP] Dataset padi sudah ada, melewati step 1.")
    else:
        ok = prepare_rice_dataset()
        if not ok:
            return

    # Step 2: selalu buat ulang plant_classifier
    prepare_plant_classifier_dataset()

    print("\n✅ Selesai! Langkah selanjutnya:")
    print("   python3 train_plant_classifier.py")
    print("   python3 train_rice_disease.py")


if __name__ == "__main__":
    main()
