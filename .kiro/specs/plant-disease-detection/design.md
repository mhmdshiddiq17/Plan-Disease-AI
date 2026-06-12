# Design Document: Plant Disease Detection

## Overview

Aplikasi berbasis AI untuk mendeteksi dan mengklasifikasikan penyakit tanaman melalui gambar yang diunggah atau diambil langsung via kamera. Sistem menggunakan model deep learning (CNN/Transfer Learning) yang di-serve melalui FastAPI backend, dikonsumsi oleh frontend Next.js yang mendukung upload gambar dan live camera capture, serta menampilkan hasil klasifikasi beserta confidence score dan rekomendasi penanganan.

Arsitektur sistem dirancang modular: ML Model Service berjalan terpisah dari Web API layer, sehingga model dapat diperbarui atau diganti tanpa memengaruhi lapisan lain. Dataset yang tersedia (160 gambar diseased + 160 gambar healthy) digunakan untuk training dan evaluasi model binary classifier berbasis transfer learning.

---

## Bagian 1: High-Level Design

### 1.1 Arsitektur Sistem End-to-End

```mermaid
graph TD
    subgraph Client["Client Layer"]
        A[Mobile Browser / Web App]
        B[Kamera Device]
        C[File Upload]
    end

    subgraph Frontend["Frontend — Next.js"]
        D[Camera Capture Component]
        E[Image Upload Component]
        F[Result Display Component]
        G[Recommendation Panel]
    end

    subgraph Backend["Backend — FastAPI"]
        H[REST API Gateway]
        I[Image Preprocessing Service]
        J[Prediction Controller]
        K[Recommendation Engine]
    end

    subgraph MLService["ML Model Service"]
        L[TensorFlow Model Loader]
        M[CNN / Transfer Learning Model]
        N[Inference Engine]
    end

    subgraph Storage["Storage Layer"]
        O[Model Storage — .keras file]
        P[Image Cache — Temp Storage]
        Q[Disease Knowledge Base — JSON/DB]
    end

    A --> D
    A --> E
    B --> D
    C --> E
    D --> H
    E --> H
    H --> I
    I --> J
    J --> L
    L --> M
    M --> N
    N --> J
    J --> K
    K --> Q
    K --> F
    F --> G
    O --> L
    I --> P
```

### 1.2 Komponen Utama

#### Frontend (Next.js / React)

| Komponen | Tanggung Jawab |
|---|---|
| `CameraCapture` | Akses kamera device via WebRTC, capture frame, preview real-time |
| `ImageUpload` | Drag-and-drop atau file picker, validasi format & ukuran |
| `PredictionResult` | Menampilkan label, confidence score, progress bar visual |
| `RecommendationPanel` | Menampilkan rekomendasi penanganan berdasarkan jenis penyakit |
| `HistoryList` | Riwayat prediksi sesi aktif (opsional, client-side state) |

#### Backend API (FastAPI)

| Endpoint | Tanggung Jawab |
|---|---|
| `POST /predict` | Menerima gambar, preprocessing, inferensi, return hasil |
| `GET /diseases` | Mengembalikan daftar penyakit yang dikenali beserta metadata |
| `GET /health` | Health check untuk monitoring |
| `GET /model/info` | Informasi versi model yang aktif |

#### ML Model Service

| Komponen | Tanggung Jawab |
|---|---|
| `ModelLoader` | Load model `.keras` saat startup, caching di memori |
| `ImagePreprocessor` | Resize, normalisasi, konversi ke tensor |
| `InferenceEngine` | Jalankan `model.predict()`, parse output |
| `ConfidenceParser` | Konversi raw score ke label + confidence percentage |

### 1.3 Data Flow Utama

#### Flow: Upload Gambar → Prediksi → Rekomendasi

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend (Next.js)
    participant API as Backend (FastAPI)
    participant ML as ML Model
    participant KB as Knowledge Base

    U->>FE: Upload gambar / Capture kamera
    FE->>FE: Validasi format & ukuran (client-side)
    FE->>API: POST /predict (multipart/form-data)
    API->>API: Validasi file (format, ukuran)
    API->>API: Preprocessing (resize 224x224, normalize)
    API->>ML: model.predict(image_tensor)
    ML-->>API: raw_score (float 0.0–1.0)
    API->>API: Parse label & confidence
    API->>KB: Query rekomendasi berdasarkan label
    KB-->>API: Rekomendasi penanganan
    API-->>FE: JSON response (label, confidence, rekomendasi)
    FE->>U: Tampilkan hasil + rekomendasi
