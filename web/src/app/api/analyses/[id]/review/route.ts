import { NextRequest, NextResponse } from "next/server";

const ML_API = process.env.ML_API_URL ?? "http://127.0.0.1:8000";

export async function PATCH(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;
  try {
    const body = await request.json();
    const res = await fetch(`${ML_API}/analyses/${id}/review`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    return NextResponse.json(data, { status: res.status });
  } catch {
    return NextResponse.json({ error: "Tidak dapat terhubung ke server." }, { status: 503 });
  }
}
