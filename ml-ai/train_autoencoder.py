"""
Script training Autoencoder untuk OOD (Out-of-Domain) Detection.

Autoencoder dilatih HANYA pada gambar daun tomat (healthy + diseased).
Saat inferensi, gambar yang bukan daun tomat akan direkonstruksi dengan buruk
(reconstruction error tinggi) dan ditolak sebagai OOD.

Cara pakai:
    python train_autoencoder.py

Output:
    model/ood_autoencoder.keras  — model autoencoder tersimpan
    model/ood_threshold.npy      — nilai threshold rekonstruksi error
"""

import os
import numpy as np
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers
from PIL import Image

# ── Konfigurasi ──────────────────────────────────────────────────────────────

IMG_SIZE = 64          # Autoencoder pakai resolusi lebih kecil (cukup untuk tekstur)
BATCH_SIZE = 32
EPOCHS = 50
LATENT_DIM = 128       # Dimensi bottleneck

TRAIN_DIRS = [
    "dataset/train/healthy",
    "dataset/train/diseased",
]
VAL_DIRS = [
    "dataset/validation/healthy",
    "dataset/validation/diseased",
]

MODEL_SAVE_PATH = "model/ood_autoencoder.keras"
THRESHOLD_SAVE_PATH = "model/ood_threshold.npy"

# Persentil dari distribusi error pada data training untuk menentukan threshold.
# Nilai 95 artinya: 95% gambar daun tomat lolos, 5% dianggap outlier.
THRESHOLD_PERCENTILE = 95


# ── Fungsi bantu ─────────────────────────────────────────────────────────────

def load_images_from_dirs(dirs: list[str]) -> np.ndarray:
    """
    Muat semua gambar dari daftar direktori, resize ke IMG_SIZE x IMG_SIZE,
    dan normalisasi ke [0, 1].
    """
    images = []
    for d in dirs:
        if not os.path.exists(d):
            print(f"[PERINGATAN] Direktori tidak ditemukan: {d}")
            continue
        for fname in os.listdir(d):
            if not fname.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                continue
            fpath = os.path.join(d, fname)
            try:
                img = Image.open(fpath).convert("RGB").resize((IMG_SIZE, IMG_SIZE))
                images.append(np.array(img, dtype=np.float32) / 255.0)
            except Exception as e:
                print(f"[PERINGATAN] Gagal memuat {fpath}: {e}")
    return np.array(images)


# ── Arsitektur Autoencoder ────────────────────────────────────────────────────

def build_autoencoder(img_size: int = IMG_SIZE, latent_dim: int = LATENT_DIM):
    """
    Convolutional Autoencoder sederhana.

    Encoder: kompres gambar ke vektor laten berdimensi kecil.
    Decoder: rekonstruksi gambar dari vektor laten.

    Gambar daun tomat → error rekonstruksi rendah (model sudah belajar polanya)
    Gambar asing      → error rekonstruksi tinggi (model tidak mengenali polanya)
    """
    # ── Encoder ──
    encoder_input = keras.Input(shape=(img_size, img_size, 3), name="encoder_input")

    x = layers.Conv2D(32, 3, activation="relu", padding="same")(encoder_input)
    x = layers.MaxPooling2D(2, padding="same")(x)          # 32x32

    x = layers.Conv2D(64, 3, activation="relu", padding="same")(x)
    x = layers.MaxPooling2D(2, padding="same")(x)          # 16x16

    x = layers.Conv2D(128, 3, activation="relu", padding="same")(x)
    x = layers.MaxPooling2D(2, padding="same")(x)          # 8x8

    x = layers.Flatten()(x)
    latent = layers.Dense(latent_dim, name="latent")(x)

    encoder = keras.Model(encoder_input, latent, name="encoder")

    # ── Decoder ──
    decoder_input = keras.Input(shape=(latent_dim,), name="decoder_input")

    x = layers.Dense(8 * 8 * 128, activation="relu")(decoder_input)
    x = layers.Reshape((8, 8, 128))(x)

    x = layers.Conv2DTranspose(128, 3, activation="relu", padding="same")(x)
    x = layers.UpSampling2D(2)(x)                          # 16x16

    x = layers.Conv2DTranspose(64, 3, activation="relu", padding="same")(x)
    x = layers.UpSampling2D(2)(x)                          # 32x32

    x = layers.Conv2DTranspose(32, 3, activation="relu", padding="same")(x)
    x = layers.UpSampling2D(2)(x)                          # 64x64

    decoder_output = layers.Conv2DTranspose(3, 3, activation="sigmoid", padding="same")(x)

    decoder = keras.Model(decoder_input, decoder_output, name="decoder")

    # ── Autoencoder (encoder + decoder) ──
    autoencoder_input = keras.Input(shape=(img_size, img_size, 3), name="input")
    encoded = encoder(autoencoder_input)
    decoded = decoder(encoded)
    autoencoder = keras.Model(autoencoder_input, decoded, name="autoencoder")

    return autoencoder


