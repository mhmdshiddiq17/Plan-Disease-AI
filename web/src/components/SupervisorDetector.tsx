"use client";

import { useRef, useState } from "react";
import type { Analysis, AnnotatedBox, PredictResult } from "@/types/types";
import { AlertTriangle, Check, Warning } from "@/components/Icons";
import AICarePlanGenerator from "@/components/AICarePlanGenerator";
import MapComponent from "@/components/map-component";
import { Button } from "@/components/ui/button";

type Status = "idle" | "loading" | "saved" | "ood" | "error";
const ANALYSIS_ANIMATION_MS = 7000;

const surfaceCardClass =
  "rounded-[var(--radius-card)] bg-[var(--color-canvas-white)] p-6 shadow-[var(--shadow-sm)]";

export default function SupervisorDetector() {
  const [status, setStatus] = useState<Status>("idle");
  const [preview, setPreview] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [saved, setSaved] = useState<Analysis | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [locationNotice, setLocationNotice] = useState<string | null>(null);
  const [analysisElapsedMs, setAnalysisElapsedMs] = useState(0);
  const [isDragging, setIsDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const remainingSeconds = Math.max(
    0,
    Math.ceil((ANALYSIS_ANIMATION_MS - analysisElapsedMs) / 1000)
  );
  const loadingProgress = Math.min(
    100,
    Math.max(0, (analysisElapsedMs / ANALYSIS_ANIMATION_MS) * 100)
  );

  function handleFile(file: File) {
    setPreview(URL.createObjectURL(file));
    setSelectedFile(file);
    setSaved(null);
    setErrorMsg(null);
    setLocationNotice(null);
    setStatus("idle");
  }

  async function resolveSupervisorLocation() {
    if (typeof window === "undefined" || !navigator.geolocation) {
      setLocationNotice("Browser tidak mendukung GPS. Analisis tetap disimpan tanpa lokasi.");
      return null;
    }

    setLocationNotice("Mengambil koordinat lokasi supervisor...");
    try {
      const position = await new Promise<GeolocationPosition>((resolve, reject) => {
        navigator.geolocation.getCurrentPosition(resolve, reject, {
          enableHighAccuracy: true,
          timeout: 9000,
          maximumAge: 60_000,
        });
      });

      const latitude = Number(position.coords.latitude.toFixed(7));
      const longitude = Number(position.coords.longitude.toFixed(7));
      setLocationNotice(`Lokasi ditemukan: ${latitude}, ${longitude}`);
      return { latitude, longitude };
    } catch (error) {
      const geoCode =
        typeof error === "object" && error !== null && "code" in error
          ? Number((error as { code: unknown }).code)
          : null;

      if (geoCode === 1) {
        setLocationNotice("Izin lokasi ditolak. Analisis disimpan tanpa titik lokasi.");
      } else if (geoCode === 3) {
        setLocationNotice("Waktu pengambilan lokasi habis. Analisis disimpan tanpa titik lokasi.");
      } else {
        setLocationNotice("Lokasi gagal diambil. Analisis disimpan tanpa titik lokasi.");
      }
      return null;
    }
  }

  async function upload(file: File) {
    setStatus("loading");
    setErrorMsg(null);
    setSaved(null);
    setAnalysisElapsedMs(0);

    const startedAt = Date.now();
    const intervalId = window.setInterval(() => {
      const elapsed = Date.now() - startedAt;
      setAnalysisElapsedMs(Math.min(ANALYSIS_ANIMATION_MS, elapsed));
    }, 100);

    const minDelayPromise = new Promise<void>((resolve) => {
      window.setTimeout(resolve, ANALYSIS_ANIMATION_MS);
    });

    try {
      const analysisRequestPromise = (async () => {
        const form = new FormData();
        form.append("file", file);
        const supervisorLocation = await resolveSupervisorLocation();
        if (supervisorLocation) {
          form.append("latitude", String(supervisorLocation.latitude));
          form.append("longitude", String(supervisorLocation.longitude));
        }

        const res = await fetch("/api/analyses", { method: "POST", body: form });
        const data = await res.json();
        return { res, data };
      })();

      const [{ res, data }] = await Promise.all([analysisRequestPromise, minDelayPromise]);

      if (res.status === 422 || data?.is_valid_input === false) {
        setErrorMsg(data.description ?? "Gambar tidak dikenali.");
        setStatus("ood");
        return;
      }
      if (!res.ok) {
        setErrorMsg(data.error ?? "Terjadi kesalahan.");
        setStatus("error");
        return;
      }

      const savedAnalysis = data as Analysis;
      setSaved(savedAnalysis);
      if (
        typeof savedAnalysis.latitude === "number" &&
        typeof savedAnalysis.longitude === "number"
      ) {
        setLocationNotice(
          `Lokasi tersimpan: ${savedAnalysis.latitude}, ${savedAnalysis.longitude}`
        );
      }
      setStatus("saved");
    } catch {
      setErrorMsg("Tidak dapat terhubung ke server.");
      setStatus("error");
    } finally {
      window.clearInterval(intervalId);
      setAnalysisElapsedMs(ANALYSIS_ANIMATION_MS);
    }
  }

  function reset() {
    setStatus("idle");
    setPreview(null);
    setSelectedFile(null);
    setSaved(null);
    setErrorMsg(null);
    setLocationNotice(null);
    setAnalysisElapsedMs(0);
    if (inputRef.current) inputRef.current.value = "";
  }

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-6">
      <div
        onClick={() => inputRef.current?.click()}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          const file = e.dataTransfer.files?.[0];
          if (file) handleFile(file);
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        className={[
          "flex cursor-pointer flex-col items-center justify-center gap-4 rounded-[var(--radius-large)] border border-dashed p-10 text-center transition",
          isDragging
            ? "border-[var(--color-graphite-black)] bg-[var(--color-canvas-white)] shadow-[var(--shadow-md)]"
            : "border-[var(--color-cloud-mist)] bg-[var(--color-surface-frost)] hover:border-[var(--color-smoke-gray)]",
        ].join(" ")}
      >
        <input
          ref={inputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) handleFile(file);
          }}
        />
        <div className="flex h-14 w-14 items-center justify-center rounded-full border border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)]">
          <svg
            xmlns="http://www.w3.org/2000/svg"
            className="h-7 w-7 text-[var(--color-storm-gray)]"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth={1.5}
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M12 3C7 3 3 7.5 3 12c0 3.5 2 6.5 5 8l1-4c-1.5-1-2.5-2.5-2.5-4 0-3 2.5-5.5 5.5-5.5S17.5 9 17.5 12c0 1.5-1 3-2.5 4l1 4c3-1.5 5-4.5 5-8 0-4.5-4-9-9-9z"
            />
          </svg>
        </div>
        <div className="space-y-1">
          <p className="text-[var(--text-subheading)] font-semibold tracking-[var(--tracking-subheading)] text-[var(--color-graphite-black)]">
            Seret &amp; lepas gambar daun
          </p>
          <p className="text-[var(--text-body-sm)] text-[var(--color-stone-gray)]">
            atau klik untuk memilih file
          </p>
          <p className="text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
            Daun tomat atau daun padi · JPEG, PNG, WEBP · maksimal 10MB
          </p>
        </div>
      </div>

      {preview && status !== "saved" && (
        <div className={`${surfaceCardClass} relative p-4`}>
          <div className="overflow-hidden rounded-[12px] border border-[var(--color-cloud-mist)] bg-[var(--color-surface-frost)] p-2">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={preview} alt="Preview" className="h-auto w-full object-contain" />
          </div>
          {status === "loading" && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-4 rounded-[12px] bg-[rgb(24_23_23_/_0.58)] px-6 text-[var(--color-canvas-white)]">
              <div className="relative flex h-16 w-16 items-center justify-center">
                <div className="absolute h-16 w-16 animate-ping rounded-full border border-[rgb(255_255_255_/_0.45)]" />
                <div className="absolute h-12 w-12 animate-pulse rounded-full border border-[rgb(255_255_255_/_0.75)]" />
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.8}
                  className="h-8 w-8"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9.5 3.75h5a2.75 2.75 0 0 1 2.75 2.75v4.5a2.75 2.75 0 0 1-2.75 2.75h-5a2.75 2.75 0 0 1-2.75-2.75V6.5A2.75 2.75 0 0 1 9.5 3.75Z" />
                  <path strokeLinecap="round" strokeLinejoin="round" d="M8 8.25H6.75A1.75 1.75 0 0 0 5 10v4a1.75 1.75 0 0 0 1.75 1.75H8m8 0h1.25A1.75 1.75 0 0 0 19 14v-4a1.75 1.75 0 0 0-1.75-1.75H16" />
                  <path strokeLinecap="round" strokeLinejoin="round" d="M10 9.25h4M10 11.75h4" />
                  <circle cx="12" cy="17.5" r="2.25" />
                </svg>
              </div>
              <div className="w-full max-w-[320px] space-y-2 text-center">
                <p className="text-[var(--text-body)] font-semibold">AI sedang menghasilkan analisis...</p>
                <p className="text-[var(--text-body-sm)] text-[rgb(255_255_255_/_0.88)]">
                  estimasi selesai {remainingSeconds} detik
                </p>
                <div className="h-2 w-full overflow-hidden rounded-full bg-[rgb(255_255_255_/_0.25)]">
                  <div
                    className="h-full rounded-full bg-[var(--color-canvas-white)] transition-[width] duration-100"
                    style={{ width: `${loadingProgress.toFixed(1)}%` }}
                  />
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {selectedFile && status !== "loading" && status !== "saved" && (
        <div className={`${surfaceCardClass} flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between`}>
          <div>
            <p className="text-[var(--text-caption)] uppercase tracking-[0.6px] text-[var(--color-smoke-gray)]">
              File dipilih
            </p>
            <p className="truncate text-[var(--text-body-sm)] text-[var(--color-storm-gray)]">
              {selectedFile.name}
            </p>
            {locationNotice && (
              <p className="mt-1 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                {locationNotice}
              </p>
            )}
          </div>
          <Button onClick={() => selectedFile && upload(selectedFile)}>
            Upload &amp; Analisis
          </Button>
        </div>
      )}

      {status === "saved" && saved && (
        <>
          <SavedResult analysis={saved} onReset={reset} />
          {locationNotice && (
            <p className="text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
              {locationNotice}
            </p>
          )}
          <MapComponent
            analyses={[saved]}
            title="Lokasi Upload Supervisor"
            description="Titik ini menunjukkan koordinat saat gambar dianalisis."
            emptyMessage="Analisis ini belum memiliki data lokasi."
          />
        </>
      )}

      {status === "ood" && (
        <div className={`${surfaceCardClass} border border-[var(--color-cloud-mist)]`}>
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[var(--color-action-red)]" />
            <div className="space-y-1">
              <p className="text-[var(--text-body)] font-semibold text-[var(--color-graphite-black)]">
                Bukan gambar daun tanaman
              </p>
              <p className="text-[var(--text-body-sm)] text-[var(--color-stone-gray)]">{errorMsg}</p>
            </div>
          </div>
          <div className="mt-4">
            <Button onClick={reset} variant="secondary">
              Coba gambar lain
            </Button>
          </div>
        </div>
      )}

      {status === "error" && (
        <div className={`${surfaceCardClass} border border-[var(--color-cloud-mist)]`}>
          <div className="flex items-start gap-3">
            <Warning className="mt-0.5 h-5 w-5 shrink-0 text-[var(--color-action-red)]" />
            <p className="text-[var(--text-body-sm)] text-[var(--color-storm-gray)]">{errorMsg}</p>
          </div>
          <div className="mt-4">
            <Button onClick={reset}>
              Coba lagi
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

function SavedResult({ analysis, onReset }: { analysis: Analysis; onReset: () => void }) {
  const result = (analysis.result_json ?? (analysis as unknown as PredictResult)) as PredictResult;
  const isHealthy = result.label === "healthy";
  const rawConfidence = result.confidence ?? 0;
  const confidenceNormalized = rawConfidence <= 1 ? rawConfidence * 100 : rawConfidence;
  const confidence = Math.max(0, Math.min(100, confidenceNormalized));
  const plantTypeConfidence =
    result.plant_type_confidence != null
      ? Math.max(0, Math.min(100, result.plant_type_confidence <= 1 ? result.plant_type_confidence * 100 : result.plant_type_confidence))
      : null;
  const boxes = (analysis.annotated_boxes ?? result.annotated_boxes ?? []) as AnnotatedBox[];
  const annotatedImageUrl =
    analysis.annotated_image_url ?? result.annotated_image_url ?? analysis.image_url;
  const resultTheme = isHealthy
    ? {
        panel: "border border-[rgb(90_130_222_/_0.35)] bg-[rgb(90_130_222_/_0.18)]",
        statusBadge: "bg-[#324994] text-[var(--color-canvas-white)]",
        savedBadge: "bg-[#5a82de] text-[var(--color-canvas-white)]",
        iconWrap: "bg-[#324994] text-[var(--color-canvas-white)]",
        confidencePanel: "bg-[rgb(255_255_255_/_0.9)] border-[rgb(90_130_222_/_0.4)]",
        progressTrack: "bg-[rgb(24_23_23_/_0.15)]",
        progressFill: "#324994",
        coordinatePanel: "border-[rgb(90_130_222_/_0.45)] bg-[rgb(90_130_222_/_0.24)]",
        diseaseName: "bg-[#324994] text-[var(--color-canvas-white)]",
      }
    : {
        panel: "border border-[rgb(208_72_65_/_0.45)] bg-[rgb(208_72_65_/_0.2)]",
        statusBadge: "bg-[var(--color-action-red)] text-[var(--color-canvas-white)]",
        savedBadge: "bg-[var(--color-storm-gray)] text-[var(--color-canvas-white)]",
        iconWrap: "bg-[var(--color-action-red)] text-[var(--color-canvas-white)]",
        confidencePanel: "bg-[rgb(255_255_255_/_0.9)] border-[rgb(208_72_65_/_0.45)]",
        progressTrack: "bg-[rgb(24_23_23_/_0.15)]",
        progressFill: "var(--color-action-red)",
        coordinatePanel: "border-[rgb(208_72_65_/_0.5)] bg-[rgb(208_72_65_/_0.24)]",
        diseaseName: "bg-[var(--color-action-red)] text-[var(--color-canvas-white)]",
      };

  return (
    <section className={`flex flex-col gap-5 rounded-[var(--radius-large)] p-6 shadow-[var(--shadow-md)] ${resultTheme.panel}`}>
      {annotatedImageUrl && (
        <div className="overflow-hidden rounded-[12px] border border-[rgb(24_23_23_/_0.2)] bg-[var(--color-canvas-white)] p-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={annotatedImageUrl}
            alt="Area indikasi penyakit"
            className="h-auto w-full object-contain"
          />
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <span className={`inline-flex items-center rounded-full px-3 py-1 text-[var(--text-caption)] ${resultTheme.statusBadge}`}>
          {result.plant_type_label ?? "Tanaman"}
          {plantTypeConfidence != null && (
            <span className="ml-1 text-[rgb(255_255_255_/_0.82)]">
              {plantTypeConfidence.toFixed(0)}%
            </span>
          )}
        </span>
        <span className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-[var(--text-caption)] ${resultTheme.savedBadge}`}>
          <Check className="h-3.5 w-3.5" />
          Tersimpan
        </span>
      </div>

      <div className="flex items-start gap-3">
        <div className={`flex h-10 w-10 items-center justify-center rounded-full ${resultTheme.iconWrap}`}>
          {isHealthy ? (
            <Check className="h-5 w-5" />
          ) : (
            <Warning className="h-5 w-5" />
          )}
        </div>
        <div className="space-y-1">
          <p className="text-[var(--text-subheading)] font-semibold tracking-[var(--tracking-subheading)] text-[var(--color-graphite-black)]">
            {result.label_display ?? "-"}
          </p>
          {result.disease_name && !isHealthy && (
            <p className={`inline-flex rounded-full px-2.5 py-1 text-[var(--text-caption)] uppercase tracking-[0.6px] ${resultTheme.diseaseName}`}>
              {result.disease_name}
            </p>
          )}
          <p className="text-[var(--text-body-sm)] text-[var(--color-stone-gray)]">{result.description}</p>
        </div>
      </div>

      <div className={`space-y-2 rounded-[12px] border p-3 ${resultTheme.confidencePanel}`}>
        <div className="flex items-center justify-between text-[var(--text-body-sm)]">
          <span className="text-[var(--color-stone-gray)]">Tingkat kepercayaan</span>
          <span className="font-semibold text-[var(--color-graphite-black)]">{confidence.toFixed(1)}%</span>
        </div>
        <div className={`h-2 w-full overflow-hidden rounded-full ${resultTheme.progressTrack}`}>
          <div
            className="h-full rounded-full transition-all duration-700"
            style={{ width: `${confidence}%`, background: resultTheme.progressFill }}
          />
        </div>
      </div>

      {!isHealthy && boxes.length > 0 && (
        <div className={`rounded-[12px] border px-3 py-2 text-[var(--text-caption)] text-[var(--color-graphite-black)] ${resultTheme.coordinatePanel}`}>
          <p className="font-medium text-[var(--color-graphite-black)]">Koordinat area indikasi:</p>
          <p className="mt-1">
            {boxes
              .map((box, idx) => `#${idx + 1} (x:${box.x}, y:${box.y}, w:${box.w}, h:${box.h})`)
              .join(" · ")}
          </p>
        </div>
      )}

      <AICarePlanGenerator
        context={{
          plant_type: result.plant_type,
          plant_type_label: result.plant_type_label,
          label: result.label,
          label_display: result.label_display,
          disease_name: result.disease_name,
          confidence: result.confidence,
          description: result.description,
        }}
      />

      <p className="text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
        Hasil telah disimpan dan dapat dilihat oleh Agronomist.
      </p>

      <Button onClick={onReset} variant="secondary" className="self-start">
        Analisis gambar lain
      </Button>
    </section>
  );
}
