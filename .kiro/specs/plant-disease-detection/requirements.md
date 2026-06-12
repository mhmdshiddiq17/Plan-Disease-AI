# Requirements Document

## Introduction

Fitur Plant Disease Detection adalah sistem berbasis AI yang memungkinkan pengguna mengunggah atau mengambil foto daun tanaman, lalu mendapatkan hasil klasifikasi binary (healthy vs diseased) beserta confidence score dan rekomendasi penanganan. Sistem terdiri dari frontend Next.js yang menangani UI, upload gambar, dan kamera WebRTC, serta backend FastAPI yang mengorkestrasi preprocessing gambar, inferensi model MobileNetV2, dan pengambilan rekomendasi dari knowledge base.

## Glossary

- **System**: Keseluruhan aplikasi Plant Disease Detection (frontend + backend)
- **Frontend**: Aplikasi web Next.js yang berjalan di browser pengguna
- **Backend**: Server FastAPI yang menjalankan inferensi model dan menyajikan API
- **Model**: Model deep learning MobileNetV2 yang telah dilatih untuk klasifikasi binary (diseased vs healthy)
- **ImageUpload**: Komponen frontend untuk mengunggah gambar via drag-drop atau file picker
- **CameraCapture**: Komponen frontend untuk mengambil gambar via kamera device menggunakan WebRTC
- **ImagePreprocessor**: Komponen backend yang mengubah bytes gambar menjadi tensor siap inferensi
- **InferenceEngine**: Komponen backend yang menjalankan `model.predict()` dan mem-parsing hasilnya
- **RecommendationEngine**: Komponen backend yang mengambil rekomendasi penanganan dari knowledge base
- **PredictionResult**: Komponen frontend yang menampilkan hasil prediksi dan confidence bar
- **RecommendationPanel**: Komponen frontend yang menampilkan rekomendasi penanganan
- **Validator**: Komponen validasi input (client-side dan server-side)
- **KnowledgeBase**: Basis data penyakit tanaman dalam format JSON yang berisi informasi penanganan
- **raw_score**: Nilai output sigmoid model dalam range [0.0, 1.0]
- **confidence**: Persentase keyakinan prediksi dalam range [50.0, 100.0]
- **label**: Hasil klasifikasi, bernilai `"healthy"` atau `"diseased"`

---

## Requirements

### Requirement 1: Upload Gambar via File

**User Story:** Sebagai pengguna, saya ingin mengunggah foto daun tanaman dari perangkat saya, sehingga saya dapat mendapatkan hasil deteksi penyakit tanpa harus menggunakan kamera secara langsung.

#### Acceptance Criteria

1. WHEN pengguna menyeret file gambar ke area drop zone, THE ImageUpload SHALL menerima file tersebut dan menampilkan preview gambar
2. WHEN pengguna mengklik area upload, THE ImageUpload SHALL membuka dialog file picker sistem operasi
3. WHEN pengguna memilih file dengan format JPEG, PNG, atau WEBP, THE ImageUpload SHALL menerima file tersebut dan menampilkan preview gambar
4. WHEN pengguna memilih file dengan format selain JPEG, PNG, atau WEBP, THE Validator SHALL menolak file tersebut dan menampilkan pesan error yang menyebutkan format yang didukung
5. WHEN pengguna memilih file dengan ukuran lebih dari 10MB, THE Validator SHALL menolak file tersebut dan menampilkan pesan error yang menyebutkan batas ukuran maksimum
6. WHEN file gambar valid telah dipilih, THE ImageUpload SHALL menampilkan nama file dan ukuran file kepada pengguna

---

### Requirement 2: Capture Gambar via Kamera

**User Story:** Sebagai pengguna, saya ingin mengambil foto daun tanaman langsung dari kamera perangkat saya, sehingga saya dapat mendapatkan hasil deteksi secara real-time tanpa perlu menyimpan foto terlebih dahulu.

#### Acceptance Criteria

1. WHEN pengguna mengaktifkan fitur kamera, THE CameraCapture SHALL meminta izin akses kamera kepada browser
2. WHEN izin kamera diberikan, THE CameraCapture SHALL menampilkan live preview video dari kamera device
3. WHEN pengguna menekan tombol capture, THE CameraCapture SHALL mengambil snapshot frame saat itu dan mengonversinya menjadi File object (JPEG) yang siap dikirim ke API
4. IF izin kamera ditolak oleh pengguna, THEN THE CameraCapture SHALL menampilkan pesan informatif dan menawarkan opsi upload file sebagai alternatif
5. IF browser tidak mendukung WebRTC, THEN THE CameraCapture SHALL menyembunyikan fitur kamera dan menampilkan hanya opsi upload file