def compute_reconstruction_errors(model, images: np.ndarray) -> np.ndarray:
    """
    Hitung Mean Squared Error (MSE) antara gambar asli dan rekonstruksinya
    untuk setiap gambar dalam batch.

    Returns:
        Array 1D berisi nilai MSE per gambar.
    """
    reconstructed = model.predict(images, batch_size=BATCH_SIZE, verbose=0)
    # MSE per gambar: rata-rata error di semua pixel dan channel
    errors = np.mean((images - reconstructed) ** 2, axis=(1, 2, 3))
    return errors


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("Training Autoencoder untuk OOD Detection")
    print("=" * 60)

    # Muat dataset
    print("\n[1/4] Memuat dataset training...")
    train_images = load_images_from_dirs(TRAIN_DIRS)
    print(f"      Jumlah gambar training: {len(train_images)}")

    print("[1/4] Memuat dataset validasi...")
    val_images = load_images_from_dirs(VAL_DIRS)
    print(f"      Jumlah gambar validasi: {len(val_images)}")

    if len(train_images) == 0:
        raise RuntimeError("Tidak ada gambar training ditemukan. Periksa path dataset.")

    # Bangun model
    print("\n[2/4] Membangun arsitektur autoencoder...")
    autoencoder = build_autoencoder()
    autoencoder.compile(optimizer="adam", loss="mse")
    autoencoder.summary()

    # Training
    print("\n[3/4] Melatih autoencoder...")
    callbacks = [
        keras.callbacks.EarlyStopping(
            monitor="val_loss",
            patience=7,
            restore_best_weights=True,
            verbose=1,
        ),
        keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss",
            factor=0.5,
            patience=3,
            verbose=1,
        ),
    ]

    autoencoder.fit(
        train_images,
        train_images,          # Target = input (rekonstruksi diri sendiri)
        epochs=EPOCHS,
        batch_size=BATCH_SIZE,
        validation_data=(val_images, val_images),
        callbacks=callbacks,
        verbose=1,
    )

    # Hitung threshold dari distribusi error pada data training
    print("\n[4/4] Menghitung threshold OOD...")
    train_errors = compute_reconstruction_errors(autoencoder, train_images)

    print(f"      Error min  : {train_errors.min():.6f}")
    print(f"      Error mean : {train_errors.mean():.6f}")
    print(f"      Error max  : {train_errors.max():.6f}")

    threshold = float(np.percentile(train_errors, THRESHOLD_PERCENTILE))
    print(f"      Threshold (persentil {THRESHOLD_PERCENTILE}%): {threshold:.6f}")
    print(f"      Artinya: gambar dengan error > {threshold:.6f} dianggap bukan daun tomat")

    # Simpan model dan threshold
    os.makedirs("model", exist_ok=True)
    autoencoder.save(MODEL_SAVE_PATH)
    np.save(THRESHOLD_SAVE_PATH, np.array(threshold))

    print(f"\n✅ Model tersimpan di: {MODEL_SAVE_PATH}")
    print(f"✅ Threshold tersimpan di: {THRESHOLD_SAVE_PATH}")

    # Evaluasi cepat pada data validasi
    if len(val_images) > 0:
        val_errors = compute_reconstruction_errors(autoencoder, val_images)
        val_pass_rate = np.mean(val_errors <= threshold) * 100
        print(f"\n📊 Evaluasi pada data validasi:")
        print(f"   Error mean validasi : {val_errors.mean():.6f}")
        print(f"   Pass rate (daun tomat lolos threshold): {val_pass_rate:.1f}%")
        print(f"   (Idealnya > 90% — jika terlalu rendah, naikkan THRESHOLD_PERCENTILE)")

    print("\nSelesai! Jalankan ulang app.py untuk menggunakan OOD detector baru.")


if __name__ == "__main__":
    main()