```

#### Flow: Camera Real-time (Opsional Enhancement)

```mermaid
sequenceDiagram
    participant U as User
    participant CAM as Camera Component
    participant FE as Frontend
    participant API as Backend

    U->>CAM: Buka kamera
    CAM->>CAM: Stream video via WebRTC
    U->>CAM: Tekan tombol "Capture"
    CAM->>FE: Canvas snapshot (base64/blob)
    FE->>API: POST /predict (blob)
    API-->>FE: Hasil prediksi
    FE->>U: Overlay hasil pada preview
```

### 1.4 Data Model

#### Request Model

```typescript
// Multipart form-data
interface PredictRequest {
  file: File  // image/jpeg, image/png, image/webp — max 10MB
}
```

#### Response Model

```typescript
interface PredictResponse {
  filename: string           // nama file asli
  label: "diseased" | "healthy"
  confidence: number         // 0.00 – 100.00 (persentase)
  raw_score: number          // 0.0 – 1.0 (output sigmoid)
  description: string        // deskripsi singkat hasil
  recommendation: Recommendation
  processing_time_ms: number
}

interface Recommendation {
  disease_name: string | null   // null jika healthy
  severity: "none" | "low" | "medium" | "high"
  treatment: string[]           // langkah-langkah penanganan
  prevention: string[]          // langkah pencegahan
  references: string[]          // sumber referensi (opsional)
}
```

#### Disease Knowledge Base Entry

```typescript
interface DiseaseEntry {
  id: string
  name: string
  plant_type: string
  symptoms: string[]
  severity_default: "low" | "medium" | "high"
  treatment: string[]
  prevention: string[]
  image_examples: string[]  // path ke contoh gambar
}
```

---

## Architecture

Lihat detail arsitektur pada Bagian 1.1 di atas (High-Level Architecture). Sistem terdiri dari tiga layer utama: **Frontend (Next.js)** yang menangani UI dan kamera, **Backend API (FastAPI)** yang mengorkestrasi preprocessing dan inferensi, serta **ML Model Service (TensorFlow)** yang menjalankan prediksi. Ketiga layer berkomunikasi via REST API dengan format JSON.

## Components and Interfaces

Lihat detail komponen pada Bagian 1.2 (Komponen Utama) dan Bagian 2.6 (Key Functions). Komponen utama meliputi `InferenceEngine`, `ImagePreprocessor`, `RecommendationEngine` di backend, serta `CameraCapture`, `ImageUpload`, `PredictionResult` di frontend.

## Data Models

Lihat detail data model pada Bagian 1.4 (Data Model) dan Bagian 2.3 (API Endpoints). Model utama: `PredictRequest`, `PredictResponse`, `Recommendation`, dan `DiseaseEntry`.

## Correctness Properties

### Property 1: Confidence selalu dalam range valid

Untuk semua `raw_score ∈ [0.0, 1.0]`, nilai `confidence` yang dihasilkan selalu berada dalam range `[50.0, 100.0]`. Ini menjamin bahwa sistem tidak pernah menampilkan confidence di bawah 50% (karena threshold 0.5 memastikan label selalu dipilih berdasarkan sisi yang lebih dominan).

### Property 2: Label konsisten dengan raw score

Untuk semua `raw_score >= 0.5`, label selalu `"healthy"`. Untuk semua `raw_score < 0.5`, label selalu `"diseased"`. Tidak ada kondisi di mana label ambigu atau tidak terdefinisi.

### Property 3: Preprocessing menghasilkan tensor dengan shape dan range yang benar

Untuk semua gambar valid (JPEG/PNG/WEBP), fungsi `preprocess_image` selalu menghasilkan tensor dengan `shape == (1, 224, 224, 3)` dan semua nilai pixel dalam range `[0.0, 1.0]`.

### Property 4: Rekomendasi konsisten dengan label

Untuk semua prediksi dengan `label == "healthy"`, `recommendation.severity` selalu `"none"` dan `recommendation.treatment` selalu berupa list kosong. Untuk `label == "diseased"`, `recommendation.treatment` selalu berisi minimal satu langkah penanganan.

## Error Handling

| Skenario | HTTP Status | Pesan | Recovery |
|---|---|---|---|
| Format file tidak didukung | 400 | "Format tidak didukung. Gunakan JPEG, PNG, atau WEBP." | Client kirim ulang dengan format benar |
| File terlalu besar (>10MB) | 400 | "Ukuran file melebihi batas 10MB." | Client kompres gambar |
| File bukan gambar valid | 400 | "File tidak dapat dibaca sebagai gambar." | Client pilih file lain |
| Model belum ter-load | 503 | "Model sedang tidak tersedia. Coba lagi." | Retry setelah beberapa detik |
| Error inferensi internal | 500 | "Terjadi kesalahan saat memproses gambar." | Log error, return generic message |
| Request timeout | 504 | "Waktu pemrosesan habis." | Client retry |

## Testing Strategy

### Unit Testing

```python
def test_preprocess_output_shape():
    """Pastikan output shape selalu (1, 224, 224, 3)"""