---

### Requirement 3: Klasifikasi Penyakit Tanaman

**User Story:** Sebagai pengguna, saya ingin mengetahui apakah tanaman saya sehat atau sakit beserta tingkat keyakinannya, sehingga saya dapat mengambil tindakan yang tepat.

#### Acceptance Criteria

1. WHEN gambar valid diterima oleh Backend, THE InferenceEngine SHALL menjalankan inferensi dan mengembalikan `raw_score` dalam range [0.0, 1.0]
2. WHEN `raw_score` lebih besar atau sama dengan 0.5, THE InferenceEngine SHALL menetapkan `label` sebagai `"healthy"` dan menghitung `confidence` sebagai `raw_score * 100`
3. WHEN `raw_score` kurang dari 0.5, THE InferenceEngine SHALL menetapkan `label` sebagai `"diseased"` dan menghitung `confidence` sebagai `(1 - raw_score) * 100`
4. THE InferenceEngine SHALL selalu menghasilkan `confidence` dalam range [50.0, 100.0]
5. THE InferenceEngine SHALL selalu menghasilkan `label` bernilai `"healthy"` atau `"diseased"`, tidak pernah nilai lain
6. THE Backend SHALL mengembalikan `processing_time_ms` yang mencatat durasi inferensi dalam milidetik

---

### Requirement 4: Preprocessing Gambar

**User Story:** Sebagai sistem, saya ingin memastikan setiap gambar diproses secara konsisten sebelum inferensi, sehingga model mendapatkan input yang sesuai dengan spesifikasi training.

#### Acceptance Criteria

1. WHEN gambar valid diterima, THE ImagePreprocessor SHALL mengonversi gambar ke format RGB (3 channel)
2. WHEN gambar valid diterima, THE ImagePreprocessor SHALL meresize gambar ke dimensi 224×224 piksel menggunakan algoritma LANCZOS
3. WHEN gambar valid diterima, THE ImagePreprocessor SHALL menghasilkan tensor dengan shape `(1, 224, 224, 3)` dan dtype `float32`
4. WHEN gambar valid diterima, THE ImagePreprocessor SHALL menormalisasi nilai piksel ke range [0.0, 1.0] dengan membagi nilai piksel dengan 255.0
5. THE ImagePreprocessor SHALL memproses gambar sepenuhnya di memori tanpa menyimpan file ke disk

---

### Requirement 5: Tampilan Hasil Prediksi

**User Story:** Sebagai pengguna, saya ingin melihat hasil prediksi dengan visualisasi yang jelas, sehingga saya dapat memahami kondisi tanaman saya dengan mudah.

#### Acceptance Criteria

1. WHEN hasil prediksi diterima dari Backend, THE PredictionResult SHALL menampilkan `label` hasil klasifikasi (`"Sehat"` atau `"Terdeteksi Penyakit"`)
2. WHEN hasil prediksi diterima dari Backend, THE PredictionResult SHALL menampilkan confidence bar dengan lebar yang proporsional terhadap nilai `confidence` (0–100%)
3. WHEN hasil prediksi diterima dari Backend, THE PredictionResult SHALL menampilkan nilai `confidence` sebagai persentase dengan dua desimal
4. WHEN label adalah `"healthy"`, THE PredictionResult SHALL menampilkan indikator visual berwarna hijau
5. WHEN label adalah `"diseased"`, THE PredictionResult SHALL menampilkan indikator visual berwarna merah atau oranye
6. WHILE prediksi sedang diproses, THE Frontend SHALL menampilkan loading indicator kepada pengguna

---

### Requirement 6: Rekomendasi Penanganan

**User Story:** Sebagai pengguna, saya ingin mendapatkan rekomendasi penanganan berdasarkan hasil deteksi, sehingga saya tahu langkah konkret yang harus diambil.

#### Acceptance Criteria

1. WHEN `label` adalah `"healthy"`, THE RecommendationEngine SHALL mengembalikan `Recommendation` dengan `severity` bernilai `"none"` dan `treatment` berupa list kosong
2. WHEN `label` adalah `"diseased"`, THE RecommendationEngine SHALL mengembalikan `Recommendation` dengan `treatment` berisi minimal satu langkah penanganan
3. WHEN `label` adalah `"diseased"`, THE RecommendationEngine SHALL mengembalikan `Recommendation` dengan `prevention` berisi minimal satu langkah pencegahan
4. WHEN hasil prediksi diterima, THE RecommendationPanel SHALL menampilkan semua langkah `treatment` dan `prevention` dari `Recommendation`
5. WHEN `label` adalah `"healthy"`, THE RecommendationPanel SHALL menampilkan pesan konfirmasi bahwa tanaman dalam kondisi baik

