# Tech Stack

## ML/AI Backend (`ml-ai/`)

- **Language**: Python 3
- **Framework**: FastAPI
- **ML Library**: TensorFlow / Keras
- **Model Architecture**: MobileNetV2 (transfer learning, frozen base + custom head)
- **Image Processing**: Pillow (PIL), NumPy
- **Model Format**: `.keras` (saved in `ml-ai/model/`)
- **Virtual Environment**: `.venv/` inside `ml-ai/`

### Model Details
- **Tomato Disease Classifier** (`model/plant_binary_model.keras`): Input 224×224 RGB, sigmoid output — `>= 0.5` = healthy, `< 0.5` = diseased. Preprocessing baked into graph.
- **Plant Type Classifier** (`model/plant_classifier.keras`): Input 224×224 RGB, sigmoid output — `< 0.5` = tomato, `>= 0.5` = rice.
- **Rice Disease Classifier** (`model/rice_disease_model.keras`): Input 224×224 RGB, softmax 3-class — bacterial_leaf_blight, brown_spot, leaf_smut.
- Class order is fixed per model — do NOT change without retraining.

## Web Frontend (`web/`)

- **Framework**: Next.js 16 (App Router)
- **Language**: TypeScript (strict mode)
- **Styling**: Tailwind CSS v4
- **Runtime**: React 19
- **Path alias**: `@/` maps to `src/`

## API Communication

- The FastAPI backend exposes a `POST /predict` endpoint that accepts a multipart file upload
- CORS is configured to allow `http://localhost:3000` in development
- For production, update `allow_origins` in `ml-ai/app.py`

---

## Common Commands

### ML/AI Backend

```bash
# Activate virtual environment
source ml-ai/.venv/bin/activate

# Run the FastAPI server (from ml-ai/ directory)
uvicorn app:app --reload

# Train the model (from ml-ai/ directory)
python train.py

# Train plant type classifier — tomat vs padi (from ml-ai/ directory)
python train_plant_classifier.py

# Train rice disease classifier (from ml-ai/ directory)
python train_rice_disease.py

# Prepare rice dataset from Kaggle (from ml-ai/ directory)
python prepare_rice_dataset.py

# Run a single prediction from CLI (from ml-ai/ directory)
python predict.py path/to/image.jpg

# Prepare dataset from raw PlantVillage folder (from ml-ai/ directory)
python prepare_dataset.py
```

### Web Frontend

```bash
# Install dependencies (from web/ directory)
npm install

# Start development server (from web/ directory)
npm run dev

# Build for production (from web/ directory)
npm run build

# Run linter (from web/ directory)
npm run lint
```