def test_preprocess_pixel_range():
    """Pastikan nilai pixel dalam [0.0, 1.0] setelah normalisasi"""

def test_parse_output_healthy():
    """raw_score=0.8 → label='healthy', confidence=80.0"""

def test_parse_output_diseased():
    """raw_score=0.2 → label='diseased', confidence=80.0"""
```

### Property-Based Testing

Menggunakan **Hypothesis** (Python):

```python
@given(st.floats(min_value=0.0, max_value=1.0))
def test_confidence_always_in_range(raw_score):
    label, confidence = parse_output(raw_score)
    assert 50.0 <= confidence <= 100.0
```

### Integration Testing

```python
def test_predict_with_diseased_image():
    """Gambar dari dataset/test/diseased/ harus return label='diseased'"""

def test_predict_with_healthy_image():
    """Gambar dari dataset/test/healthy/ harus return label='healthy'"""
```

---

## Bagian 2: Low-Level Design

### 2.1 Model AI — CNN / Transfer Learning

#### Arsitektur Model

Model menggunakan **Transfer Learning** berbasis **MobileNetV2** (ringan, cocok untuk deployment) atau **EfficientNetB0** sebagai backbone, dengan custom classification head untuk binary classification (diseased vs healthy).

```mermaid
graph LR
    A[Input Image\n224x224x3] --> B[MobileNetV2\nBackbone\npre-trained ImageNet]
    B --> C[Global Average\nPooling 2D]
    C --> D[Dense 128\nReLU + Dropout 0.3]
    D --> E[Dense 1\nSigmoid]
    E --> F[Output\n0.0 - 1.0]
```

**Interpretasi Output Sigmoid:**
- `score >= 0.5` → label: `"healthy"`, confidence: `score * 100`
- `score < 0.5` → label: `"diseased"`, confidence: `(1 - score) * 100`

#### Training Configuration

```python
# Konfigurasi training (referensi untuk reproduksi)
TRAINING_CONFIG = {
    "base_model": "MobileNetV2",
    "input_shape": (224, 224, 3),
    "pretrained_weights": "imagenet",
    "freeze_base": True,           # Phase 1: hanya train head
    "fine_tune_layers": 30,        # Phase 2: unfreeze 30 layer terakhir
    "optimizer": "Adam",
    "learning_rate": 1e-4,
    "fine_tune_lr": 1e-5,
    "batch_size": 32,
    "epochs_phase1": 10,
    "epochs_phase2": 20,
    "loss": "binary_crossentropy",
    "metrics": ["accuracy", "AUC"],
    "augmentation": {
        "rotation_range": 30,
        "width_shift_range": 0.2,
        "height_shift_range": 0.2,
        "horizontal_flip": True,
        "zoom_range": 0.2,
        "brightness_range": [0.8, 1.2]
    }
}
```

### 2.2 Algoritma Preprocessing Gambar

#### Pipeline Preprocessing

```mermaid
graph LR
    A[Raw Image Bytes] --> B[Decode & Open\nPIL.Image]
    B --> C[Convert to RGB\n3 channels]
    C --> D[Resize\n224x224 px]
    D --> E[Convert to\nnumpy array]
    E --> F[Normalize\npixel / 255.0]
    F --> G[Add batch dim\nexpand_dims axis=0]
    G --> H[Tensor\n1x224x224x3]