---

### Requirement 7: Validasi Input

**User Story:** Sebagai sistem, saya ingin memvalidasi semua input gambar di sisi client dan server, sehingga hanya gambar yang valid yang diproses oleh model.

#### Acceptance Criteria

1. WHEN file dikirim ke `POST /predict` dengan `content_type` selain `image/jpeg`, `image/png`, atau `image/webp`, THEN THE Backend SHALL mengembalikan HTTP 400 dengan pesan yang menyebutkan format yang didukung
2. WHEN file dikirim ke `POST /predict` dengan ukuran lebih dari 10MB, THEN THE Backend SHALL mengembalikan HTTP 400 dengan pesan yang menyebutkan batas ukuran maksimum
3. WHEN file dikirim ke `POST /predict` yang tidak dapat dibaca sebagai gambar valid, THEN THE Backend SHALL mengembalikan HTTP 400 dengan pesan yang menjelaskan bahwa file tidak dapat diproses
4. THE Validator SHALL memvalidasi format file di sisi client sebelum mengirim request ke Backend
5. THE Validator SHALL memvalidasi ukuran file di sisi client sebelum mengirim request ke Backend

---

### Requirement 8: Error Handling

**User Story:** Sebagai pengguna, saya ingin mendapatkan pesan error yang informatif ketika terjadi masalah, sehingga saya tahu apa yang salah dan apa yang harus dilakukan.

#### Acceptance Criteria

1. IF model belum ter-load saat request diterima, THEN THE Backend SHALL mengembalikan HTTP 503 dengan pesan yang menginstruksikan pengguna untuk mencoba lagi
2. IF terjadi error internal saat inferensi, THEN THE Backend SHALL mengembalikan HTTP 500 dengan pesan generik dan mencatat detail error ke log
3. IF request melebihi batas waktu pemrosesan, THEN THE Backend SHALL mengembalikan HTTP 504
4. WHEN Frontend menerima response error dari Backend, THE Frontend SHALL menampilkan pesan error yang dapat dipahami pengguna (bukan kode teknis)
5. WHEN terjadi error jaringan saat mengirim request, THE Frontend SHALL menampilkan pesan error koneksi dan menawarkan opsi untuk mencoba lagi

---

### Requirement 9: API Endpoints

**User Story:** Sebagai developer, saya ingin Backend menyediakan API endpoints yang terdokumentasi dengan baik, sehingga Frontend dapat berkomunikasi dengan Backend secara konsisten.

#### Acceptance Criteria

1. THE Backend SHALL menyediakan endpoint `POST /predict` yang menerima `multipart/form-data` dengan field `file` berisi gambar
2. WHEN `POST /predict` berhasil, THE Backend SHALL mengembalikan JSON dengan field: `filename`, `label`, `confidence`, `raw_score`, `description`, `recommendation`, dan `processing_time_ms`
3. THE Backend SHALL menyediakan endpoint `GET /diseases` yang mengembalikan daftar penyakit yang dikenali beserta metadata (`id`, `name`, `symptoms`, `treatment`, `prevention`)
4. THE Backend SHALL menyediakan endpoint `GET /health` yang mengembalikan status server dan status model (`model_loaded`, `uptime_seconds`)
5. THE Backend SHALL menyediakan endpoint `GET /model/info` yang mengembalikan informasi model aktif (`model_name`, `version`, `architecture`, `input_shape`, `classes`)
6. THE Backend SHALL mengizinkan CORS request dari `http://localhost:3000` untuk semua endpoint

---

### Requirement 10: Performa dan Keandalan

**User Story:** Sebagai pengguna, saya ingin hasil prediksi diberikan dengan cepat dan sistem berjalan dengan andal, sehingga pengalaman penggunaan terasa responsif.

#### Acceptance Criteria

1. THE Backend SHALL memuat model ke memori satu kali saat startup, bukan per-request
2. WHEN model ter-load, THE InferenceEngine SHALL menyelesaikan inferensi dalam waktu kurang dari 500ms pada CPU
3. THE Backend SHALL memproses gambar sepenuhnya di memori (in-memory) tanpa menyimpan file sementara ke disk
4. WHERE multiple concurrent requests diterima, THE Backend SHALL memproses setiap request secara asinkron menggunakan thread pool untuk operasi blocking `model.predict()`
