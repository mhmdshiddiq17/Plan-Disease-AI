import shutil
import random
from pathlib import Path

# Ubah ini sesuai lokasi dataset PlantVillage kamu
RAW_DATASET_DIR = Path(__file__).resolve().parent.parent.parent / "PlantVillage"

# Folder output final
OUTPUT_DIR = Path("dataset")

# Pakai "Tomato" dulu untuk model awal.
# Kalau mau semua tanaman, ubah menjadi None.
PLANT_FILTER = "Tomato"

# Pembagian dataset
TRAIN_RATIO = 0.7
VALIDATION_RATIO = 0.2
TEST_RATIO = 0.1

# Supaya jumlah healthy dan diseased seimbang
BALANCE_DATASET = True

IMAGE_EXTENSIONS = [".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG"]

random.seed(42)


def is_image(file_path):
    return file_path.suffix in IMAGE_EXTENSIONS


def get_label_from_folder(folder_name):
    if "healthy" in folder_name.lower():
        return "healthy"
    return "diseased"


def prepare_output_dirs():
    for split in ["train", "validation", "test"]:
        for label in ["healthy", "diseased"]:
            path = OUTPUT_DIR / split / label
            path.mkdir(parents=True, exist_ok=True)


def split_data(files):
    random.shuffle(files)

    total = len(files)
    train_end = int(total * TRAIN_RATIO)
    validation_end = train_end + int(total * VALIDATION_RATIO)

    train_files = files[:train_end]
    validation_files = files[train_end:validation_end]
    test_files = files[validation_end:]

    return {
        "train": train_files,
        "validation": validation_files,
        "test": test_files,
    }


def copy_files(files, split, label):
    for file_path in files:
        destination = OUTPUT_DIR / split / label / file_path.name

        # Hindari nama file bentrok
        if destination.exists():
            destination = OUTPUT_DIR / split / label / f"{file_path.stem}_{random.randint(1000, 9999)}{file_path.suffix}"

        shutil.copy2(file_path, destination)


def main():
    prepare_output_dirs()

    healthy_files = []
    diseased_files = []

    class_folders = [folder for folder in RAW_DATASET_DIR.iterdir() if folder.is_dir()]

    print("Folder yang ditemukan:")

    for folder in class_folders:
        folder_name = folder.name

        if PLANT_FILTER is not None:
            if not folder_name.lower().startswith(PLANT_FILTER.lower()):
                continue

        label = get_label_from_folder(folder_name)

        image_files = [
            file for file in folder.rglob("*")
            if file.is_file() and is_image(file)
        ]

        print(f"- {folder_name} -> {label} ({len(image_files)} gambar)")

        if label == "healthy":
            healthy_files.extend(image_files)
        else:
            diseased_files.extend(image_files)

    print("\nTotal sebelum balancing:")
    print("Healthy :", len(healthy_files))
    print("Diseased:", len(diseased_files))

    if BALANCE_DATASET:
        min_count = min(len(healthy_files), len(diseased_files))

        healthy_files = random.sample(healthy_files, min_count)
        diseased_files = random.sample(diseased_files, min_count)

        print("\nTotal setelah balancing:")
        print("Healthy :", len(healthy_files))
        print("Diseased:", len(diseased_files))

    healthy_split = split_data(healthy_files)
    diseased_split = split_data(diseased_files)

    for split in ["train", "validation", "test"]:
        copy_files(healthy_split[split], split, "healthy")
        copy_files(diseased_split[split], split, "diseased")

    print("\nDataset selesai dibuat.")
    print("Cek folder:", OUTPUT_DIR)


if __name__ == "__main__":
    main()