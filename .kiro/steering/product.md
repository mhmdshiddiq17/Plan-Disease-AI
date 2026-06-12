# Product Overview

Plant Disease AI is a web-based tool that lets users upload a plant leaf photo and instantly find out whether the plant is healthy or diseased.

## Core Functionality

- User uploads a leaf image via the web UI
- The image is validated to ensure it contains a tomato leaf (not an unrelated object)
- The image is sent to a Python ML backend for inference
- The backend returns a binary classification: **healthy** or **diseased**, along with a confidence score
- Results are displayed to the user in the browser

## Target Users

Farmers, gardeners, and agricultural workers who need a quick, accessible way to assess plant health without specialized knowledge.

## Current Scope

- **Tomato**: Binary classification (healthy vs. diseased) — multi-class disease identification not yet implemented
- **Rice**: Multi-class disease classification (Bacterial Leaf Blight, Brown Spot, Leaf Smut)
- Currently uses a two-stage pipeline: plant type detection → disease classification
- Tomato model trained on PlantVillage dataset; Rice model trained on vbookshelf/rice-leaf-diseases (Kaggle)
- All models use MobileNetV2 transfer learning

## Out-of-Domain (OOD) Detection

The system must reject images that are not tomato leaves (e.g., furniture, animals, random objects) before returning a disease classification result. This prevents misleading results when users upload irrelevant images.

### Why Confidence Threshold Does NOT Work

MobileNetV2 (pre-trained on ImageNet) has strong feature representations for all kinds of images. An out-of-domain image like a math formula or a chair can still produce high confidence (e.g., 80%+) because the backbone extracts meaningful features regardless of domain. Confidence threshold is therefore unreliable for OOD detection in this setup.

### Approach: Autoencoder Reconstruction Error

A **Convolutional Autoencoder** is trained exclusively on tomato leaf images (healthy + diseased). The autoencoder learns to compress and reconstruct tomato leaf patterns. When given an out-of-domain image, it cannot reconstruct it well — the reconstruction error (MSE) is high.

```
Tomato leaf  → Autoencoder → good reconstruction  → low MSE  → VALID
Chair/formula → Autoencoder → poor reconstruction → high MSE → REJECTED
```

**Key properties:**
- Requires **no negative-class dataset** — only the existing tomato leaf dataset is used
- The OOD threshold is computed automatically as the 95th percentile of reconstruction errors on the training set
- Operates at 64×64 resolution (fast, low memory)

### Two-Stage Inference Pipeline

```
Input Image
     │
     ▼
┌─────────────────────────────┐
│  Stage 1: OOD Validator     │  ood_autoencoder.keras
│  MSE > threshold? → REJECT  │  threshold from ood_threshold.npy
└─────────────────────────────┘
     │ passes
     ▼
┌─────────────────────────────┐
│  Stage 2: Disease Classifier│  plant_binary_model.keras
│  healthy vs diseased        │
└─────────────────────────────┘
```

### Training the OOD Autoencoder

Run once before starting the API server:
```bash
cd ml-ai
python train_autoencoder.py
```

This produces:
- `model/ood_autoencoder.keras` — the trained autoencoder
- `model/ood_threshold.npy` — the MSE threshold value

If these files are absent, the API skips OOD validation and processes all images (fallback mode).

### API Behavior

When a non-tomato-leaf image is uploaded:
```json
{
  "filename": "chair.jpg",
  "is_valid_input": false,
  "label": null,
  "confidence": null,
  "raw_score": null,
  "reconstruction_error": 0.042381,
  "description": "Gambar tidak dikenali sebagai daun tomat. Silakan upload foto daun tomat yang jelas."
}
```
HTTP status: **422 Unprocessable Entity**

When a valid tomato leaf image is uploaded, `is_valid_input: true` is added to the existing response format.

## Language Note

The codebase contains Indonesian-language comments (Bahasa Indonesia). This is intentional — preserve existing comments in Indonesian and write new comments in the same language unless the user specifies otherwise.
