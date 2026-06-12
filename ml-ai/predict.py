import sys
import numpy as np
import tensorflow as tf
from PIL import Image

IMG_SIZE = 224
MODEL_PATH = "model/plant_binary_model.keras"

CLASS_NAMES = ["diseased", "healthy"]


def load_image(image_path):
    image = Image.open(image_path).convert("RGB")
    image = image.resize((IMG_SIZE, IMG_SIZE))

    image_array = np.array(image)
    image_array = np.expand_dims(image_array, axis=0)

    return image_array


def predict(image_path):
    model = tf.keras.models.load_model(MODEL_PATH)

    image_array = load_image(image_path)

    # Jangan preprocess_input lagi di sini,
    # karena preprocessing sudah ada di dalam model.
    prediction = model.predict(image_array)[0][0]

    if prediction >= 0.5:
        label = "healthy"
        confidence = prediction
    else:
        label = "diseased"
        confidence = 1 - prediction

    print("Hasil Prediksi")
    print("==============")
    print("Label      :", label)
    print("Confidence :", round(float(confidence) * 100, 2), "%")
    print("Raw score  :", float(prediction))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Cara pakai:")
        print("python predict.py path/ke/gambar.jpg")
        sys.exit(1)

    image_path = sys.argv[1]
    predict(image_path)