```

#### Fungsi Preprocessing (Python)

```python
def preprocess_image(image_bytes: bytes) -> np.ndarray:
    """
    Preprocessing gambar dari bytes ke tensor siap inferensi.
    
    Preconditions:
        - image_bytes adalah bytes valid dari file gambar (JPEG/PNG/WEBP)
        - Ukuran file tidak melebihi MAX_FILE_SIZE (10MB)
    
    Postconditions:
        - Return array shape (1, 224, 224, 3)
        - Nilai pixel dalam range [0.0, 1.0]
        - dtype: float32
    
    Args:
        image_bytes: Raw bytes dari file gambar
        
    Returns:
        np.ndarray: Tensor shape (1, 224, 224, 3), dtype float32
        
    Raises:
        ValueError: Jika format gambar tidak didukung
        PIL.UnidentifiedImageError: Jika bytes bukan gambar valid
    """
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    image = image.resize((IMG_SIZE, IMG_SIZE), resample=Image.LANCZOS)
    image_array = np.array(image, dtype=np.float32)
    image_array = image_array / 255.0                    # Normalisasi [0, 1]
    image_array = np.expand_dims(image_array, axis=0)   # Tambah batch dim
    return image_array


def validate_image_file(file: UploadFile) -> None:
    """
    Validasi file gambar sebelum diproses.
    
    Preconditions:
        - file adalah UploadFile dari FastAPI
    
    Postconditions:
        - Tidak raise exception jika file valid
        - Raise HTTPException jika file tidak valid
    
    Raises:
        HTTPException(400): Format tidak didukung atau ukuran melebihi batas
    """
    ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
    MAX_SIZE_BYTES = 10 * 1024 * 1024  # 10MB
    
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Format tidak didukung: {file.content_type}. Gunakan JPEG, PNG, atau WEBP."
        )
```

### 2.3 API Endpoints — Detail Implementasi

#### `POST /predict`

```python
@app.post("/predict", response_model=PredictResponse)
async def predict(file: UploadFile = File(...)) -> PredictResponse:
    """
    Endpoint utama untuk prediksi penyakit tanaman.
    
    Preconditions:
        - file adalah gambar valid (JPEG/PNG/WEBP)
        - Ukuran file <= 10MB
        - Model sudah ter-load di memori
    
    Postconditions:
        - Return PredictResponse dengan label, confidence, dan rekomendasi
        - confidence selalu dalam range [0.0, 100.0]
        - label selalu "diseased" atau "healthy"
    
    Returns:
        PredictResponse: Hasil prediksi lengkap
        
    Raises:
        HTTPException(400): File tidak valid
        HTTPException(500): Error saat inferensi model
    """
```

**Request:**
```
POST /predict
Content-Type: multipart/form-data

file: <binary image data>
```

**Response (200 OK):**
```json
{
  "filename": "leaf_photo.jpg",
  "label": "diseased",
  "confidence": 87.43,
  "raw_score": 0.1257,
  "description": "Tanaman terdeteksi terkena penyakit",
  "recommendation": {
    "disease_name": "Leaf Blight",
    "severity": "medium",
    "treatment": [
      "Semprot fungisida berbahan aktif mankozeb",
      "Buang daun yang terinfeksi dan bakar",
      "Hindari penyiraman dari atas daun"
    ],
    "prevention": [
      "Rotasi tanaman setiap musim",
      "Jaga jarak tanam untuk sirkulasi udara",
      "Gunakan benih bersertifikat bebas penyakit"
    ],
    "references": []
  },
  "processing_time_ms": 142
}
```

**Response (400 Bad Request):**
```json
{
  "detail": "Format tidak didukung: application/pdf. Gunakan JPEG, PNG, atau WEBP."
}
```

#### `GET /diseases`

```
GET /diseases

