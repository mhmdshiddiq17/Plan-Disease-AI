import { NextRequest, NextResponse } from "next/server";

// Tipe response dari ML backend
export interface PredictResponse {
  filename: string;
  is_valid_input: boolean;
  // Jenis tanaman
  plant_type: "tomato" | "rice" | null;
  plant_type_label: string | null;
  plant_type_confidence?: number;
  // Hasil klasifikasi
  label: string | null;
  label_display: string | null;
  disease_name: string | null;
  confidence: number | null;
  raw_score: number | Record<string, number> | null;
  description: string;
  green_ratio?: number;
}

export async function POST(request: NextRequest) {
  // Ambil URL ML backend dari environment variable
  const apiUrl = process.env.ML_API_URL;

  if (!apiUrl) {
    return NextResponse.json(
      { error: "ML_API_URL tidak dikonfigurasi di environment." },
      { status: 500 }
    );
  }

  // Ambil form data dari request frontend
  const formData = await request.formData();
  const file = formData.get("file");

  if (!file || !(file instanceof Blob)) {
    return NextResponse.json(
      { error: "File gambar tidak ditemukan dalam request." },
      { status: 400 }
    );
  }

  // Validasi tipe file di sisi server
  const allowedTypes = ["image/jpeg", "image/png", "image/webp"];
  if (!allowedTypes.includes(file.type)) {
    return NextResponse.json(
      {
        error: `Format tidak didukung: ${file.type}. Gunakan JPEG, PNG, atau WEBP.`,
      },
      { status: 400 }
    );
  }

  // Validasi ukuran file (maks 10MB)
  const maxSizeBytes = 10 * 1024 * 1024;
  if (file.size > maxSizeBytes) {
    return NextResponse.json(
      { error: "Ukuran file melebihi batas 10MB." },
      { status: 400 }
    );
  }

  // Teruskan file ke ML backend
  const mlFormData = new FormData();
  mlFormData.append("file", file);

  try {
    const mlResponse = await fetch(`${apiUrl}/predict`, {
      method: "POST",
      body: mlFormData,
    });

    const result = await mlResponse.json();

    if (!mlResponse.ok && mlResponse.status !== 422) {
      return NextResponse.json(
        { error: `ML backend error: ${JSON.stringify(result)}` },
        { status: mlResponse.status }
      );
    }

    // Teruskan response ML (termasuk 422 untuk OOD) ke frontend
    return NextResponse.json(result, { status: mlResponse.status });
  } catch (err) {
    console.error("Gagal menghubungi ML backend:", err);
    return NextResponse.json(
      {
        error:
          "Tidak dapat terhubung ke ML backend. Pastikan server Python sudah berjalan.",
      },
      { status: 503 }
    );
  }
}
