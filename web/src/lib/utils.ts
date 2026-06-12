import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"
import { Analysis, AnnotationStatus, LabelOption, PredictResult, ReviewState } from "../types/types";

type CoordinatePair = {
  latitude: number;
  longitude: number;
};

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function statusLabel(status: AnnotationStatus) {
  if (status === "verified") return "Terverifikasi";
  if (status === "rejected") return "Ditolak";
  return "Pending";
}

export function statusBadgeClass(status: AnnotationStatus) {
  if (status === "verified") {
    return "border border-[var(--color-cloud-mist)] bg-[var(--color-surface-frost)] text-[var(--color-storm-gray)]";
  }
  if (status === "rejected") {
    return "border border-[var(--color-cloud-mist)] bg-[#f8e8e7] text-[var(--color-action-red)]";
  }
  return "border border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)] text-[var(--color-smoke-gray)]";
}

export function formatDate(isoDate: string) {
  const date = new Date(isoDate);
  if (Number.isNaN(date.getTime())) return "-";
  return new Intl.DateTimeFormat("id-ID", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function getErrorMessage(data: unknown): string {
  if (typeof data === "object" && data !== null) {
    if ("error" in data && typeof data.error === "string") return data.error;
    if ("detail" in data && typeof data.detail === "string") return data.detail;
  }
  return "Terjadi kesalahan.";
}

function normalizeCoordinateValue(value: unknown, min: number, max: number): number | null {
  if (value == null) return null;
  if (typeof value === "string" && value.trim().length === 0) return null;
  const numeric = Number(value);
  if (Number.isNaN(numeric) || numeric < min || numeric > max) return null;
  return Number(numeric.toFixed(7));
}

export function getCoordinatePair(analysis: Analysis): CoordinatePair | null {
  const result = analysis.result_json as PredictResult;
  const latitude = normalizeCoordinateValue(
    analysis.latitude ?? result.latitude,
    -90,
    90
  );
  const longitude = normalizeCoordinateValue(
    analysis.longitude ?? result.longitude,
    -180,
    180
  );

  if (latitude == null || longitude == null) return null;
  return { latitude, longitude };
}

export function toReviewState(analysis: Analysis): ReviewState {
  return {
    annotationStatus: analysis.annotation_status ?? "pending",
    finalLabel: analysis.final_label ?? "",
    status: "idle",
    error: null,
  };
}

export function formatLabelName(value: string) {
  return value.replace(/_/g, " ").trim().replace(/\b\w/g, (char) => char.toUpperCase());
}

export function getLabelOptions(analysis: Analysis): LabelOption[] {
  const fromBackend = Array.isArray(analysis.allowed_final_labels)
    ? analysis.allowed_final_labels
    : [];
  if (fromBackend.length > 0) return fromBackend;

  if (!analysis.is_valid_input) return [];

  const result = analysis.result_json as PredictResult;
  const options: LabelOption[] = [];
  const seen = new Set<string>();
  const addOption = (value: string, label?: string) => {
    const key = value.trim();
    if (!key || seen.has(key)) return;
    seen.add(key);
    options.push({ value: key, label: label ?? formatLabelName(key) });
  };

  if (analysis.plant_type === "tomato") {
    addOption("healthy", "Sehat");
    addOption("diseased", "Sakit");
  }

  if (result.raw_score && typeof result.raw_score === "object" && !Array.isArray(result.raw_score)) {
    for (const key of Object.keys(result.raw_score)) addOption(key);
  }

  if (analysis.label) {
    addOption(analysis.label, analysis.label_display ?? undefined);
  }
  if (analysis.final_label) {
    addOption(analysis.final_label, analysis.final_label_display ?? undefined);
  }

  return options;
}

const RICE_LABEL_TEXT: Record<string, string> = {
  bacterial_leaf_blight: "Hawar Daun Bakteri",
  brown_spot: "Bercak Coklat",
  leaf_smut: "Gosong Daun",
  leaf_blast: "Leaf Blast",
  leaf_scald: "Leaf Scald",
  sheath_blight: "Sheath Blight",
  healthy_rice_leaf: "Sehat",
  healthy: "Sehat",
};

const TOMATO_HEALTHY_KEYS = new Set(["healthy", "healthy_tomato_leaf"]);
const UNKNOWN_KEYS = new Set(["unknown", "ood", "invalid"]);

function normalizeLabelValue(value: string | null | undefined) {
  if (typeof value !== "string") return null;
  const normalized = value.trim().toLowerCase();
  return normalized.length > 0 ? normalized : null;
}

function resolvePlantType(analysis: Analysis): "rice" | "tomato" | null {
  const result = analysis.result_json as PredictResult;
  const plantType = analysis.plant_type ?? result.plant_type;
  return plantType === "rice" || plantType === "tomato" ? plantType : null;
}

function resolveLabelValue(analysis: Analysis) {
  const result = analysis.result_json as PredictResult;

  return (
    normalizeLabelValue(analysis.final_label) ??
    normalizeLabelValue(analysis.label) ??
    normalizeLabelValue(result.label)
  );
}

function resolveRiceLabelText(analysis: Analysis, labelKey: string) {
  const result = analysis.result_json as PredictResult;

  if (
    typeof analysis.final_label_display === "string" &&
    analysis.final_label_display.trim().length > 0
  ) {
    return analysis.final_label_display.trim();
  }
  if (
    typeof analysis.label_display === "string" &&
    analysis.label_display.trim().length > 0
  ) {
    return analysis.label_display.trim();
  }
  if (
    typeof result.label_display === "string" &&
    result.label_display.trim().length > 0
  ) {
    return result.label_display.trim();
  }
  return RICE_LABEL_TEXT[labelKey] ?? formatLabelName(labelKey);
}

export type PlantLabelTomatoSummary = {
  healthy: number;
  sick: number;
};

export type PlantLabelRiceSummary = Array<{
  key: string;
  label: string;
  total: number;
}>;

export function buildPlantLabelSummary(
  analyses: Analysis[]
): {
  tomato: PlantLabelTomatoSummary;
  rice: PlantLabelRiceSummary;
} {
  const tomato: PlantLabelTomatoSummary = { healthy: 0, sick: 0 };
  const riceCounts = new Map<string, { key: string; label: string; total: number }>();

  for (const analysis of analyses) {
    const plantType = resolvePlantType(analysis);
    const labelKey = resolveLabelValue(analysis);

    if (!plantType || !labelKey || UNKNOWN_KEYS.has(labelKey)) continue;

    if (plantType === "tomato") {
      if (TOMATO_HEALTHY_KEYS.has(labelKey)) {
        tomato.healthy += 1;
      } else {
        tomato.sick += 1;
      }
      continue;
    }

    if (plantType === "rice") {
      const current = riceCounts.get(labelKey);
      if (current) {
        current.total += 1;
        continue;
      }
      riceCounts.set(labelKey, {
        key: labelKey,
        label: resolveRiceLabelText(analysis, labelKey),
        total: 1,
      });
    }
  }

  const rice = Array.from(riceCounts.values()).sort((a, b) => b.total - a.total);

  return { tomato, rice };
}

export type AverageDayAnalyzeDatum = {
  date: string;
  tomato: number;
  rice: number;
  total: number;
};

function toDateKey(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) return null;

  const directMatch = trimmed.match(/^(\d{4}-\d{2}-\d{2})/);
  if (directMatch) return directMatch[1];

  const parsed = new Date(trimmed);
  if (Number.isNaN(parsed.getTime())) return null;

  const yyyy = parsed.getUTCFullYear();
  const mm = String(parsed.getUTCMonth() + 1).padStart(2, "0");
  const dd = String(parsed.getUTCDate()).padStart(2, "0");
  return `${yyyy}-${mm}-${dd}`;
}

export function buildAverageDayAnalyzeData(
  analyses: Analysis[],
  options?: {
    maxDays?: number;
  }
): AverageDayAnalyzeDatum[] {
  const maxDays = options?.maxDays ?? 30;
  const grouped = new Map<string, { tomato: number; rice: number }>();

  for (const analysis of analyses) {
    const plantType = resolvePlantType(analysis);
    if (!plantType) continue;

    const dateKey = toDateKey(analysis.created_at);
    if (!dateKey) continue;

    const row = grouped.get(dateKey) ?? { tomato: 0, rice: 0 };
    if (plantType === "tomato") row.tomato += 1;
    if (plantType === "rice") row.rice += 1;
    grouped.set(dateKey, row);
  }

  const sorted = Array.from(grouped.entries())
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([date, values]) => ({
      date,
      tomato: values.tomato,
      rice: values.rice,
      total: values.tomato + values.rice,
    }));

  if (maxDays <= 0 || sorted.length <= maxDays) return sorted;
  return sorted.slice(-maxDays);
}
