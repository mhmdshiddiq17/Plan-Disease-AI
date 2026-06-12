import io
import os
import uuid
import json
import re
import base64
from pathlib import Path
from typing import Optional

import numpy as np
import tensorflow as tf
from dotenv import load_dotenv
from sqlalchemy import delete, insert, select, update

try:
    from openai import OpenAI
except Exception as err:  # pragma: no cover - optional dependency
    OpenAI = None
    OPENAI_IMPORT_ERROR = err
else:
    OPENAI_IMPORT_ERROR = None

try:
    from ultralytics import YOLO
except Exception as err:  # pragma: no cover - tergantung environment
    YOLO = None
    ULTRALYTICS_IMPORT_ERROR = err
else:
    ULTRALYTICS_IMPORT_ERROR = None

try:
    import cv2
except Exception as err:  # pragma: no cover - optional dependency
    cv2 = None
    CV2_IMPORT_ERROR = err
else:
    CV2_IMPORT_ERROR = None

from PIL import Image, ImageDraw
from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from db import analyses_table, get_engine, to_iso, utc_now
from storage import get_storage, key_from_upload_path, upload_path_for_key

load_dotenv()

# ── Konfigurasi ───────────────────────────────────────────────────────────────

IMG_SIZE = 224

TOMATO_MODEL_PATH = "model/plant_binary_model.keras"
PLANT_CLASSIFIER_PATH = "model/plant_classifier.keras"
PLANT_LABELS_META_PATH = Path("model/plant_classifier_labels.json")
RICE_DISEASE_MODEL_PATH = "model/rice_disease_model.keras"
RICE_LABELS_META_PATH = Path("model/rice_disease_labels.json")
RICEPLANT_MODEL_PATH = "model/riceplantdetectionmodel.h5"
RICEPLANT_LABELS_META_PATH = Path("model/riceplantdetectionmodel_labels.json")
DETECTOR_MODEL_PATH = "model/disease_detector.pt"
DETECTOR_LABELS_META_PATH = Path("model/disease_detector_labels.json")

DEFAULT_PLANT_CLASS_NAMES = ["tomato", "rice"]
DEFAULT_PLANT_CLASS_KEYS = ["tomato", "rice"]
DEFAULT_RICEPLANT_CLASS_KEYS: list[str] = []
DEFAULT_RICE_DISEASE_CLASSES = ["bacterial_leaf_blight", "brown_spot", "leaf_smut"]
DEFAULT_DETECTOR_CLASS_KEYS: list[str] = []
NON_PLANT_CLASS_KEYS = {"non_plant", "nonplant", "background", "other", "unknown"}
PREFERRED_PLANT_CLASS_ORDER = ["tomato", "rice", "non_plant"]

RICE_DISEASE_LABELS = {
    "bacterial_leaf_blight": "Hawar Daun Bakteri",
    "brown_spot": "Bercak Coklat",
    "leaf_smut": "Gosong Daun",
    "leaf_blast": "Leaf Blast",
    "leaf_scald": "Leaf Scald",
    "sheath_blight": "Sheath Blight",
    "healthy_rice_leaf": "Sehat",
    "healthy": "Sehat",
    "tomato_disease": "Penyakit Daun Tomat",
}

PLANT_CLASSIFIER_THRESHOLD = 75.0
RICEPLANT_INPUT_SIZE = 300
RICEPLANT_OVERRIDE_THRESHOLD = 0.75
RICEPLANT_OVERRIDE_MARGIN = 0.18
DETECTOR_CONFIDENCE_THRESHOLD = 0.25
DETECTOR_IOU_THRESHOLD = 0.45
MAX_ANNOTATION_BOXES = 3
MIN_BBOX_AREA_RATIO = 0.02
ANNOTATION_STATUSES = {"pending", "verified", "rejected"}

AI_PLANT_BASE_URL = os.getenv("SUMOPOD_BASE_URL", "https://ai.sumopod.com/v1")
AI_PLANT_MODEL = os.getenv("AI_PLANT_MODEL", "gpt-4o-mini")
AI_PLANT_API_KEY = os.getenv("SUMOPOD_API_KEY") or os.getenv("OPENAI_API_KEY")
AI_PLANT_TIMEOUT_SEC = float(os.getenv("AI_PLANT_TIMEOUT_SEC", "20"))
AI_PLANT_MIN_CONFIDENCE = float(os.getenv("AI_PLANT_MIN_CONFIDENCE", "60"))
AI_PLANT_MAX_IMAGE_SIZE = int(os.getenv("AI_PLANT_MAX_IMAGE_SIZE", "768"))
AI_PLANT_ENABLED = os.getenv("AI_PLANT_ENABLED", "1").strip().lower() not in {"0", "false", "no"}
AI_PLANT_MIN_MARGIN = float(os.getenv("AI_PLANT_MIN_MARGIN", "0.18"))
AI_PLANT_STRICT_CONFIDENCE = float(os.getenv("AI_PLANT_STRICT_CONFIDENCE", "85"))
AI_PLANT_FALLBACK_ON_UNAVAILABLE = os.getenv("AI_PLANT_FALLBACK_ON_UNAVAILABLE", "1").strip().lower() in {"1", "true", "yes"}
MODEL_FALLBACK_MIN_CONFIDENCE = float(os.getenv("MODEL_FALLBACK_MIN_CONFIDENCE", "85"))

VISUAL_MIN_GREEN_RATIO = float(os.getenv("VISUAL_MIN_GREEN_RATIO", "0.012"))
VISUAL_MIN_LEAF_RATIO = float(os.getenv("VISUAL_MIN_LEAF_RATIO", "0.04"))
VISUAL_MIN_COMPONENT_RATIO = float(os.getenv("VISUAL_MIN_COMPONENT_RATIO", "0.025"))
VISUAL_MAX_SIZE = int(os.getenv("VISUAL_MAX_SIZE", "384"))
LOGO_MIN_DARK_RATIO = float(os.getenv("LOGO_MIN_DARK_RATIO", "0.16"))
LOGO_MAX_EDGE_RATIO = float(os.getenv("LOGO_MAX_EDGE_RATIO", "0.04"))
LOGO_MAX_COLOR_BUCKETS = int(os.getenv("LOGO_MAX_COLOR_BUCKETS", "320"))
SCENE_GUARD_MODEL_PATH = os.getenv("SCENE_GUARD_MODEL_PATH", "yolov8n.pt")
SCENE_GUARD_ENABLED = os.getenv("SCENE_GUARD_ENABLED", "1").strip().lower() not in {"0", "false", "no"}
SCENE_GUARD_PERSON_CONF = float(os.getenv("SCENE_GUARD_PERSON_CONF", "0.35"))
SCENE_GUARD_PERSON_MAX_AREA = float(os.getenv("SCENE_GUARD_PERSON_MAX_AREA", "0.20"))
SCENE_GUARD_PERSON_TOTAL_AREA = float(os.getenv("SCENE_GUARD_PERSON_TOTAL_AREA", "0.25"))
SCENE_GUARD_COMPONENT_MAX = float(os.getenv("SCENE_GUARD_COMPONENT_MAX", "0.22"))
SCENE_GUARD_GREEN_MAX = float(os.getenv("SCENE_GUARD_GREEN_MAX", "0.25"))

AI_PLANT_NON_KEYS = {
    "non_plant",
    "nonplant",
    "non plant",
    "bukan_tanaman",
    "bukan tanaman",
    "unknown",
    "other",
    "background",
}

# Storage/database runtime clients. Keduanya lazy terhadap koneksi eksternal.
storage = get_storage()
db_engine = get_engine()