Response (200 OK):
{
  "diseases": [
    {
      "id": "leaf_blight",
      "name": "Leaf Blight",
      "plant_type": "general",
      "symptoms": ["bercak coklat pada daun", "tepi daun mengering"],
      "severity_default": "medium",
      "treatment": [...],
      "prevention": [...]
    }
  ],
  "total": 1
}
```

#### `GET /health`

```
GET /health

Response (200 OK):
{
  "status": "ok",
  "model_loaded": true,
  "model_path": "model/plant_binary_model.keras",
  "uptime_seconds": 3600
}
```

#### `GET /model/info`

```
GET /model/info

Response (200 OK):
{
  "model_name": "plant_binary_model",
  "version": "1.0.0",
  "architecture": "MobileNetV2 + Custom Head",
  "input_shape": [224, 224, 3],
  "classes": ["diseased", "healthy"],
  "trained_on": "PlantVillage subset",
  "accuracy": 0.94
}
```

### 2.4 Struktur Kode Backend

```
ml-ai/
├── app.py                    # FastAPI app, routes, startup
├── model/
│   └── plant_binary_model.keras
├── services/
│   ├── __init__.py
│   ├── predictor.py          # InferenceEngine, ConfidenceParser
│   ├── preprocessor.py       # ImagePreprocessor
│   └── recommender.py        # RecommendationEngine
├── models/
│   ├── __init__.py
│   ├── request.py            # Pydantic request schemas
│   └── response.py           # Pydantic response schemas
├── data/
│   └── diseases.json         # Disease knowledge base
├── training/
│   ├── train.py              # Script training model
│   ├── evaluate.py           # Script evaluasi
│   └── augment.py            # Data augmentation helpers
├── dataset/
│   └── test/
│       ├── diseased/         # 160 gambar
│       └── healthy/          # 160 gambar
└── requirements.txt
```

### 2.5 Struktur Kode Frontend

```
frontend/                     # Next.js App
├── app/
│   ├── page.tsx              # Halaman utama
│   ├── layout.tsx
│   └── globals.css
├── components/
│   ├── CameraCapture.tsx     # WebRTC camera component
│   ├── ImageUpload.tsx       # Drag-drop upload component
│   ├── PredictionResult.tsx  # Hasil prediksi + confidence bar
│   ├── RecommendationPanel.tsx
│   └── LoadingSpinner.tsx
├── lib/
│   ├── api.ts                # API client (fetch wrapper)
│   └── types.ts              # TypeScript interfaces
└── public/
    └── icons/
```

### 2.6 Key Functions — Signatures & Spesifikasi Formal

#### `predictor.py`

```python
class InferenceEngine:
    def __init__(self, model_path: str) -> None:
        """
        Load model dari disk ke memori saat inisialisasi.
        
        Preconditions:
            - model_path menunjuk ke file .keras yang valid
        Postconditions:
            - self.model ter-load dan siap digunakan
        Raises:
            FileNotFoundError: Jika model_path tidak ditemukan
            tf.errors.InvalidArgumentError: Jika file bukan model valid
        """

    def predict(self, image_tensor: np.ndarray) -> dict:
        """
        Jalankan inferensi pada tensor gambar.
        
        Preconditions:
            - image_tensor.shape == (1, 224, 224, 3)
            - image_tensor.dtype == float32
            - Nilai pixel dalam range [0.0, 1.0]
        Postconditions:
            - Return dict dengan keys: label, confidence, raw_score
            - confidence dalam range [0.0, 100.0]
            - label ∈ {"diseased", "healthy"}
        
        Args:
            image_tensor: np.ndarray shape (1, 224, 224, 3)
        Returns:
            dict: {"label": str, "confidence": float, "raw_score": float}
        """

    def _parse_output(self, raw_score: float) -> tuple[str, float]:
        """
        Konversi raw sigmoid output ke label dan confidence.
        
        Preconditions:
            - raw_score ∈ [0.0, 1.0]
        Postconditions:
            - label ∈ {"diseased", "healthy"}
            - confidence ∈ [50.0, 100.0]  (selalu >= 50 karena threshold 0.5)
        
        Loop Invariants: N/A (fungsi tanpa loop)
        """
