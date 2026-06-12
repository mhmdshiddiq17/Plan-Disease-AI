import { NextRequest, NextResponse } from "next/server";

type CarePlanRequest = {
  plant_type: string | null;
  plant_type_label?: string | null;
  label: string | null;
  label_display?: string | null;
  disease_name?: string | null;
  confidence?: number | null;
  description?: string;
};

type SumopodResponse = {
  choices?: Array<{
    message?: {
      content?: string | null;
    };
  }>;
  error?: {
    message?: string;
  };
};

const SUMOPOD_BASE_URL = process.env.SUMOPOD_BASE_URL ?? "https://ai.sumopod.com/v1";
const SUMOPOD_MODEL = process.env.SUMOPOD_MODEL ?? "gpt-4o-mini";

function buildPrompt(payload: CarePlanRequest) {
  const plantLabel = payload.plant_type_label ?? payload.plant_type ?? "Tanaman";
  const diseaseName = payload.disease_name ?? payload.label_display ?? payload.label ?? "Penyakit tanaman";
  const confidenceText =
    payload.confidence != null ? `${payload.confidence.toFixed(1)}%` : "tidak diketahui";

  return `
Anda adalah AI agronomist assistant.
Beri rekomendasi perawatan praktis dalam Bahasa Indonesia.

Konteks kasus:
- Jenis tanaman: ${plantLabel}
- Indikasi penyakit: ${diseaseName}
- Confidence model: ${confidenceText}
- Ringkasan model: ${payload.description ?? "-"}

Instruksi output:
- Maksimal 400 kata.
- Gunakan format bernomor 1 sampai 5.
- Wajib mencakup:
  1) Langkah cepat 24 jam pertama
  2) Perawatan 7 hari ke depan
  3) Pencegahan agar tidak menyebar
  4) Hal yang jangan dilakukan
  5) Kapan harus konsultasi penyuluh/ahli
- Fokus tindakan yang aman, realistis, dan mudah dipahami petani.
- Jangan mengklaim diagnosis pasti; sebutkan ini berdasarkan indikasi model.
- Jangan dibuat bold dengan ** text biasa saja semuanya
`.trim();
}

export async function POST(request: NextRequest) {
  const apiKey = process.env.SUMOPOD_API_KEY;
  if (!apiKey) {
    return NextResponse.json(
      { error: "SUMOPOD_API_KEY belum dikonfigurasi di server." },
      { status: 500 }
    );
  }

  let body: CarePlanRequest;
  try {
    body = (await request.json()) as CarePlanRequest;
  } catch {
    return NextResponse.json({ error: "Payload tidak valid." }, { status: 400 });
  }

  if (!body?.label || body.label === "healthy" || body.label === "unknown") {
    return NextResponse.json(
      { error: "Solusi AI hanya tersedia untuk kasus terindikasi penyakit." },
      { status: 400 }
    );
  }

  try {
    const response = await fetch(`${SUMOPOD_BASE_URL}/chat/completions`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${apiKey}`,
      },
      body: JSON.stringify({
        model: SUMOPOD_MODEL,
        temperature: 0.4,
        max_tokens: 5000,
        messages: [
          {
            role: "system",
            content:
              "Kamu adalah asisten agronomi. Berikan saran yang hati-hati, aman, dan aplikatif.",
          },
          {
            role: "user",
            content: buildPrompt(body),
          },
        ],
      }),
    });

    const data = (await response.json()) as SumopodResponse;
    if (!response.ok) {
      return NextResponse.json(
        { error: data?.error?.message ?? "Gagal memproses permintaan ke model AI." },
        { status: response.status }
      );
    }

    const content = data?.choices?.[0]?.message?.content?.trim();
    if (!content) {
      return NextResponse.json(
        { error: "Model AI tidak mengembalikan konten solusi." },
        { status: 502 }
      );
    }

    return NextResponse.json({ care_plan: content });
  } catch {
    return NextResponse.json(
      { error: "Tidak dapat terhubung ke layanan AI eksternal." },
      { status: 503 }
    );
  }
}
