"use client";

import dynamic from "next/dynamic";
import { useMemo } from "react";
import type { Analysis, PredictResult } from "@/types/types";
import type { MapViewProps, MapPoint } from "@/components/map-view";

const MapView = dynamic<MapViewProps>(() => import("@/components/map-view"), {
  ssr: false,
});

const DEFAULT_CENTER: [number, number] = [-2.5489, 118.0149];

export interface MapComponentProps {
  analyses: Analysis[];
  title?: string;
  description?: string;
  emptyMessage?: string;
}

function toCoordinate(value: unknown, min: number, max: number): number | null {
  if (value == null) return null;
  if (typeof value === "string" && value.trim().length === 0) return null;
  const numeric = Number(value);
  if (Number.isNaN(numeric)) return null;
  if (numeric < min || numeric > max) return null;
  return Number(numeric.toFixed(7));
}

function toDateLabel(value: string | undefined) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return new Intl.DateTimeFormat("id-ID", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function isHealthyMarkerLabel(
  label: string | null | undefined,
  labelDisplay: string | null | undefined
) {
  const normalizedLabel =
    typeof label === "string" ? label.trim().toLowerCase().replace(/\s+/g, "_") : "";
  const normalizedDisplay =
    typeof labelDisplay === "string"
      ? labelDisplay.trim().toLowerCase().replace(/\s+/g, "_")
      : "";

  if (normalizedLabel === "healthy" || normalizedDisplay === "healthy") return true;
  if (normalizedLabel === "sehat" || normalizedDisplay === "sehat") return true;
  if (/(^|_)healthy($|_)/.test(normalizedLabel)) return true;
  if (normalizedDisplay.includes("sehat")) return true;
  return false;
}

function toMarkerColor(
  isValidInput: boolean,
  label: string | null | undefined,
  labelDisplay: string | null | undefined
) {
  if (!isValidInput) return "#706e6d";
  if (isHealthyMarkerLabel(label, labelDisplay)) return "#324994";
  return "#d04841";
}

export default function MapComponent({
  analyses,
  title = "Peta Lokasi Analisis",
  description = "Sebaran titik lokasi upload dan analisis gambar dari supervisor.",
  emptyMessage = "Belum ada data lokasi yang bisa ditampilkan.",
}: MapComponentProps) {
  const points = useMemo(() => {
    return analyses.reduce<MapPoint[]>((acc, item) => {
        const result = (item.result_json ?? null) as PredictResult | null;
        const latitude = toCoordinate(item.latitude ?? result?.latitude, -90, 90);
        const longitude = toCoordinate(item.longitude ?? result?.longitude, -180, 180);

        if (latitude == null || longitude == null) return acc;

        const finalLabel = item.final_label ?? item.label ?? result?.label;
        const finalLabelDisplay =
          item.final_label_display ?? item.label_display ?? result?.label_display ?? "-";
        const plantTypeLabel = item.plant_type_label ?? result?.plant_type_label ?? "Tanaman";
        const labelDisplay = finalLabelDisplay;
        const confidenceRaw = item.confidence ?? result?.confidence;
        const confidenceText =
          typeof confidenceRaw === "number" && !Number.isNaN(confidenceRaw)
            ? `${confidenceRaw.toFixed(1)}%`
            : "-";

        acc.push({
          id: item.id,
          latitude,
          longitude,
          filename: item.filename,
          plantTypeLabel,
          labelDisplay,
          confidenceText,
          createdAtText: toDateLabel(item.created_at),
          imageUrl:
            item.annotated_image_url ?? item.image_url ?? item.annotated_image_path ?? item.image_path ?? null,
          color: toMarkerColor(item.is_valid_input, finalLabel, finalLabelDisplay),
        });
        return acc;
      }, []);
  }, [analyses]);

  const mapCenter = useMemo<[number, number]>(() => {
    if (points.length === 0) return DEFAULT_CENTER;
    const totalLat = points.reduce((sum, point) => sum + point.latitude, 0);
    const totalLng = points.reduce((sum, point) => sum + point.longitude, 0);
    return [totalLat / points.length, totalLng / points.length];
  }, [points]);

  const mapZoom = points.length <= 1 ? 13 : 5;

  return (
    <section className="rounded-[var(--radius-card)] bg-[var(--color-canvas-white)] p-5 shadow-[var(--shadow-sm)]">
      <div className="mb-4 space-y-1">
        <p className="text-[var(--text-subheading)] font-semibold tracking-[var(--tracking-subheading)] text-[var(--color-graphite-black)]">
          {title}
        </p>
        <p className="text-[var(--text-body-sm)] text-[var(--color-stone-gray)]">{description}</p>
      </div>

      {points.length === 0 ? (
        <div className="rounded-[12px] border border-dashed border-[var(--color-cloud-mist)] bg-[var(--color-surface-frost)] px-4 py-6 text-[var(--text-body-sm)] text-[var(--color-smoke-gray)]">
          {emptyMessage}
        </div>
      ) : (
        <div className="overflow-hidden rounded-[12px] border border-[var(--color-cloud-mist)]">
          <MapView points={points} center={mapCenter} zoom={mapZoom} />
        </div>
      )}
    </section>
  );
}