```

#### `recommender.py`

```python
class RecommendationEngine:
    def __init__(self, knowledge_base_path: str) -> None:
        """
        Load disease knowledge base dari JSON.
        
        Preconditions:
            - knowledge_base_path menunjuk ke file JSON valid
        Postconditions:
            - self.diseases ter-load sebagai dict
        """

    def get_recommendation(self, label: str, confidence: float) -> Recommendation:
        """
        Dapatkan rekomendasi penanganan berdasarkan hasil prediksi.
        
        Preconditions:
            - label ∈ {"diseased", "healthy"}
            - confidence ∈ [0.0, 100.0]
        Postconditions:
            - Jika label == "healthy": return Recommendation dengan severity "none"
            - Jika label == "diseased": return Recommendation dengan treatment & prevention
            - Return selalu non-null
        
        Args:
            label: Hasil klasifikasi
            confidence: Tingkat kepercayaan (0-100)
        Returns:
            Recommendation: Objek rekomendasi lengkap
        """
```

#### `api.ts` (Frontend)

```typescript
/**
 * Kirim gambar ke backend untuk prediksi.
 * 
 * Preconditions:
 *   - imageFile adalah File object valid (JPEG/PNG/WEBP)
 *   - imageFile.size <= 10 * 1024 * 1024 (10MB)
 * 
 * Postconditions:
 *   - Return PredictResponse jika sukses
 *   - Throw ApiError jika request gagal
 * 
 * @param imageFile - File gambar yang akan diprediksi
 * @returns Promise<PredictResponse>
 */
async function predictDisease(imageFile: File): Promise<PredictResponse>

/**
 * Ambil daftar penyakit yang dikenali sistem.
 * 
 * Postconditions:
 *   - Return array DiseaseEntry (bisa kosong)
 * 
 * @returns Promise<DiseaseEntry[]>
 */
async function getDiseases(): Promise<DiseaseEntry[]>
```

### 2.7 Algoritma Inferensi — Pseudocode Lengkap

```pascal
ALGORITHM predict_plant_disease(image_file)
INPUT: image_file (UploadFile)
OUTPUT: PredictResponse

BEGIN
  // Validasi input
  ASSERT image_file IS NOT NULL
  validate_image_file(image_file)
  
  // Baca bytes
  image_bytes ← await image_file.read()
  ASSERT length(image_bytes) > 0
  
  // Preprocessing
  image_tensor ← preprocess_image(image_bytes)
  ASSERT shape(image_tensor) = (1, 224, 224, 3)
  ASSERT dtype(image_tensor) = float32
  
  // Inferensi
  start_time ← current_time_ms()
  raw_score ← model.predict(image_tensor)[0][0]
  ASSERT raw_score ∈ [0.0, 1.0]
  
  // Parse output
  IF raw_score >= 0.5 THEN
    label ← "healthy"
    confidence ← raw_score * 100
  ELSE
    label ← "diseased"
    confidence ← (1 - raw_score) * 100
  END IF
  
  ASSERT confidence ∈ [50.0, 100.0]
  
  // Dapatkan rekomendasi
  recommendation ← get_recommendation(label, confidence)
  
  // Hitung waktu proses
  processing_time ← current_time_ms() - start_time
  
  RETURN PredictResponse {
    filename: image_file.filename,
    label: label,
    confidence: round(confidence, 2),
    raw_score: raw_score,
    description: format_description(label),
    recommendation: recommendation,
    processing_time_ms: processing_time
  }
END
```

### 2.8 Error Handling

| Skenario | HTTP Status | Pesan | Recovery |
|---|---|---|---|
| Format file tidak didukung | 400 | "Format tidak didukung. Gunakan JPEG, PNG, atau WEBP." | Client kirim ulang dengan format benar |
| File terlalu besar (>10MB) | 400 | "Ukuran file melebihi batas 10MB." | Client kompres gambar |
| File bukan gambar valid | 400 | "File tidak dapat dibaca sebagai gambar." | Client pilih file lain |
| Model belum ter-load | 503 | "Model sedang tidak tersedia. Coba lagi." | Retry setelah beberapa detik |
| Error inferensi internal | 500 | "Terjadi kesalahan saat memproses gambar." | Log error, return generic message |
| Request timeout | 504 | "Waktu pemrosesan habis." | Client retry |

### 2.9 Testing Strategy

#### Unit Testing

```python
# Test preprocessing
def test_preprocess_output_shape():
    """Pastikan output shape selalu (1, 224, 224, 3)"""

