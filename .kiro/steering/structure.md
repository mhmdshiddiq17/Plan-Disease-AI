# Project Structure

The project is split into two independent sub-projects: the ML/AI backend and the web frontend. Each has its own dependencies and is run separately.

```
plant-disease-ai/
├── ml-ai/                        # Python ML backend
│   ├── .venv/                    # Python virtual environment (not committed)
│   ├── dataset/                  # Training data (not committed)
│   │   ├── train/
│   │   │   ├── healthy/
│   │   │   └── diseased/
│   │   ├── validation/
│   │   │   ├── healthy/
│   │   │   └── diseased/
│   │   └── test/
│   │       ├── healthy/
│   │       └── diseased/
│   ├── model/                    # Saved Keras models
│   │   ├── plant_binary_model.keras   # Primary model used by the API
│   │   └── plant_disease_model.keras  # Alternative/experimental model
│   ├── app.py                    # FastAPI server — main entry point for the API
│   ├── train.py                  # Model training script
│   ├── predict.py                # CLI inference script (standalone, for testing)
│   ├── prepare_dataset.py        # Dataset preparation from raw PlantVillage data
│   └── requirements.txt          # Python dependencies
│
├── web/                          # Next.js frontend
│   ├── public/                   # Static assets
│   ├── src/
│   │   └── app/                  # Next.js App Router pages and layouts
│   │       ├── layout.tsx        # Root layout (fonts, metadata, body wrapper)
│   │       ├── page.tsx          # Home page
│   │       └── globals.css       # Global styles (Tailwind base)
│   ├── next.config.ts            # Next.js configuration
│   ├── tsconfig.json             # TypeScript configuration
│   ├── postcss.config.mjs        # PostCSS / Tailwind config
│   ├── eslint.config.mjs         # ESLint configuration
│   └── package.json              # Node dependencies and scripts
│
└── .kiro/
    ├── specs/                    # Kiro spec documents per feature
    └── steering/                 # AI assistant guidance files (this folder)
```

## Key Conventions

- **Backend and frontend are fully decoupled** — they communicate only via HTTP. Never import Python code into the frontend or vice versa.
- **All new frontend pages and components** go under `web/src/app/` following Next.js App Router conventions. Use the `@/` alias for imports (e.g., `@/components/...`).
- **New reusable UI components** should live in `web/src/app/components/` (create this folder when needed).
- **The API base URL** for the backend is `http://localhost:8000` in development. Avoid hardcoding it — use an environment variable (`NEXT_PUBLIC_API_URL`) when making fetch calls from the frontend.
- **Model files** are large and should not be committed to git. The active model loaded by `app.py` is `model/plant_binary_model.keras`.
- **Dataset files** are not committed. Raw data comes from PlantVillage; `prepare_dataset.py` processes it into `ml-ai/dataset/`.
- **Python scripts** in `ml-ai/` are run from within the `ml-ai/` directory so relative paths (e.g., `model/`, `dataset/`) resolve correctly.