app = FastAPI(title="Plant Disease AI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:4000",
        "http://127.0.0.1:4000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Database helpers ──────────────────────────────────────────────────────────

def normalize_json_value(value, fallback):
    if value is None:
        return fallback
    if isinstance(value, str):
        try:
            return json.loads(value)
        except Exception:
            return fallback
    return value


def serialize_analysis_row(row) -> dict:
    item = dict(row)
    item["created_at"] = to_iso(item.get("created_at"))
    item["reviewed_at"] = to_iso(item.get("reviewed_at"))
    item["result_json"] = normalize_json_value(item.get("result_json"), {})
    item["is_valid_input"] = bool(item.get("is_valid_input"))

    boxes = normalize_json_value(item.get("bbox_json"), [])
    if not isinstance(boxes, list):
        boxes = []

    # Keep the legacy response shape while using JSONB internally.
    item["bbox_json"] = json.dumps(boxes)
    item["annotated_boxes"] = boxes

    status = item.get("annotation_status") or "pending"
    status = str(status).strip().lower()
    if status not in ANNOTATION_STATUSES:
        status = "pending"
    item["annotation_status"] = status

    item["latitude"] = normalize_coordinate_output(
        item.get("latitude"),
        min_value=-90.0,
        max_value=90.0,
    )
    item["longitude"] = normalize_coordinate_output(
        item.get("longitude"),
        min_value=-180.0,
        max_value=180.0,
    )

    item["annotated_image_url"] = item.get("annotated_image_path")
    item["allowed_final_labels"] = get_allowed_final_labels(
        item.get("plant_type"),
        item["is_valid_input"],
    )
    item["final_label_display"] = get_final_label_display(
        item.get("plant_type"),
        item.get("final_label"),
    )

    if isinstance(item["result_json"], dict):
        item["result_json"].setdefault("annotated_boxes", boxes)
        item["result_json"].setdefault("annotated_image_url", item.get("annotated_image_path"))
        item["result_json"].setdefault("latitude", item.get("latitude"))
        item["result_json"].setdefault("longitude", item.get("longitude"))

    return item


def parse_coordinate_input(
    value: Optional[float],
    *,
    field_name: str,
    min_value: float,
    max_value: float,
) -> Optional[float]:
    if value is None:
        return None

    numeric = float(value)
    if not np.isfinite(numeric) or numeric < min_value or numeric > max_value:
        raise HTTPException(
            status_code=400,
            detail=f"{field_name} tidak valid. Rentang yang diperbolehkan: {min_value} sampai {max_value}.",
        )
    return round(numeric, 7)


def normalize_coordinate_output(value, *, min_value: float, max_value: float) -> Optional[float]:
    if value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None

    if not np.isfinite(numeric) or numeric < min_value or numeric > max_value:
        return None
    return round(numeric, 7)


# ── Load model ────────────────────────────────────────────────────────────────

def to_class_key(class_name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", class_name.strip().lower()).strip("_")


def to_human_label(label_key: str) -> str:
    if not label_key:
        return "-"
    mapped = RICE_DISEASE_LABELS.get(label_key)
    if mapped:
        return mapped
    return label_key.replace("_", " ").strip().title()


def get_model_output_dim(model: Optional[tf.keras.Model]) -> Optional[int]:
    if model is None:
        return None
    output_shape = model.output_shape
    if isinstance(output_shape, list):
        output_shape = output_shape[0]
    if not output_shape or output_shape[-1] is None:
        return None
    try:
        return int(output_shape[-1])
    except Exception:
        return None


def load_plant_class_config() -> tuple[list[str], list[str]]:
    if not PLANT_LABELS_META_PATH.exists():
        return DEFAULT_PLANT_CLASS_NAMES, DEFAULT_PLANT_CLASS_KEYS

    try:
        meta = json.loads(PLANT_LABELS_META_PATH.read_text(encoding="utf-8"))
        class_names = meta.get("class_names")
        class_keys = meta.get("class_keys")

        if isinstance(class_names, list) and class_names and all(isinstance(x, str) for x in class_names):
            if isinstance(class_keys, list) and len(class_keys) == len(class_names) and all(isinstance(x, str) for x in class_keys):
                return class_names, class_keys
            return class_names, [to_class_key(name) for name in class_names]
    except Exception as err:
        print(f"[WARN] Gagal membaca metadata label plant classifier: {err}")

    return DEFAULT_PLANT_CLASS_NAMES, DEFAULT_PLANT_CLASS_KEYS


def load_detector_class_config() -> list[str]:
    if not DETECTOR_LABELS_META_PATH.exists():
        return DEFAULT_DETECTOR_CLASS_KEYS.copy()

    try:
        meta = json.loads(DETECTOR_LABELS_META_PATH.read_text(encoding="utf-8"))
        class_keys = meta.get("class_keys")
        if isinstance(class_keys, list) and all(isinstance(x, str) for x in class_keys):
            return class_keys
    except Exception as err:
        print(f"[WARN] Gagal membaca metadata label detector: {err}")

    return DEFAULT_DETECTOR_CLASS_KEYS.copy()


def load_riceplant_class_config() -> list[str]:
    if not RICEPLANT_LABELS_META_PATH.exists():
        return DEFAULT_RICEPLANT_CLASS_KEYS.copy()

    try:
        meta = json.loads(RICEPLANT_LABELS_META_PATH.read_text(encoding="utf-8"))
        class_keys = meta.get("class_keys")
        if isinstance(class_keys, list) and all(isinstance(x, str) for x in class_keys):
            return class_keys
    except Exception as err:
        print(f"[WARN] Gagal membaca metadata label riceplant model: {err}")

    return DEFAULT_RICEPLANT_CLASS_KEYS.copy()


def infer_detector_keys_from_model(model_obj) -> list[str]:
    names = getattr(model_obj, "names", None)
    if isinstance(names, dict):
        keys = []
        for idx in sorted(names.keys()):
            keys.append(to_class_key(str(names[idx])))
        return keys
    if isinstance(names, list):
        return [to_class_key(str(name)) for name in names]
    return []


def _sample_images_for_calibration(directory: Path, limit: int = 48) -> list[Path]:
    if not directory.exists():
        return []

    paths = [p for p in directory.iterdir() if p.is_file()]
    if not paths:
        return []

    paths = sorted(paths)
    if len(paths) <= limit:
        return paths

    # Sampling deterministik agar mapping stabil antar startup.
    stride = max(1, len(paths) // limit)
    sampled = paths[::stride][:limit]
    return sampled


def _predict_batch(model_obj: tf.keras.Model, paths: list[Path], image_size: int) -> Optional[np.ndarray]:
    if not paths:
        return None

    images = []
    for p in paths:
        try:
            img = Image.open(p).convert("RGB").resize((image_size, image_size))
            images.append(np.array(img, dtype=np.float32))
        except Exception:
            continue

    if not images:
        return None

    batch = np.stack(images, axis=0)
    try:
        probs = model_obj.predict(batch, verbose=0)
    except Exception as err:
        print(f"[WARN] Gagal prediksi batch riceplant calibration: {err}")
        return None

    arr = np.array(probs, dtype=np.float32)
    if arr.ndim != 2:
        return None
    return arr


def infer_riceplant_keys_from_dataset(model_obj: tf.keras.Model, output_dim: int) -> list[str]:
    if output_dim < 2:
        return [f"class_{i}" for i in range(output_dim)]

    train_dir = Path("dataset/plant_classifier/train")
    rice_paths = _sample_images_for_calibration(train_dir / "rice")
    tomato_paths = _sample_images_for_calibration(train_dir / "tomato")

    rice_probs = _predict_batch(model_obj, rice_paths, RICEPLANT_INPUT_SIZE)
    tomato_probs = _predict_batch(model_obj, tomato_paths, RICEPLANT_INPUT_SIZE)

    keys = [f"class_{i}" for i in range(output_dim)]
    if rice_probs is None or tomato_probs is None:
        return keys

    rice_mean = rice_probs.mean(axis=0)
    tomato_mean = tomato_probs.mean(axis=0)

    if rice_mean.shape[0] != output_dim or tomato_mean.shape[0] != output_dim:
        return keys

    rice_idx = int(np.argmax(rice_mean))
    tomato_order = np.argsort(tomato_mean)[::-1]
    tomato_idx = int(tomato_order[0])
    if tomato_idx == rice_idx:
        for idx in tomato_order:
            candidate = int(idx)
            if candidate != rice_idx:
                tomato_idx = candidate
                break

    keys[rice_idx] = "rice"
    if tomato_idx != rice_idx:
        keys[tomato_idx] = "tomato"

    return keys


def load_rice_class_config() -> tuple[list[str], list[str]]:
    if not RICE_LABELS_META_PATH.exists():
        return DEFAULT_RICE_DISEASE_CLASSES, DEFAULT_RICE_DISEASE_CLASSES

    try:
        meta = json.loads(RICE_LABELS_META_PATH.read_text(encoding="utf-8"))
        class_names = meta.get("class_names")
        class_keys = meta.get("class_keys")

        if isinstance(class_names, list) and class_names and all(isinstance(x, str) for x in class_names):
            if isinstance(class_keys, list) and len(class_keys) == len(class_names) and all(isinstance(x, str) for x in class_keys):
                return class_names, class_keys
            return class_names, [to_class_key(name) for name in class_names]
    except Exception as err:
        print(f"[WARN] Gagal membaca metadata label padi: {err}")

    return DEFAULT_RICE_DISEASE_CLASSES, DEFAULT_RICE_DISEASE_CLASSES


def try_discover_rice_classes_from_dataset(expected_len: int):
    train_dir = Path("dataset/rice/train")
    if not train_dir.exists():
        return None, None
    class_names = sorted([p.name for p in train_dir.iterdir() if p.is_dir()])
    if len(class_names) != expected_len:
        return None, None
    return class_names, [to_class_key(name) for name in class_names]


def try_discover_plant_classes_from_dataset(expected_len: int):
    train_dir = Path("dataset/plant_classifier/train")
    if not train_dir.exists():
        return None, None
    available = sorted([p.name for p in train_dir.iterdir() if p.is_dir()])
    class_names = [name for name in PREFERRED_PLANT_CLASS_ORDER if name in available]
    class_names.extend([name for name in available if name not in class_names])
    if len(class_names) != expected_len:
        return None, None
    return class_names, [to_class_key(name) for name in class_names]


def get_allowed_final_labels(plant_type: Optional[str], is_valid_input: bool) -> list[dict]:
    if not is_valid_input:
        return []

    if plant_type == "tomato":
        return [
            {"value": "healthy", "label": "Sehat"},
            {"value": "diseased", "label": "Sakit"},
        ]

    if plant_type == "rice":
        keys = list(dict.fromkeys(RICE_DISEASE_CLASS_KEYS))
        return [{"value": key, "label": to_human_label(key)} for key in keys]

    return []


def get_final_label_display(plant_type: Optional[str], final_label: Optional[str]) -> Optional[str]:
    if not final_label:
        return None
    if plant_type == "tomato":
        if final_label == "healthy":
            return "Sehat"
        if final_label == "diseased":
            return "Sakit"
    return to_human_label(final_label)


def infer_initial_final_label(result: dict) -> Optional[str]:
    if not result.get("is_valid_input"):
        return None

    plant_type = result.get("plant_type")
    label = result.get("label")

    if plant_type == "tomato":
        return label if label in {"healthy", "diseased"} else None

    if plant_type == "rice":
        raw = result.get("raw_score")
        if isinstance(raw, dict) and raw:
            sorted_items = sorted(
                ((str(k), float(v)) for k, v in raw.items()),
                key=lambda item: item[1],
                reverse=True,
            )
            top_key = sorted_items[0][0]
            if label == "healthy":
                for key, _score in sorted_items:
                    if "healthy" in key:
                        return key
            return top_key
        if isinstance(label, str) and label and label != "unknown":
            return label
    return None

ai_plant_client = None
AI_PLANT_CLIENT_READY = False
if not AI_PLANT_ENABLED:
    print("[INFO] AI plant classifier dinonaktifkan via AI_PLANT_ENABLED.")
elif OpenAI is None:
    print(
        "[WARN] Paket openai belum tersedia. "
        f"AI classifier tidak aktif. Detail: {OPENAI_IMPORT_ERROR}"
    )
elif not AI_PLANT_API_KEY:
    print("[WARN] SUMOPOD_API_KEY/OPENAI_API_KEY belum di-set. AI classifier tidak aktif.")
else:
    try:
        ai_plant_client = OpenAI(
            api_key=AI_PLANT_API_KEY,
            base_url=AI_PLANT_BASE_URL,
            timeout=AI_PLANT_TIMEOUT_SEC,
        )
        AI_PLANT_CLIENT_READY = True
        print("[OK] AI plant classifier aktif.")
        print("[INFO] AI plant model:", AI_PLANT_MODEL)
        print("[INFO] AI base URL   :", AI_PLANT_BASE_URL)
    except Exception as err:
        ai_plant_client = None
        print(f"[WARN] Gagal inisialisasi AI plant classifier: {err}")

tomato_model = tf.keras.models.load_model(TOMATO_MODEL_PATH)

plant_classifier = None
PLANT_CLASS_NAMES = DEFAULT_PLANT_CLASS_NAMES.copy()
PLANT_CLASS_KEYS = DEFAULT_PLANT_CLASS_KEYS.copy()
PLANT_CLASSIFIER_OUTPUT_DIM: Optional[int] = None
if os.path.exists(PLANT_CLASSIFIER_PATH):
    plant_classifier = tf.keras.models.load_model(PLANT_CLASSIFIER_PATH)
    PLANT_CLASS_NAMES, PLANT_CLASS_KEYS = load_plant_class_config()
    PLANT_CLASSIFIER_OUTPUT_DIM = get_model_output_dim(plant_classifier)

    if PLANT_CLASSIFIER_OUTPUT_DIM == 1:
        # Model legacy sigmoid (2 kelas): tomato vs rice.
        if len(PLANT_CLASS_KEYS) != 2:
            PLANT_CLASS_NAMES = DEFAULT_PLANT_CLASS_NAMES.copy()
            PLANT_CLASS_KEYS = DEFAULT_PLANT_CLASS_KEYS.copy()
    elif (
        PLANT_CLASSIFIER_OUTPUT_DIM
        and PLANT_CLASSIFIER_OUTPUT_DIM > 1
        and PLANT_CLASSIFIER_OUTPUT_DIM != len(PLANT_CLASS_KEYS)
    ):
        print(
            f"[WARN] Jumlah kelas metadata plant ({len(PLANT_CLASS_KEYS)}) "
            f"tidak cocok dengan output model ({PLANT_CLASSIFIER_OUTPUT_DIM})."
        )
        discovered_names, discovered_keys = try_discover_plant_classes_from_dataset(PLANT_CLASSIFIER_OUTPUT_DIM)
        if discovered_names and discovered_keys:
            PLANT_CLASS_NAMES = discovered_names
            PLANT_CLASS_KEYS = discovered_keys
            print("[INFO] Class names plant diambil dari dataset/plant_classifier/train.")
        elif PLANT_CLASSIFIER_OUTPUT_DIM == len(DEFAULT_PLANT_CLASS_KEYS):
            PLANT_CLASS_NAMES = DEFAULT_PLANT_CLASS_NAMES.copy()
            PLANT_CLASS_KEYS = DEFAULT_PLANT_CLASS_KEYS.copy()
        else:
            PLANT_CLASS_NAMES = [f"class_{i}" for i in range(PLANT_CLASSIFIER_OUTPUT_DIM)]
            PLANT_CLASS_KEYS = PLANT_CLASS_NAMES.copy()
            print("[WARN] Menggunakan class key plant generik karena metadata tidak cocok.")

    print("[OK] Plant classifier dimuat.")
    print("[INFO] Plant output dim :", PLANT_CLASSIFIER_OUTPUT_DIM)
    print("[INFO] Plant class names:", PLANT_CLASS_NAMES)
    print("[INFO] Plant class keys :", PLANT_CLASS_KEYS)
else:
    print("[INFO] Plant classifier belum ada.")

riceplant_model = None
RICEPLANT_CLASS_KEYS = DEFAULT_RICEPLANT_CLASS_KEYS.copy()
RICEPLANT_OUTPUT_DIM: Optional[int] = None
if os.path.exists(RICEPLANT_MODEL_PATH):
    try:
        riceplant_model = tf.keras.models.load_model(RICEPLANT_MODEL_PATH, compile=False)
        RICEPLANT_OUTPUT_DIM = get_model_output_dim(riceplant_model)
        RICEPLANT_CLASS_KEYS = load_riceplant_class_config()

        if RICEPLANT_OUTPUT_DIM is not None:
            if len(RICEPLANT_CLASS_KEYS) != RICEPLANT_OUTPUT_DIM:
                inferred_keys = infer_riceplant_keys_from_dataset(riceplant_model, RICEPLANT_OUTPUT_DIM)
                if inferred_keys and len(inferred_keys) == RICEPLANT_OUTPUT_DIM:
                    RICEPLANT_CLASS_KEYS = inferred_keys
                else:
                    RICEPLANT_CLASS_KEYS = [f"class_{i}" for i in range(RICEPLANT_OUTPUT_DIM)]

        print("[OK] Rice plant detection model dimuat.")
        print("[INFO] Rice plant output dim :", RICEPLANT_OUTPUT_DIM)
        print("[INFO] Rice plant class keys :", RICEPLANT_CLASS_KEYS)
    except Exception as err:
        riceplant_model = None
        print(f"[WARN] Gagal memuat riceplant model: {err}")
else:
    print("[INFO] Rice plant detection model belum ada.")

rice_model = None
RICE_DISEASE_CLASS_NAMES = DEFAULT_RICE_DISEASE_CLASSES.copy()
RICE_DISEASE_CLASS_KEYS = DEFAULT_RICE_DISEASE_CLASSES.copy()
if os.path.exists(RICE_DISEASE_MODEL_PATH):
    rice_model = tf.keras.models.load_model(RICE_DISEASE_MODEL_PATH)
    RICE_DISEASE_CLASS_NAMES, RICE_DISEASE_CLASS_KEYS = load_rice_class_config()

    output_shape = rice_model.output_shape
    if isinstance(output_shape, list):
        output_shape = output_shape[0]
    output_dim = int(output_shape[-1]) if output_shape and output_shape[-1] is not None else None

    if output_dim and output_dim != len(RICE_DISEASE_CLASS_KEYS):
        print(
            f"[WARN] Jumlah kelas metadata ({len(RICE_DISEASE_CLASS_KEYS)}) "
            f"tidak cocok dengan output model ({output_dim})."
        )
        discovered_names, discovered_keys = try_discover_rice_classes_from_dataset(output_dim)
        if discovered_names and discovered_keys:
            RICE_DISEASE_CLASS_NAMES = discovered_names
            RICE_DISEASE_CLASS_KEYS = discovered_keys
            print("[INFO] Class names diambil dari dataset/rice/train.")
        elif output_dim == len(DEFAULT_RICE_DISEASE_CLASSES):
            RICE_DISEASE_CLASS_NAMES = DEFAULT_RICE_DISEASE_CLASSES.copy()
            RICE_DISEASE_CLASS_KEYS = DEFAULT_RICE_DISEASE_CLASSES.copy()
        else:
            RICE_DISEASE_CLASS_NAMES = [f"class_{i}" for i in range(output_dim)]
            RICE_DISEASE_CLASS_KEYS = RICE_DISEASE_CLASS_NAMES.copy()
            print("[WARN] Menggunakan class key generik karena metadata tidak cocok.")

    print("[OK] Rice disease model dimuat.")
    print("[INFO] Rice class names:", RICE_DISEASE_CLASS_NAMES)
    print("[INFO] Rice class keys :", RICE_DISEASE_CLASS_KEYS)
else:
    print("[INFO] Rice disease model belum ada.")

disease_detector = None
DETECTOR_CLASS_KEYS = load_detector_class_config()
if os.path.exists(DETECTOR_MODEL_PATH):
    if YOLO is None:
        print(
            "[WARN] Model detector ditemukan tetapi ultralytics belum tersedia. "
            f"Detail: {ULTRALYTICS_IMPORT_ERROR}"
        )
    else:
        try:
            disease_detector = YOLO(DETECTOR_MODEL_PATH)
            if not DETECTOR_CLASS_KEYS:
                DETECTOR_CLASS_KEYS = infer_detector_keys_from_model(disease_detector)
            print("[OK] Disease object detector dimuat.")
            print("[INFO] Detector class keys:", DETECTOR_CLASS_KEYS)
        except Exception as err:
            print(f"[WARN] Gagal memuat disease detector: {err}")
else:
    print("[INFO] Disease object detector belum ada.")

scene_guard_model = None
if SCENE_GUARD_ENABLED:
    if YOLO is None:
        print(
            "[WARN] Scene guard aktif tetapi ultralytics belum tersedia. "
            f"Detail: {ULTRALYTICS_IMPORT_ERROR}"
        )
    elif os.path.exists(SCENE_GUARD_MODEL_PATH):
        try:
            scene_guard_model = YOLO(SCENE_GUARD_MODEL_PATH)
            print("[OK] Scene guard model dimuat.")
            print("[INFO] Scene guard path :", SCENE_GUARD_MODEL_PATH)
        except Exception as err:
            print(f"[WARN] Gagal memuat scene guard model: {err}")
    else:
        print("[WARN] Scene guard model tidak ditemukan:", SCENE_GUARD_MODEL_PATH)
else:
    print("[INFO] Scene guard dinonaktifkan via SCENE_GUARD_ENABLED.")


# ── Fungsi bantu ──────────────────────────────────────────────────────────────

def build_cam_model(model: Optional[tf.keras.Model]):
    if model is None:
        return None

    candidates = []
    for layer in reversed(model.layers):
        output_shape = getattr(layer, "output_shape", None)
        if output_shape is None:
            continue
        if isinstance(output_shape, list):
            output_shape = output_shape[0]
        if isinstance(output_shape, tuple) and len(output_shape) == 4:
            candidates.append(layer)

    for feature_layer in candidates:
        try:
            cam_model = tf.keras.Model(
                inputs=model.inputs,
                outputs=[feature_layer.output, model.output],
            )
            # Validasi sekali agar tidak gagal saat runtime.
            sample = np.zeros((1, IMG_SIZE, IMG_SIZE, 3), dtype=np.float32)
            _ = cam_model(sample, training=False)
            return cam_model
        except Exception:
            continue

    print("[WARN] Tidak menemukan layer CAM yang valid.")
    return None


TOMATO_CAM_MODEL = build_cam_model(tomato_model)
RICE_CAM_MODEL = build_cam_model(rice_model) if rice_model is not None else None


def generate_cam_heatmap(
    cam_model: Optional[tf.keras.Model],
    image_array: np.ndarray,
    *,
    binary_target: Optional[str] = None,
    class_index: Optional[int] = None,
):
    if cam_model is None:
        return None

    with tf.GradientTape() as tape:
        conv_out, predictions = cam_model(image_array, training=False)

        # Model sigmoid (binary)
        if predictions.shape[-1] == 1:
            score = predictions[:, 0]
            if binary_target == "diseased":
                score = 1.0 - score
        # Model softmax (multi-class)
        else:
            target_idx = class_index
            if target_idx is None:
                target_idx = int(tf.argmax(predictions[0]))
            score = predictions[:, target_idx]

    gradients = tape.gradient(score, conv_out)
    if gradients is None:
        return None

    pooled_grads = tf.reduce_mean(gradients, axis=(1, 2))
    conv_map = conv_out[0]
    weights = pooled_grads[0]
    heatmap = tf.reduce_sum(conv_map * weights[tf.newaxis, tf.newaxis, :], axis=-1)

    # Untuk target "diseased" pada model sigmoid, abs lebih stabil.
    if binary_target == "diseased":
        heatmap = tf.math.abs(heatmap)
    else:
        heatmap = tf.nn.relu(heatmap)

    max_val = tf.reduce_max(heatmap)
    if float(max_val) <= 0:
        return None

    heatmap = heatmap / (max_val + 1e-8)
    return heatmap.numpy().astype(np.float32)


def _collect_component(mask: np.ndarray, visited: np.ndarray, start_x: int, start_y: int):
    h, w = mask.shape
    stack = [(start_x, start_y)]
    visited[start_y, start_x] = True

    pixels = []
    min_x = max_x = start_x
    min_y = max_y = start_y

    while stack:
        x, y = stack.pop()
        pixels.append((x, y))
        min_x = min(min_x, x)
        max_x = max(max_x, x)
        min_y = min(min_y, y)
        max_y = max(max_y, y)

        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if nx < 0 or ny < 0 or nx >= w or ny >= h:
                continue
            if visited[ny, nx] or not mask[ny, nx]:
                continue
            visited[ny, nx] = True
            stack.append((nx, ny))

    return min_x, min_y, max_x, max_y, pixels


def _resize_heatmap_to_image(heatmap: Optional[np.ndarray], image_size: tuple[int, int]):
    if heatmap is None:
        return None
    width, height = image_size
    if width <= 0 or height <= 0:
        return None

    heat_img = Image.fromarray((np.clip(heatmap, 0.0, 1.0) * 255).astype(np.uint8))
    resize_filter = Image.Resampling.BILINEAR if hasattr(Image, "Resampling") else Image.BILINEAR
    heat_resized = heat_img.resize((width, height), resize_filter)
    return np.array(heat_resized, dtype=np.float32) / 255.0


def mask_to_boxes(
    mask: np.ndarray,
    *,
    max_boxes: int = MAX_ANNOTATION_BOXES,
    min_area: int = 25,
    max_area_ratio: float = 1.0,
    score_map: Optional[np.ndarray] = None,
):
    height, width = mask.shape
    if height == 0 or width == 0 or not mask.any():
        return []

    visited = np.zeros_like(mask, dtype=bool)
    boxes = []
    max_area = int(width * height * max_area_ratio)

    for y in range(height):
        for x in range(width):
            if visited[y, x] or not mask[y, x]:
                continue
            min_x, min_y, max_x, max_y, pixels = _collect_component(mask, visited, x, y)
            area = len(pixels)
            if area < min_area or area > max_area:
                continue

            if score_map is not None:
                score = float(np.mean([score_map[py, px] for px, py in pixels]))
            else:
                score = 0.5

            w = int(max_x - min_x + 1)
            h = int(max_y - min_y + 1)
            boxes.append({
                "x": int(min_x),
                "y": int(min_y),
                "w": w,
                "h": h,
                "score": round(score, 3),
                "area": area,
            })

    if not boxes:
        return []

    boxes.sort(key=lambda b: (b["area"] * b["score"]), reverse=True)
    trimmed = boxes[:max_boxes]
    for b in trimmed:
        b.pop("area", None)
    return trimmed


def build_leaf_mask(image_rgb: np.ndarray):
    arr = image_rgb.astype(np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    max_rgb = np.maximum(np.maximum(r, g), b)
    min_rgb = np.minimum(np.minimum(r, g), b)
    saturation = np.where(max_rgb > 0, (max_rgb - min_rgb) / np.maximum(max_rgb, 1.0), 0)

    green_mask = (g > r * 1.02) & (g > b * 1.02) & (g > 35)
    organic_mask = (
        (r > 45) & (g > 35) &
        (r < 225) & (g < 225) &
        (saturation > 0.10)
    )
    return green_mask | organic_mask


def _prepare_visual_image_array(image_bytes: bytes) -> np.ndarray:
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    image.thumbnail((VISUAL_MAX_SIZE, VISUAL_MAX_SIZE))
    return np.array(image, dtype=np.uint8)


def _largest_connected_component_ratio(mask: np.ndarray) -> float:
    if mask.size == 0 or not mask.any():
        return 0.0

    visited = np.zeros_like(mask, dtype=bool)
    height, width = mask.shape
    largest = 0

    for y in range(height):
        for x in range(width):
            if visited[y, x] or not mask[y, x]:
                continue
            _min_x, _min_y, _max_x, _max_y, pixels = _collect_component(mask, visited, x, y)
            largest = max(largest, len(pixels))

    return float(largest) / float(height * width)


def evaluate_visual_leaf_signals(image_bytes: bytes) -> dict:
    try:
        image_rgb = _prepare_visual_image_array(image_bytes)
    except Exception:
        return {
            "green_ratio": 0.0,
            "blue_ratio": 0.0,
            "exg_ratio": 0.0,
            "leaf_ratio": 0.0,
            "leaf_component_ratio": 0.0,
            "likely_non_plant": True,
            "reason": "Gagal membaca gambar untuk visual gate.",
        }

    arr = image_rgb.astype(np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    green_mask = (g > r * 1.05) & (g > b * 1.05) & (g > 40)
    blue_mask = (b > g * 1.12) & (b > r * 1.08) & (b > 45)
    exg = (2.0 * g) - r - b
    exg_mask = exg > 24.0
    green_ratio = float(np.mean(green_mask))
    blue_ratio = float(np.mean(blue_mask))
    exg_ratio = float(np.mean(exg_mask))

    leaf_mask = build_leaf_mask(image_rgb)
    leaf_ratio = float(np.mean(leaf_mask)) if leaf_mask.size > 0 else 0.0
    leaf_component_ratio = _largest_connected_component_ratio(leaf_mask)

    likely_non_plant = (
        (green_ratio < VISUAL_MIN_GREEN_RATIO and leaf_ratio < VISUAL_MIN_LEAF_RATIO)
        or (leaf_component_ratio < VISUAL_MIN_COMPONENT_RATIO and green_ratio < VISUAL_MIN_GREEN_RATIO * 2.0)
        or (
            blue_ratio > 0.45
            and green_ratio < VISUAL_MIN_GREEN_RATIO * 2.5
            and exg_ratio < VISUAL_MIN_GREEN_RATIO * 2.0
        )
    )

    return {
        "green_ratio": round(green_ratio, 4),
        "blue_ratio": round(blue_ratio, 4),
        "exg_ratio": round(exg_ratio, 4),
        "leaf_ratio": round(leaf_ratio, 4),
        "leaf_component_ratio": round(leaf_component_ratio, 4),
        "likely_non_plant": bool(likely_non_plant),
        "reason": (
            "Visual gate: ciri daun tidak cukup kuat."
            if likely_non_plant
            else "Visual gate: ciri daun terdeteksi."
        ),
    }


def detect_qr_code(image_bytes: bytes) -> bool:
    if cv2 is None:
        return False

    try:
        rgb = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    except Exception:
        return False

    try:
        detector = cv2.QRCodeDetector()
        detected, _decoded_info, points, _ = detector.detectAndDecodeMulti(bgr)
        if bool(detected):
            return True
        if points is not None and len(points) > 0:
            return True

        single_data, single_points, _ = detector.detectAndDecode(bgr)
        if isinstance(single_data, str) and single_data.strip():
            return True
        if single_points is not None and len(single_points) > 0:
            return True
    except Exception:
        return False

    return False


def detect_graphic_logo(image_bytes: bytes) -> bool:
    if cv2 is None:
        return False

    try:
        rgb = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB").resize((320, 320)))
    except Exception:
        return False

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    dark_ratio = float(np.mean(gray < 35))
    edges = cv2.Canny(gray, 80, 160)
    edge_ratio = float(np.mean(edges > 0))

    q = (rgb // 16).reshape(-1, 3)
    color_buckets = int(len(np.unique(q, axis=0)))

    circles = cv2.HoughCircles(
        gray,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=90,
        param1=120,
        param2=35,
        minRadius=70,
        maxRadius=180,
    )
    circle_count = 0 if circles is None else int(circles.shape[1])

    return (
        circle_count == 1
        and dark_ratio >= LOGO_MIN_DARK_RATIO
        and edge_ratio <= LOGO_MAX_EDGE_RATIO
        and color_buckets <= LOGO_MAX_COLOR_BUCKETS
    )


def should_run_person_scene_guard(visual_signals: Optional[dict]) -> bool:
    if not isinstance(visual_signals, dict):
        return True

    try:
        leaf_component_ratio = float(visual_signals.get("leaf_component_ratio") or 0.0)
        green_ratio = float(visual_signals.get("green_ratio") or 0.0)
    except (TypeError, ValueError):
        return True

    return (
        leaf_component_ratio <= SCENE_GUARD_COMPONENT_MAX
        or green_ratio <= SCENE_GUARD_GREEN_MAX
    )


def detect_person_scene(image_bytes: bytes) -> bool:
    if scene_guard_model is None:
        return False

    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        width, height = image.size
    except Exception:
        return False

    if width <= 0 or height <= 0:
        return False

    try:
        results = scene_guard_model.predict(
            source=image,
            conf=SCENE_GUARD_PERSON_CONF,
            iou=0.45,
            verbose=False,
        )
    except Exception as err:
        print(f"[WARN] Inference scene guard gagal: {err}")
        return False

    if not results:
        return False

    boxes_obj = getattr(results[0], "boxes", None)
    if boxes_obj is None:
        return False

    image_area = float(width * height)
    if image_area <= 0:
        return False

    max_person_area = 0.0
    total_person_area = 0.0
    person_count = 0

    for det in boxes_obj:
        try:
            cls_idx = int(float(det.cls[0]))
            conf = float(det.conf[0])
            if conf < SCENE_GUARD_PERSON_CONF:
                continue
            class_name = str(scene_guard_model.names.get(cls_idx, "")).strip().lower()
            if class_name != "person":
                continue

            x1, y1, x2, y2 = [float(v) for v in det.xyxy[0].cpu().numpy().tolist()]
            box_area = max(0.0, x2 - x1) * max(0.0, y2 - y1)
            area_ratio = box_area / image_area
        except Exception:
            continue

        person_count += 1
        total_person_area += area_ratio
        max_person_area = max(max_person_area, area_ratio)

    if person_count == 0:
        return False

    if max_person_area >= SCENE_GUARD_PERSON_MAX_AREA:
        return True
    if total_person_area >= SCENE_GUARD_PERSON_TOTAL_AREA:
        return True
    return False


def detect_non_plant_patterns(image_bytes: bytes, visual_signals: Optional[dict] = None) -> dict:
    if should_run_person_scene_guard(visual_signals) and detect_person_scene(image_bytes):
        return {
            "is_non_plant": True,
            "reason": "Input terdeteksi berisi manusia/scene non-daun.",
        }

    if detect_qr_code(image_bytes):
        return {
            "is_non_plant": True,
            "reason": "Input terdeteksi sebagai QR code.",
        }

    if detect_graphic_logo(image_bytes):
        return {
            "is_non_plant": True,
            "reason": "Input terdeteksi sebagai logo/graphic non-foto.",
        }

    if visual_signals and visual_signals.get("likely_non_plant"):
        return {
            "is_non_plant": True,
            "reason": "Visual gate: ciri daun tidak cukup kuat.",
        }

    return {
        "is_non_plant": False,
        "reason": "Visual guard lolos.",
    }


def build_lesion_mask(image_rgb: np.ndarray, leaf_mask: np.ndarray):
    arr = image_rgb.astype(np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    max_rgb = np.maximum(np.maximum(r, g), b)
    min_rgb = np.minimum(np.minimum(r, g), b)
    saturation = np.where(max_rgb > 0, (max_rgb - min_rgb) / np.maximum(max_rgb, 1.0), 0)

    # Coklat/nekrotik
    brown_mask = (
        (r > 70) & (g > 45) & (r > g * 1.05) &
        (g > b * 1.02) & (saturation > 0.12)
    )

    # Kuning/klorosis
    yellow_mask = (
        (r > 130) & (g > 110) & (b < 130) &
        (np.abs(r - g) < 75) & (saturation > 0.08)
    )

    # Area gelap yang sering muncul pada bercak
    dark_mask = (
        (r < 120) & (g < 130) & (b < 120) &
        (saturation > 0.15)
    )

    # Area pucat (lesi blast/scald) namun masih di daun
    pale_mask = (
        (r > 145) & (g > 145) & (b > 115) &
        (saturation < 0.22)
    )

    lesion = (brown_mask | yellow_mask | dark_mask | pale_mask) & leaf_mask
    return lesion


def build_anomaly_mask(image_rgb: np.ndarray, leaf_mask: np.ndarray):
    arr = image_rgb.astype(np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    max_rgb = np.maximum(np.maximum(r, g), b)
    min_rgb = np.minimum(np.minimum(r, g), b)
    saturation = np.where(max_rgb > 0, (max_rgb - min_rgb) / np.maximum(max_rgb, 1.0), 0)

    anomaly = (
        np.maximum(0.0, r - g) / 255.0 +
        np.maximum(0.0, ((r + b) * 0.5) - g) / 255.0 +
        (saturation * 0.35)
    )

    if not leaf_mask.any():
        return np.zeros_like(leaf_mask, dtype=bool), anomaly

    vals = anomaly[leaf_mask]
    if vals.size == 0:
        return np.zeros_like(leaf_mask, dtype=bool), anomaly

    threshold = float(np.percentile(vals, 82))
    threshold = max(0.12, min(0.55, threshold))
    mask = (anomaly >= threshold) & leaf_mask
    return mask, anomaly


def heatmap_to_boxes(
    heatmap: Optional[np.ndarray],
    image_size: tuple[int, int],
    *,
    max_boxes: int = MAX_ANNOTATION_BOXES,
    min_area_ratio: float = MIN_BBOX_AREA_RATIO,
):
    if heatmap is None:
        return []

    width, height = image_size
    if width <= 0 or height <= 0:
        return []

    hm = _resize_heatmap_to_image(heatmap, image_size)
    if hm is None:
        return []

    min_area = max(25, int(width * height * min_area_ratio))
    thresholds = [0.60, 0.50, 0.40]

    for thr in thresholds:
        mask = hm >= thr
        boxes = mask_to_boxes(
            mask,
            max_boxes=max_boxes,
            min_area=min_area,
            max_area_ratio=0.55,
            score_map=hm,
        )
        if boxes:
            return boxes

    return []


def build_annotated_image(image_bytes: bytes, boxes: list[dict]):
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    draw = ImageDraw.Draw(image)

    if boxes:
        thickness = max(2, min(image.size) // 180)
        for idx, box in enumerate(boxes, start=1):
            x = int(box["x"])
            y = int(box["y"])
            w = int(box["w"])
            h = int(box["h"])
            score = float(box.get("score", 0.0))
            color = (239, 68, 68)

            for t in range(thickness):
                draw.rectangle([x - t, y - t, x + w + t, y + h + t], outline=color)

            label = f"Area {idx} ({int(score * 100)}%)"
            draw.text((x + 4, max(2, y - 14)), label, fill=color)

    out = io.BytesIO()
    image.save(out, format="JPEG", quality=92)
    return out.getvalue()

def prepare_image(image_bytes: bytes) -> np.ndarray:
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    image = image.resize((IMG_SIZE, IMG_SIZE))
    return np.expand_dims(np.array(image), axis=0)


def _strip_markdown_fence(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_json_object_text(text: str) -> Optional[dict]:
    cleaned = _strip_markdown_fence(text)

    try:
        payload = json.loads(cleaned)
        if isinstance(payload, dict):
            return payload
    except Exception:
        pass

    match = re.search(r"\{[\s\S]*\}", cleaned)
    if not match:
        return None

    try:
        payload = json.loads(match.group(0))
    except Exception:
        return None

    return payload if isinstance(payload, dict) else None


def _normalize_ai_confidence(value) -> Optional[float]:
    if value is None:
        return None

    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None

    if not np.isfinite(numeric):
        return None

    if numeric <= 1.0:
        numeric *= 100.0

    numeric = max(0.0, min(100.0, numeric))
    return round(numeric, 2)


def _normalize_ai_plant_label(raw_label: Optional[str]) -> Optional[str]:
    if not raw_label:
        return None

    key = to_class_key(str(raw_label))

    if key in {"tomato", "tomat", "daun_tomat", "tomato_leaf", "tomato_plant"}:
        return "tomato"
    if key in {"rice", "padi", "daun_padi", "rice_leaf", "rice_plant"}:
        return "rice"
    if key in AI_PLANT_NON_KEYS or key in NON_PLANT_CLASS_KEYS:
        return "non_plant"
    if "non" in key and "plant" in key:
        return "non_plant"

    return None


def _normalize_ai_score_map(raw_scores) -> dict[str, float]:
    if not isinstance(raw_scores, dict):
        return {}

    normalized = {}
    for raw_key, raw_value in raw_scores.items():
        label = _normalize_ai_plant_label(str(raw_key))
        if label is None:
            continue

        try:
            score = float(raw_value)
        except (TypeError, ValueError):
            continue

        if not np.isfinite(score):
            continue

        if score > 1.0:
            score = score / 100.0
        score = max(0.0, min(1.0, score))

        normalized[label] = max(normalized.get(label, 0.0), score)

    if not normalized:
        return {}

    score_sum = sum(normalized.values())
    if score_sum > 0:
        normalized = {k: v / score_sum for k, v in normalized.items()}

    return {k: round(v, 4) for k, v in normalized.items()}


def _score_margin(score_map: dict[str, float]) -> Optional[float]:
    if not score_map:
        return None
    scores = sorted((float(v) for v in score_map.values()), reverse=True)
    if len(scores) < 2:
        return None
    return float(scores[0] - scores[1])


def _prepare_ai_plant_image_data_url(image_bytes: bytes) -> str:
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    image.thumbnail((AI_PLANT_MAX_IMAGE_SIZE, AI_PLANT_MAX_IMAGE_SIZE))

    out = io.BytesIO()
    image.save(out, format="JPEG", quality=90, optimize=True)
    encoded = base64.b64encode(out.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{encoded}"


def classify_plant_type_with_ai(image_bytes: bytes, visual_signals: Optional[dict] = None) -> Optional[dict]:
    if not AI_PLANT_CLIENT_READY or ai_plant_client is None:
        return None

    try:
        image_data_url = _prepare_ai_plant_image_data_url(image_bytes)
    except Exception as err:
        print(f"[WARN] Gagal memproses gambar untuk AI plant classifier: {err}")
        return None

    system_prompt = (
        "You are a strict image classifier for agriculture. "
        "Classify this image into exactly one of: tomato, rice, non_plant. "
        "Return JSON only with keys: plant_type, confidence, reason, scores. "
        "Use confidence in range 0-100. "
        "For scores, provide probabilities for tomato, rice, non_plant in range 0-1."
    )
    user_prompt = (
        "Analisis apakah gambar ini daun tanaman tomat, daun tanaman padi, atau bukan tanaman. "
        "Jawab dalam JSON sesuai format yang diminta."
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": image_data_url}},
            ],
        },
    ]

    response = None
    last_error = None
    request_kwargs = {
        "model": AI_PLANT_MODEL,
        "messages": messages,
        "max_tokens": 220,
        "temperature": 0.0,
    }

    for use_json_mode in (True, False):
        try:
            if use_json_mode:
                response = ai_plant_client.chat.completions.create(
                    **request_kwargs,
                    response_format={"type": "json_object"},
                )
            else:
                response = ai_plant_client.chat.completions.create(**request_kwargs)
            break
        except Exception as err:
            last_error = err
            response = None

    if response is None:
        print(f"[WARN] AI plant classifier gagal dipanggil: {last_error}")
        return None

    content = None
    try:
        content = response.choices[0].message.content
    except Exception:
        content = None

    if isinstance(content, list):
        text_parts = []
        for part in content:
            if isinstance(part, dict):
                part_type = part.get("type")
                part_text = part.get("text")
            else:
                part_type = getattr(part, "type", None)
                part_text = getattr(part, "text", None)

            if part_type == "text":
                text_parts.append(str(part_text or ""))
        content = "\n".join([item for item in text_parts if item]).strip()

    if not isinstance(content, str) or not content.strip():
        print("[WARN] AI plant classifier tidak mengembalikan content teks.")
        return None

    payload = _parse_json_object_text(content)
    if payload is None:
        print("[WARN] Respons AI plant classifier bukan JSON yang valid.")
        return None

    raw_scores = (
        payload.get("scores")
        or payload.get("probabilities")
        or payload.get("raw_score")
    )
    score_map = _normalize_ai_score_map(raw_scores)

    label_candidate = (
        payload.get("plant_type")
        or payload.get("label")
        or payload.get("class")
    )
    top_label = _normalize_ai_plant_label(
        str(label_candidate) if label_candidate is not None else None
    )
    if top_label is None and score_map:
        top_label = max(score_map.items(), key=lambda item: item[1])[0]

    confidence = _normalize_ai_confidence(payload.get("confidence"))
    if confidence is None and top_label and top_label in score_map:
        confidence = round(score_map[top_label] * 100.0, 2)
    if confidence is None:
        confidence = 0.0

    reason = str(payload.get("reason") or payload.get("description") or "OK").strip() or "OK"
    ai_debug_reason = f"AI classifier: {reason}"
    margin = _score_margin(score_map)

    if top_label == "non_plant":
        return {
            "plant_type": None,
            "is_valid_input": False,
            "confidence": confidence,
            "top_label": "non_plant",
            "raw_score": score_map,
            "reason": ai_debug_reason,
            "classifier_source": "ai",
            "visual_signals": visual_signals or {},
        }

    if top_label in {"tomato", "rice"}:
        is_confident = confidence >= AI_PLANT_MIN_CONFIDENCE

        if visual_signals and visual_signals.get("likely_non_plant"):
            return {
                "plant_type": None,
                "is_valid_input": False,
                "confidence": confidence,
                "top_label": "non_plant",
                "raw_score": score_map,
                "reason": (
                    "Visual gate menolak input karena ciri daun tidak terdeteksi kuat. "
                    f"Detail: {visual_signals.get('reason')}"
                ),
                "classifier_source": "visual_gate",
                "visual_signals": visual_signals,
            }

        if (
            margin is not None
            and confidence < AI_PLANT_STRICT_CONFIDENCE
            and margin < AI_PLANT_MIN_MARGIN
        ):
            return {
                "plant_type": None,
                "is_valid_input": False,
                "confidence": confidence,
                "top_label": top_label,
                "raw_score": score_map,
                "reason": (
                    f"Prediksi AI ambigu (margin {margin:.2f}) dan confidence {confidence:.2f}% "
                    "belum cukup aman untuk validasi."
                ),
                "classifier_source": "ai",
                "visual_signals": visual_signals or {},
            }

        return {
            "plant_type": top_label if is_confident else None,
            "is_valid_input": is_confident,
            "confidence": confidence,
            "top_label": top_label,
            "raw_score": score_map,
            "reason": (
                ai_debug_reason
                if is_confident
                else f"AI classifier confidence {confidence:.2f}% di bawah threshold {AI_PLANT_MIN_CONFIDENCE:.0f}%."
            ),
            "classifier_source": "ai",
            "visual_signals": visual_signals or {},
        }

    return {
        "plant_type": None,
        "is_valid_input": False,
        "confidence": confidence,
        "top_label": top_label,
        "raw_score": score_map,
        "reason": "AI classifier tidak dapat memastikan apakah ini daun tomat/padi.",
        "classifier_source": "ai",
        "visual_signals": visual_signals or {},
    }


def _normalize_plant_probs(raw_probs: np.ndarray) -> dict[str, float]:
    probs = np.array(raw_probs, dtype=np.float32).reshape(-1)
    if probs.size == 0:
        return {}

    if probs.size == 1:
        # Model legacy sigmoid: index 0=kelas pertama, index 1=kelas kedua.
        score_second = float(np.clip(probs[0], 0.0, 1.0))
        class_keys = PLANT_CLASS_KEYS[:2] if len(PLANT_CLASS_KEYS) >= 2 else DEFAULT_PLANT_CLASS_KEYS
        return {
            class_keys[0]: round(1.0 - score_second, 4),
            class_keys[1]: round(score_second, 4),
        }

    class_keys = PLANT_CLASS_KEYS
    if len(class_keys) != probs.size:
        class_keys = [f"class_{i}" for i in range(probs.size)]

    prob_sum = float(np.sum(probs))
    if prob_sum > 0:
        probs = probs / prob_sum

    return {
        str(key): round(float(prob), 4)
        for key, prob in zip(class_keys, probs)
    }


def classify_plant_type_with_model(image_array: np.ndarray, visual_signals: Optional[dict] = None) -> dict:
    if visual_signals and visual_signals.get("likely_non_plant"):
        return {
            "plant_type": None,
            "is_valid_input": False,
            "confidence": 0.0,
            "top_label": "non_plant",
            "raw_score": {},
            "reason": (
                "Visual gate menolak input sebelum model lokal, "
                "karena ciri daun tanaman tidak kuat."
            ),
            "classifier_source": "visual_gate",
            "visual_signals": visual_signals,
        }

    if plant_classifier is None:
        return {
            "plant_type": "tomato",
            "is_valid_input": True,
            "confidence": 100.0,
            "top_label": "tomato",
            "raw_score": {"tomato": 1.0, "rice": 0.0},
            "reason": "Plant classifier belum tersedia, fallback ke tomato.",
            "classifier_source": "model",
            "visual_signals": visual_signals or {},
        }

    raw_output = plant_classifier.predict(image_array, verbose=0)[0]
    prob_map = _normalize_plant_probs(raw_output)

    if not prob_map:
        return {
            "plant_type": None,
            "is_valid_input": False,
            "confidence": 0.0,
            "top_label": None,
            "raw_score": {},
            "reason": "Model plant classifier tidak mengembalikan probabilitas yang valid.",
            "classifier_source": "model",
            "visual_signals": visual_signals or {},
        }

    sorted_probs = sorted(prob_map.items(), key=lambda item: item[1], reverse=True)
    top_label, top_prob = sorted_probs[0]
    confidence = round(float(top_prob) * 100.0, 2)

    if top_label in NON_PLANT_CLASS_KEYS:
        return {
            "plant_type": None,
            "is_valid_input": False,
            "confidence": confidence,
            "top_label": top_label,
            "raw_score": prob_map,
            "reason": "Gambar terdeteksi sebagai non-plant.",
            "classifier_source": "model",
            "visual_signals": visual_signals or {},
        }

    if top_label in {"tomato", "rice"}:
        is_confident = confidence >= PLANT_CLASSIFIER_THRESHOLD
        return {
            "plant_type": top_label if is_confident else None,
            "is_valid_input": is_confident,
            "confidence": confidence,
            "top_label": top_label,
            "raw_score": prob_map,
            "reason": (
                f"Klasifikasi plant '{top_label}' di bawah threshold {PLANT_CLASSIFIER_THRESHOLD:.0f}%."
                if not is_confident
                else "OK"
            ),
            "classifier_source": "model",
            "visual_signals": visual_signals or {},
        }

    # Jika model memprediksi kelas lain yang tidak dikenali pipeline.
    return {
        "plant_type": None,
        "is_valid_input": False,
        "confidence": confidence,
        "top_label": top_label,
        "raw_score": prob_map,
        "reason": f"Kelas plant '{top_label}' belum didukung pipeline.",
        "classifier_source": "model",
        "visual_signals": visual_signals or {},
    }


def classify_plant_type(image_bytes: bytes, image_array: np.ndarray) -> dict:
    visual_signals = evaluate_visual_leaf_signals(image_bytes)
    non_plant_guard = detect_non_plant_patterns(image_bytes, visual_signals=visual_signals)
    if non_plant_guard.get("is_non_plant"):
        return {
            "plant_type": None,
            "is_valid_input": False,
            "confidence": 0.0,
            "top_label": "non_plant",
            "raw_score": {},
            "reason": str(non_plant_guard.get("reason") or "Visual guard menolak input."),
            "classifier_source": "visual_guard",
            "visual_signals": visual_signals,
        }

    ai_result = classify_plant_type_with_ai(image_bytes, visual_signals=visual_signals)
    if ai_result is not None:
        return ai_result

    if AI_PLANT_ENABLED and not AI_PLANT_FALLBACK_ON_UNAVAILABLE:
        return {
            "plant_type": None,
            "is_valid_input": False,
            "confidence": 0.0,
            "top_label": None,
            "raw_score": {},
            "reason": (
                "AI classifier tidak tersedia/invalid response. "
                "Sistem menolak input karena mode AI-only aktif."
            ),
            "classifier_source": "ai_unavailable",
            "visual_signals": visual_signals,
        }

    model_result = classify_plant_type_with_model(image_array, visual_signals=visual_signals)
    model_conf = float(model_result.get("confidence") or 0.0)
    if model_result.get("plant_type") in {"rice", "tomato"} and model_conf < MODEL_FALLBACK_MIN_CONFIDENCE:
        return {
            "plant_type": None,
            "is_valid_input": False,
            "confidence": round(model_conf, 2),
            "top_label": model_result.get("top_label"),
            "raw_score": model_result.get("raw_score"),
            "reason": (
                "Fallback model lokal tersedia, tetapi confidence belum cukup untuk validasi "
                f"({model_conf:.2f}% < {MODEL_FALLBACK_MIN_CONFIDENCE:.0f}%)."
            ),
            "classifier_source": "model_fallback",
            "visual_signals": visual_signals,
        }

    model_result["classifier_source"] = "model_fallback"
    fallback_note = model_result.get("reason") or "OK"
    model_result["reason"] = (
        f"{fallback_note} (fallback: AI unavailable, validasi pakai model lokal + visual guard)."
    )
    return model_result


def classify_tomato_disease(image_array: np.ndarray) -> dict:
    prediction = float(tomato_model.predict(image_array, verbose=0)[0][0])
    label = "healthy" if prediction >= 0.5 else "diseased"
    confidence = prediction * 100 if label == "healthy" else (1 - prediction) * 100
    return {
        "plant_type": "tomato",
        "plant_type_label": "Tomat",
        "label": label,
        "label_display": "Sehat" if label == "healthy" else "Sakit",
        "disease_name": None if label == "healthy" else "Penyakit Daun Tomat",
        "confidence": round(confidence, 2),
        "raw_score": round(prediction, 4),
        "description": "Daun tomat terdeteksi sehat." if label == "healthy" else "Daun tomat terdeteksi terkena penyakit.",
    }


def classify_rice_disease(image_array: np.ndarray) -> dict:
    if rice_model is None:
        return {
            "plant_type": "rice", "plant_type_label": "Padi",
            "label": "unknown", "label_display": "Tidak Diketahui",
            "disease_name": None, "confidence": 0.0, "raw_score": None,
            "description": "Model penyakit padi belum tersedia.",
        }
    probs = rice_model.predict(image_array, verbose=0)[0]
    class_idx = int(np.argmax(probs))
    confidence = float(probs[class_idx]) * 100

    if class_idx >= len(RICE_DISEASE_CLASS_KEYS):
        return {
            "plant_type": "rice", "plant_type_label": "Padi",
            "label": "unknown", "label_display": "Tidak Diketahui",
            "disease_name": None, "confidence": round(confidence, 2), "raw_score": None,
            "description": "Output model padi tidak konsisten dengan konfigurasi kelas.",
        }

    disease_key = RICE_DISEASE_CLASS_KEYS[class_idx]
    disease_name_raw = RICE_DISEASE_CLASS_NAMES[class_idx]
    disease_label = RICE_DISEASE_LABELS.get(disease_key, disease_name_raw)
    is_healthy_rice = "healthy" in disease_key

    if is_healthy_rice:
        label = "healthy"
        label_display = "Sehat"
        disease_name = None
        description = "Daun padi terdeteksi sehat."
    else:
        label = disease_key
        label_display = disease_label
        disease_name = disease_label
        description = f"Daun padi terdeteksi terkena {disease_label}."

    return {
        "plant_type": "rice", "plant_type_label": "Padi",
        "label": label, "label_display": label_display,
        "disease_name": disease_name,
        "confidence": round(confidence, 2),
        "raw_score": {cls: round(float(p), 4) for cls, p in zip(RICE_DISEASE_CLASS_KEYS, probs)},
        "description": description,
    }


def get_expected_detector_class_keys(prediction_result: dict) -> set[str]:
    plant_type = str(prediction_result.get("plant_type") or "").strip().lower()
    label = to_class_key(str(prediction_result.get("label") or "").strip().lower())
    if not plant_type or not label:
        return set()

    if plant_type == "tomato":
        if label == "diseased":
            return {"tomato_disease"}
        return set()

    if plant_type == "rice":
        if label in {"healthy", "unknown"} or "healthy" in label:
            return set()
        return {label}

    return set()


def detect_disease_boxes_with_detector(image_bytes: bytes, prediction_result: dict):
    if disease_detector is None:
        return []

    expected_keys = get_expected_detector_class_keys(prediction_result)
    if not expected_keys:
        return []

    allowed_indices = None
    if DETECTOR_CLASS_KEYS:
        allowed_indices = {
            idx
            for idx, key in enumerate(DETECTOR_CLASS_KEYS)
            if to_class_key(str(key)) in expected_keys
        }
        if not allowed_indices:
            return []

    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        width, height = image.size
    except Exception:
        return []

    if width <= 0 or height <= 0:
        return []

    try:
        results = disease_detector.predict(
            source=image,
            conf=DETECTOR_CONFIDENCE_THRESHOLD,
            iou=DETECTOR_IOU_THRESHOLD,
            verbose=False,
        )
    except Exception as err:
        print(f"[WARN] Inference detector gagal: {err}")
        return []

    if not results:
        return []

    first = results[0]
    boxes_obj = getattr(first, "boxes", None)
    if boxes_obj is None:
        return []

    out = []
    for det in boxes_obj:
        try:
            cls_idx = int(float(det.cls[0]))
            conf = float(det.conf[0])
            xyxy = det.xyxy[0].cpu().numpy().tolist()
            x1, y1, x2, y2 = [float(v) for v in xyxy]
        except Exception:
            continue

        if allowed_indices is not None and cls_idx not in allowed_indices:
            continue

        x = max(0, min(width - 1, int(round(x1))))
        y = max(0, min(height - 1, int(round(y1))))
        x2i = max(0, min(width, int(round(x2))))
        y2i = max(0, min(height, int(round(y2))))
        w = x2i - x
        h = y2i - y
        if w < 2 or h < 2:
            continue

        class_key = None
        if 0 <= cls_idx < len(DETECTOR_CLASS_KEYS):
            class_key = str(DETECTOR_CLASS_KEYS[cls_idx])

        out.append({
            "x": x,
            "y": y,
            "w": w,
            "h": h,
            "score": round(conf, 3),
            "class_key": class_key,
        })

    if not out:
        return []

    out.sort(key=lambda item: item["score"], reverse=True)
    return out[:MAX_ANNOTATION_BOXES]


def detect_disease_boxes(image_bytes: bytes, image_array: np.ndarray, prediction_result: dict):
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            width, height = img.size
    except Exception:
        return []

    plant_type = prediction_result.get("plant_type")
    label = prediction_result.get("label")

    if label in (None, "unknown", "healthy"):
        return []

    detector_boxes = detect_disease_boxes_with_detector(image_bytes, prediction_result)
    if detector_boxes:
        return detector_boxes

    if plant_type == "tomato":
        heatmap = generate_cam_heatmap(
            TOMATO_CAM_MODEL,
            image_array,
            binary_target="diseased",
        )
    elif plant_type == "rice":
        class_idx = None
        if label in RICE_DISEASE_CLASS_KEYS:
            class_idx = RICE_DISEASE_CLASS_KEYS.index(label)
        heatmap = generate_cam_heatmap(
            RICE_CAM_MODEL,
            image_array,
            class_index=class_idx,
        )
    else:
        return []

    try:
        image_rgb = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
    except Exception:
        image_rgb = None

    hm = _resize_heatmap_to_image(heatmap, (width, height))
    min_area = max(25, int(width * height * MIN_BBOX_AREA_RATIO))
    leaf_mask = build_leaf_mask(image_rgb) if image_rgb is not None else None

    # 1) Prioritas: area lesi visual (warna/tekstur) pada area daun
    if image_rgb is not None and leaf_mask is not None:
        lesion_mask = build_lesion_mask(image_rgb, leaf_mask)

        if hm is not None:
            cam_mask = hm >= 0.18
            mixed_mask = lesion_mask & cam_mask
            boxes = mask_to_boxes(
                mixed_mask,
                min_area=min_area,
                max_area_ratio=0.45,
                score_map=hm,
            )
            if boxes:
                return boxes

            # fallback masih spesifik lesi (tanpa pakai tengah)
            boxes = mask_to_boxes(
                lesion_mask,
                min_area=min_area,
                max_area_ratio=0.40,
                score_map=hm,
            )
            if boxes:
                return boxes
        else:
            boxes = mask_to_boxes(
                lesion_mask,
                min_area=min_area,
                max_area_ratio=0.35,
            )
            if boxes:
                return boxes

    # 2) Jika tidak ada mask lesi yang kuat, pakai CAM murni (tanpa kotak tengah default)
    boxes = heatmap_to_boxes(heatmap, (width, height), min_area_ratio=0.006)
    if boxes:
        return boxes

    # 3) Fallback terakhir: anomaly map pada area daun (tetap spesifik, bukan tengah)
    if image_rgb is not None and leaf_mask is not None:
        anomaly_mask, anomaly_map = build_anomaly_mask(image_rgb, leaf_mask)
        boxes = mask_to_boxes(
            anomaly_mask,
            min_area=max(16, min_area // 2),
            max_area_ratio=0.35,
            score_map=anomaly_map,
        )
        if boxes:
            return boxes

    return []


def run_prediction(image_bytes: bytes, filename: str) -> dict:
    """Jalankan full prediction pipeline, return result dict."""
    image_array = prepare_image(image_bytes)
    plant_pred = classify_plant_type(image_bytes, image_array)
    plant_type = plant_pred.get("plant_type")
    plant_confidence = float(plant_pred.get("confidence") or 0.0)
    top_label = plant_pred.get("top_label")
    plant_scores = plant_pred.get("raw_score")
    classifier_source = plant_pred.get("classifier_source")
    visual_signals = plant_pred.get("visual_signals") or {}
    green_ratio = visual_signals.get("green_ratio")
    try:
        green_ratio = float(green_ratio) if green_ratio is not None else None
    except (TypeError, ValueError):
        green_ratio = None

    if not plant_pred.get("is_valid_input"):
        if top_label in NON_PLANT_CLASS_KEYS or classifier_source in {"visual_gate", "visual_guard"}:
            message = "Gambar ini terdeteksi bukan tanaman padi atau tomat."
        else:
            message = "Gambar ini tidak dikenali sebagai daun tomat atau daun padi dengan tingkat keyakinan yang cukup."
        return {
            "filename": filename, "is_valid_input": False,
            "plant_type": None, "label": None, "label_display": None,
            "disease_name": None, "confidence": round(plant_confidence, 2),
            "raw_score": plant_scores, "annotated_boxes": [],
            "plant_type_confidence": round(plant_confidence, 2),
            "plant_classifier_source": classifier_source,
            "green_ratio": green_ratio,
            "visual_signals": visual_signals,
            "description": message,
            "debug_reason": plant_pred.get("reason"),
        }

    result = classify_tomato_disease(image_array) if plant_type == "tomato" else classify_rice_disease(image_array)
    boxes = detect_disease_boxes(image_bytes, image_array, result)
    return {
        "filename": filename, "is_valid_input": True,
        "plant_type_confidence": round(plant_confidence, 2),
        "plant_classifier_source": classifier_source,
        "green_ratio": green_ratio,
        "visual_signals": visual_signals,
        "debug_reason": plant_pred.get("reason"),
        "plant_raw_score": plant_scores,
        "annotated_boxes": boxes,
        **result,
    }


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class NoteUpdate(BaseModel):
    note: str


class ReviewUpdate(BaseModel):
    annotation_status: str
    final_label: Optional[str] = None


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"message": "Plant Disease AI API is running"}


@app.get("/uploads/{object_key:path}")
def get_uploaded_image(object_key: str):
    try:
        stored = storage.read_bytes(object_key)
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail="File tidak ditemukan.")
    return Response(content=stored.body, media_type=stored.content_type)


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    """Prediksi tanpa menyimpan — untuk preview langsung."""
    allowed_types = {"image/jpeg", "image/png", "image/webp"}
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail=f"Format tidak didukung: {file.content_type}.")

    image_bytes = await file.read()
    if len(image_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Ukuran file melebihi batas 10MB.")

    try:
        Image.open(io.BytesIO(image_bytes)).verify()
    except Exception:
        raise HTTPException(status_code=400, detail="File tidak dapat dibaca sebagai gambar.")

    result = run_prediction(image_bytes, file.filename or "unknown")
    status = 200 if result.get("is_valid_input") else 422
    return JSONResponse(status_code=status, content=result)


@app.post("/analyses")
async def create_analysis(
    file: UploadFile = File(...),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
):
    """
    Supervisor: upload foto, jalankan prediksi, simpan ke database.
    Returns hasil analisis + ID yang tersimpan.
    """
    allowed_types = {"image/jpeg", "image/png", "image/webp"}
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail=f"Format tidak didukung: {file.content_type}.")

    image_bytes = await file.read()
    if len(image_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Ukuran file melebihi batas 10MB.")

    try:
        Image.open(io.BytesIO(image_bytes)).verify()
    except Exception:
        raise HTTPException(status_code=400, detail="File tidak dapat dibaca sebagai gambar.")

    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=400,
            detail="latitude dan longitude harus dikirim berpasangan.",
        )

    parsed_latitude = parse_coordinate_input(
        latitude,
        field_name="latitude",
        min_value=-90.0,
        max_value=90.0,
    )
    parsed_longitude = parse_coordinate_input(
        longitude,
        field_name="longitude",
        min_value=-180.0,
        max_value=180.0,
    )

    # Jalankan prediksi
    ext = Path(file.filename or "image.jpg").suffix or ".jpg"
    image_id = str(uuid.uuid4())
    image_filename = f"{image_id}{ext}"
    result = run_prediction(image_bytes, file.filename or "unknown")
    result["latitude"] = parsed_latitude
    result["longitude"] = parsed_longitude
    boxes = result.get("annotated_boxes") or []
    initial_final_label = infer_initial_final_label(result)
    annotation_status = "pending"
    image_rel_path = upload_path_for_key(image_filename)

    # Simpan gambar annotated (dengan kotak area penyakit)
    annotated_filename = f"{image_id}_annotated.jpg"
    annotated_rel_path = upload_path_for_key(annotated_filename)
    try:
        annotated_bytes = build_annotated_image(image_bytes, boxes)
    except Exception as err:
        print(f"[WARN] Gagal membuat gambar annotated: {err}")
        annotated_bytes = image_bytes

    result["annotated_image_url"] = annotated_rel_path

    now = utc_now()
    saved_keys: list[str] = []
    try:
        storage.save_bytes(image_filename, image_bytes, file.content_type)
        saved_keys.append(image_filename)
        storage.save_bytes(annotated_filename, annotated_bytes, "image/jpeg")
        saved_keys.append(annotated_filename)

        with db_engine.begin() as conn:
            conn.execute(
                insert(analyses_table).values(
                    id=image_id,
                    filename=file.filename or "unknown",
                    image_path=image_rel_path,
                    annotated_image_path=annotated_rel_path,
                    plant_type=result.get("plant_type"),
                    label=result.get("label"),
                    label_display=result.get("label_display"),
                    disease_name=result.get("disease_name"),
                    confidence=result.get("confidence"),
                    is_valid_input=bool(result.get("is_valid_input")),
                    bbox_json=boxes,
                    annotation_status=annotation_status,
                    final_label=initial_final_label,
                    reviewed_at=None,
                    latitude=parsed_latitude,
                    longitude=parsed_longitude,
                    result_json=result,
                    created_at=now,
                )
            )
    except Exception:
        for key in saved_keys:
            try:
                storage.delete(key)
            except Exception as cleanup_err:
                print(f"[WARN] Gagal membersihkan object {key}: {cleanup_err}")
        raise

    return {
        **result,
        "id": image_id,
        "image_url": image_rel_path,
        "annotated_image_url": annotated_rel_path,
        "annotation_status": annotation_status,
        "final_label": initial_final_label,
        "final_label_display": get_final_label_display(result.get("plant_type"), initial_final_label),
        "allowed_final_labels": get_allowed_final_labels(
            result.get("plant_type"),
            bool(result.get("is_valid_input")),
        ),
        "latitude": parsed_latitude,
        "longitude": parsed_longitude,
        "created_at": to_iso(now),
    }


@app.get("/analyses")
def list_analyses():
    """Manager: ambil semua hasil analisis, terbaru di atas."""
    with db_engine.connect() as conn:
        rows = conn.execute(
            select(analyses_table).order_by(analyses_table.c.created_at.desc())
        ).mappings().all()

    return [serialize_analysis_row(row) for row in rows]


@app.patch("/analyses/{analysis_id}/note")
def update_note(analysis_id: str, body: NoteUpdate):
    """Manager: tambah atau update catatan pada hasil analisis."""
    with db_engine.begin() as conn:
        cursor = conn.execute(
            update(analyses_table)
            .where(analyses_table.c.id == analysis_id)
            .values(manager_note=body.note)
        )

    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Analisis tidak ditemukan.")
    return {"id": analysis_id, "manager_note": body.note}


@app.patch("/analyses/{analysis_id}/review")
def update_review(analysis_id: str, body: ReviewUpdate):
    status = (body.annotation_status or "").strip().lower()
    if status not in ANNOTATION_STATUSES:
        raise HTTPException(
            status_code=400,
            detail="annotation_status harus salah satu: pending, verified, rejected.",
        )

    with db_engine.connect() as conn:
        row = conn.execute(
            select(
                analyses_table.c.id,
                analyses_table.c.plant_type,
                analyses_table.c.is_valid_input,
            ).where(analyses_table.c.id == analysis_id)
        ).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Analisis tidak ditemukan.")

    plant_type = row["plant_type"]
    is_valid_input = bool(row["is_valid_input"])
    allowed_labels = get_allowed_final_labels(plant_type, is_valid_input)
    allowed_values = {item["value"] for item in allowed_labels}

    final_label = body.final_label
    if isinstance(final_label, str):
        final_label = final_label.strip().lower()
    if not final_label:
        final_label = None

    if final_label and allowed_values and final_label not in allowed_values:
        raise HTTPException(
            status_code=400,
            detail=f"final_label tidak valid untuk plant_type '{plant_type}'.",
        )

    reviewed_at = None
    if status == "verified":
        if not is_valid_input:
            raise HTTPException(
                status_code=400,
                detail="Input tidak valid tidak dapat diverifikasi untuk dataset training.",
            )
        if not final_label:
            raise HTTPException(
                status_code=400,
                detail="final_label wajib diisi saat status = verified.",
            )
        reviewed_at = utc_now()
    elif status == "rejected":
        final_label = None
        reviewed_at = utc_now()
    else:
        reviewed_at = None

    with db_engine.begin() as conn:
        cursor = conn.execute(
            update(analyses_table)
            .where(analyses_table.c.id == analysis_id)
            .values(
                annotation_status=status,
                final_label=final_label,
                reviewed_at=reviewed_at,
            )
        )

    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Analisis tidak ditemukan.")

    return {
        "id": analysis_id,
        "annotation_status": status,
        "final_label": final_label,
        "final_label_display": get_final_label_display(plant_type, final_label),
        "reviewed_at": to_iso(reviewed_at),
    }


@app.delete("/analyses/{analysis_id}")
def delete_analysis(analysis_id: str):
    """Hapus satu analisis beserta fotonya."""
    with db_engine.connect() as conn:
        row = conn.execute(
            select(
                analyses_table.c.image_path,
                analyses_table.c.annotated_image_path,
            ).where(analyses_table.c.id == analysis_id)
        ).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Analisis tidak ditemukan.")

    # Hapus file gambar
    for path_like in [row["image_path"], row["annotated_image_path"]]:
        object_key = key_from_upload_path(path_like)
        if object_key:
            storage.delete(object_key)

    with db_engine.begin() as conn:
        conn.execute(delete(analyses_table).where(analyses_table.c.id == analysis_id))
    return {"deleted": analysis_id}
