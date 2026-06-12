import { NextRequest, NextResponse } from "next/server";

const ML_API = process.env.ML_API_URL ?? "http://127.0.0.1:8000";
const ML_PUBLIC_URL = process.env.ML_PUBLIC_URL ?? ML_API;
const ANNOTATION_STATUSES = new Set(["pending", "verified", "rejected"]);

function toAbsoluteUrl(pathLike: unknown) {
  if (typeof pathLike !== "string" || pathLike.length === 0) return undefined;
  return pathLike.startsWith("http") ? pathLike : `${ML_PUBLIC_URL}${pathLike}`;
}

function normalizeBoxes(value: unknown) {
  if (!Array.isArray(value)) return [];

  return value
    .map((item) => {
      if (!item || typeof item !== "object") return null;
      const box = item as Record<string, unknown>;

      const x = Number(box.x);
      const y = Number(box.y);
      const w = Number(box.w);
      const h = Number(box.h);
      const score = box.score == null ? undefined : Number(box.score);

      if ([x, y, w, h].some((n) => Number.isNaN(n))) return null;

      return {
        x: Math.max(0, Math.round(x)),
        y: Math.max(0, Math.round(y)),
        w: Math.max(0, Math.round(w)),
        h: Math.max(0, Math.round(h)),
        ...(score == null || Number.isNaN(score) ? {} : { score }),
      };
    })
    .filter((box): box is { x: number; y: number; w: number; h: number; score?: number } => box !== null);
}

function normalizeAnnotationStatus(value: unknown) {
  if (typeof value !== "string") return "pending";
  const lowered = value.trim().toLowerCase();
  return ANNOTATION_STATUSES.has(lowered) ? lowered : "pending";
}

function normalizeLabelOptions(value: unknown) {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => {
      if (!item || typeof item !== "object") return null;
      const row = item as Record<string, unknown>;
      const optionValue = typeof row.value === "string" ? row.value.trim() : "";
      if (!optionValue) return null;
      const optionLabel =
        typeof row.label === "string" && row.label.trim().length > 0
          ? row.label.trim()
          : optionValue;
      return { value: optionValue, label: optionLabel };
    })
    .filter(
      (item): item is { value: string; label: string } => item !== null
    );
}

function normalizeCoordinate(value: unknown, min: number, max: number) {
  if (value == null) return null;
  if (typeof value === "string" && value.trim().length === 0) return null;
  const numeric = Number(value);
  if (Number.isNaN(numeric)) return null;
  if (numeric < min || numeric > max) return null;
  return Number(numeric.toFixed(7));
}

function parseJsonArray(maybeJson: unknown) {
  if (typeof maybeJson !== "string") return undefined;
  try {
    const parsed = JSON.parse(maybeJson);
    return Array.isArray(parsed) ? parsed : undefined;
  } catch {
    return undefined;
  }
}

function toAnalysisResponse(data: unknown) {
  if (!data || typeof data !== "object") return data;

  const obj = data as Record<string, unknown>;
  const imageUrl = toAbsoluteUrl(obj.image_path ?? obj.image_url);
  const annotatedImageUrl = toAbsoluteUrl(
    obj.annotated_image_path ?? obj.annotated_image_url
  );

  const resultJson: Record<string, unknown> =
    obj.result_json && typeof obj.result_json === "object"
      ? { ...(obj.result_json as Record<string, unknown>) }
      : {
          filename: obj.filename ?? "unknown",
          is_valid_input: obj.is_valid_input ?? false,
          plant_type: obj.plant_type ?? null,
          plant_type_label: obj.plant_type_label ?? null,
          plant_type_confidence: obj.plant_type_confidence ?? null,
          label: obj.label ?? null,
          label_display: obj.label_display ?? null,
          disease_name: obj.disease_name ?? null,
          confidence: obj.confidence ?? null,
          raw_score: obj.raw_score ?? null,
          description:
            typeof obj.description === "string"
              ? obj.description
              : "Hasil analisis tersedia.",
          green_ratio: obj.green_ratio ?? null,
        };

  const boxes = normalizeBoxes(
    obj.annotated_boxes ??
      resultJson["annotated_boxes"] ??
      parseJsonArray(obj.bbox_json)
  );
  const annotationStatus = normalizeAnnotationStatus(obj.annotation_status);
  const allowedFinalLabels = normalizeLabelOptions(obj.allowed_final_labels);
  const finalLabel =
    typeof obj.final_label === "string" && obj.final_label.trim().length > 0
      ? obj.final_label.trim()
      : null;
  const finalLabelDisplay =
    typeof obj.final_label_display === "string" &&
    obj.final_label_display.trim().length > 0
      ? obj.final_label_display.trim()
      : null;
  const latitude = normalizeCoordinate(obj.latitude, -90, 90);
  const longitude = normalizeCoordinate(obj.longitude, -180, 180);

  return {
    ...obj,
    image_url: imageUrl,
    annotated_image_url: annotatedImageUrl,
    annotated_boxes: boxes,
    annotation_status: annotationStatus,
    final_label: finalLabel,
    final_label_display: finalLabelDisplay,
    allowed_final_labels: allowedFinalLabels,
    latitude,
    longitude,
    result_json: {
      ...resultJson,
      annotated_image_url:
        toAbsoluteUrl(resultJson["annotated_image_url"]) ?? annotatedImageUrl,
      annotated_boxes: boxes,
      latitude: normalizeCoordinate(resultJson["latitude"] ?? latitude, -90, 90),
      longitude: normalizeCoordinate(resultJson["longitude"] ?? longitude, -180, 180),
    },
  };
}

export async function GET() {
  try {
    const res = await fetch(`${ML_API}/analyses`, { cache: "no-store" });
    const data = await res.json();

    if (Array.isArray(data)) {
      const withImageUrl = data.map((item) => toAnalysisResponse(item));
      return NextResponse.json(withImageUrl, { status: res.status });
    }

    return NextResponse.json(data, { status: res.status });
  } catch {
    return NextResponse.json({ error: "Tidak dapat terhubung ke server." }, { status: 503 });
  }
}

export async function POST(request: NextRequest) {
  try {
    const formData = await request.formData();
    const file = formData.get("file");

    if (!file || !(file instanceof Blob)) {
      return NextResponse.json({ error: "File tidak ditemukan." }, { status: 400 });
    }

    const mlForm = new FormData();
    mlForm.append("file", file);
    const latitude = formData.get("latitude");
    const longitude = formData.get("longitude");
    if (typeof latitude === "string" && latitude.trim().length > 0) {
      mlForm.append("latitude", latitude.trim());
    }
    if (typeof longitude === "string" && longitude.trim().length > 0) {
      mlForm.append("longitude", longitude.trim());
    }

    const res = await fetch(`${ML_API}/analyses`, { method: "POST", body: mlForm });
    const data = await res.json();
    return NextResponse.json(toAnalysisResponse(data), { status: res.status });
  } catch {
    return NextResponse.json({ error: "Tidak dapat terhubung ke server." }, { status: 503 });
  }
}