def test_preprocess_pixel_range():
    """Pastikan nilai pixel dalam [0.0, 1.0] setelah normalisasi"""

def test_preprocess_rgb_conversion():
    """Pastikan gambar grayscale/RGBA dikonversi ke RGB"""

# Test inference parsing
def test_parse_output_healthy():
    """raw_score=0.8 → label='healthy', confidence=80.0"""

def test_parse_output_diseased():
    """raw_score=0.2 → label='diseased', confidence=80.0"""

def test_parse_output_boundary():
    """raw_score=0.5 → label='healthy', confidence=50.0"""
```

#### Property-Based Testing

```python
# Menggunakan Hypothesis
from hypothesis import given, strategies as st

@given(st.floats(min_value=0.0, max_value=1.0))
def test_confidence_always_in_range(raw_score):
    """Untuk semua raw_score ∈ [0,1], confidence ∈ [50, 100]"""
    label, confidence = parse_output(raw_score)
    assert 50.0 <= confidence <= 100.0

@given(st.floats(min_value=0.5, max_value=1.0))
def test_high_score_always_healthy(raw_score):
    """Untuk semua raw_score >= 0.5, label selalu 'healthy'"""
    label, _ = parse_output(raw_score)
    assert label == "healthy"

@given(st.floats(min_value=0.0, max_value=0.4999))
def test_low_score_always_diseased(raw_score):
    """Untuk semua raw_score < 0.5, label selalu 'diseased'"""
    label, _ = parse_output(raw_score)
    assert label == "diseased"
```

#### Integration Testing

```python
# Test endpoint /predict dengan gambar nyata
def test_predict_with_diseased_image():
    """Gambar dari dataset/test/diseased/ harus return label='diseased'"""

def test_predict_with_healthy_image():
    """Gambar dari dataset/test/healthy/ harus return label='healthy'"""

def test_predict_invalid_file_returns_400():
    """Upload file PDF harus return HTTP 400"""
```

### 2.10 Performance Considerations

- **Model Loading**: Load model sekali saat startup FastAPI (`@app.on_event("startup")`), bukan per-request
- **Image Size Limit**: Batasi upload 10MB untuk mencegah memory spike
- **Inference Time Target**: < 500ms per gambar pada CPU, < 100ms pada GPU
- **Concurrent Requests**: Gunakan `async` FastAPI dengan thread pool untuk `model.predict()` (blocking call)
- **Model Optimization**: Pertimbangkan konversi ke TensorFlow Lite untuk deployment mobile atau edge

```python
# Contoh: jalankan blocking predict di thread pool
import asyncio
from concurrent.futures import ThreadPoolExecutor

executor = ThreadPoolExecutor(max_workers=4)

async def predict_async(image_tensor):
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(executor, model.predict, image_tensor)
    return result
```

### 2.11 Security Considerations

- **File Validation**: Validasi content-type DAN magic bytes (bukan hanya ekstensi) untuk mencegah file spoofing
- **File Size Limit**: Enforce di level FastAPI middleware, bukan hanya aplikasi
- **Temporary Files**: Jangan simpan gambar user ke disk permanen; proses in-memory
- **CORS**: Batasi `allow_origins` ke domain frontend yang diketahui (sudah ada di `app.py`)
- **Rate Limiting**: Tambahkan rate limiting (misal: 60 request/menit per IP) untuk mencegah abuse
- **Input Sanitization**: Sanitasi `filename` sebelum dimasukkan ke response (hindari path traversal)

### 2.12 Dependencies

#### Backend (Python)

```
fastapi>=0.104.0
uvicorn[standard]>=0.24.0
tensorflow>=2.13.0
Pillow>=10.0.0
numpy>=1.24.0
python-multipart>=0.0.6
pydantic>=2.0.0
hypothesis>=6.0.0  # untuk property-based testing
pytest>=7.0.0
httpx>=0.25.0      # untuk integration testing
```

#### Frontend (Node.js)

```
next>=14.0.0
react>=18.0.0
typescript>=5.0.0
tailwindcss>=3.0.0
```
