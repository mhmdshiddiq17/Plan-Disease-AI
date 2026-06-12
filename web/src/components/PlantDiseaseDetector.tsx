"use client";

import { useRef, useState } from "react";
import type { PredictResponse } from "@/app/api/predict/route";
import AICarePlanGenerator from "@/components/AICarePlanGenerator";

type Status = "idle" | "loading" | "success" | "ood" | "error";

export default function PlantDiseaseDetector() {
  const [status, setStatus] = useState<Status>("idle");
  const [preview, setPreview] = useState<string | null>(null);
  const [result, setResult] = useState<PredictResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const inputRef = useRef<HTMLInputElement>(null);

  function handleFileSelect(file: File) {
    const objectUrl = URL.createObjectURL(file);
    setPreview(objectUrl);
    setResult(null);
    setErrorMsg(null);
    setStatus("idle");
    submitFile(file);
  }

  function onInputChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) handleFileSelect(file);
  }

  function onDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) handleFileSelect(file);
  }

  function onDragOver(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setIsDragging(true);
  }

  function onDragLeave() {
    setIsDragging(false);
  }

  async function submitFile(file: File) {
    setStatus("loading");
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch("/api/predict", {
        method: "POST",
        body: formData,
      });

      const data = await res.json();

      if (res.status === 422 || data?.is_valid_input === false) {
        setResult(data as PredictResponse);
        setStatus("ood");
        return;
      }

      if (!res.ok) {
        setErrorMsg(data.error ?? "Terjadi kesalahan saat memproses gambar.");
        setStatus("error");
        return;
      }

      setResult(data as PredictResponse);
      setStatus("success");
    } catch {
      setErrorMsg("Tidak dapat terhubung ke server. Coba lagi.");
      setStatus("error");
    }
  }

  function reset() {
    setStatus("idle");
    setPreview(null);
    setResult(null);
    setErrorMsg(null);
    if (inputRef.current) inputRef.current.value = "";
  }

  return (
    <div className="w-full max-w-xl mx-auto flex flex-col gap-6">
      {/* Area upload */}
      <div
        onClick={() => inputRef.current?.click()}
        onDrop={onDrop}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        className={[
          "relative flex flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed p-10 cursor-pointer transition-colors",
          isDragging
            ? "border-green-500 bg-green-50 dark:bg-green-950/20"
            : "border-zinc-300 bg-zinc-50 hover:border-zinc-400 hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900 dark:hover:border-zinc-500 dark:hover:bg-zinc-800",
        ].join(" ")}
      >
        <input
          ref={inputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={onInputChange}
        />

        <div className="flex h-14 w-14 items-center justify-center rounded-full bg-green-100 dark:bg-green-900/40">
          <svg
            xmlns="http://www.w3.org/2000/svg"
            className="h-7 w-7 text-green-600 dark:text-green-400"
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

        <div className="text-center">
          <p className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
            Seret &amp; lepas gambar daun di sini
          </p>
          <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-500">
            atau klik untuk memilih file
          </p>
          <p className="mt-1 text-xs text-zinc-400 dark:text-zinc-600">
            Daun tomat atau daun padi · JPEG, PNG, WEBP · maks. 10MB
          </p>
        </div>
      </div>

      {/* Preview gambar */}
      {preview && (
        <div className="relative overflow-hidden rounded-2xl border border-zinc-200 dark:border-zinc-800">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={preview}
            alt="Preview gambar daun"
            className="w-full object-cover max-h-72"
          />
          {status === "loading" && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-black/50 backdrop-blur-sm">
              <div className="h-8 w-8 animate-spin rounded-full border-4 border-white border-t-transparent" />
              <p className="text-sm font-medium text-white">Menganalisis...</p>
            </div>
          )}
        </div>
      )}

      {/* Hasil prediksi */}
      {status === "success" && result && (
        <ResultCard result={result} onReset={reset} />
      )}

      {/* Peringatan OOD */}
      {status === "ood" && (
        <OodWarning onReset={reset} />
      )}

      {/* Error teknis */}
      {status === "error" && errorMsg && (
        <ErrorCard message={errorMsg} onReset={reset} />
      )}
    </div>
  );
}

// ── Kartu hasil prediksi ──────────────────────────────────────────────────────

function ResultCard({
  result,
  onReset,
}: {
  result: PredictResponse;
  onReset: () => void;
}) {
  const isTomato = result.plant_type === "tomato";
  const isHealthy = result.label === "healthy";
  const isRiceDiseased = result.plant_type === "rice";

  // Warna tema berdasarkan hasil
  const theme = isHealthy
    ? {
        border: "border-green-200 dark:border-green-900",
        bg: "bg-green-50 dark:bg-green-950/30",
        iconBg: "bg-green-100 dark:bg-green-900/50",
        iconColor: "text-green-600 dark:text-green-400",
        titleColor: "text-green-800 dark:text-green-300",
        barColor: "bg-green-500",
        scoreColor: "text-green-700 dark:text-green-400",
      }
    : {
        border: "border-red-200 dark:border-red-900",
        bg: "bg-red-50 dark:bg-red-950/30",
        iconBg: "bg-red-100 dark:bg-red-900/50",
        iconColor: "text-red-600 dark:text-red-400",
        titleColor: "text-red-800 dark:text-red-300",
        barColor: "bg-red-500",
        scoreColor: "text-red-700 dark:text-red-400",
      };

  const confidence = result.confidence ?? 0;

  return (
    <div className={`flex flex-col gap-4 rounded-2xl border p-6 ${theme.border} ${theme.bg}`}>

      {/* Badge jenis tanaman */}
      <div className="flex items-center gap-2">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
          {isTomato ? (
            <svg xmlns="http://www.w3.org/2000/svg" className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <circle cx="12" cy="12" r="5" />
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 2v3M12 19v3M4.22 4.22l2.12 2.12M17.66 17.66l2.12 2.12" />
            </svg>
          ) : (
            <svg xmlns="http://www.w3.org/2000/svg" className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M5 3l7 18M5 3c4 2 8 2 14 0M5 3C7 8 7 14 5 21" />
            </svg>
          )}
          {result.plant_type_label ?? "Tanaman"}
          {result.plant_type_confidence != null && (
            <span className="text-zinc-400">· {result.plant_type_confidence.toFixed(0)}%</span>
          )}
        </span>
      </div>

      {/* Header hasil */}
      <div className="flex items-center gap-3">
        <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${theme.iconBg}`}>
          {isHealthy ? (
            <svg xmlns="http://www.w3.org/2000/svg" className={`h-5 w-5 ${theme.iconColor}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M4.5 12.75l6 6 9-13.5" />
            </svg>
          ) : (
            <svg xmlns="http://www.w3.org/2000/svg" className={`h-5 w-5 ${theme.iconColor}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v3.75m9-.75a9 9 0 11-18 0 9 9 0 0118 0zm-9 3.75h.008v.008H12v-.008z" />
            </svg>
          )}
        </div>

        <div>
          <p className={`text-lg font-semibold ${theme.titleColor}`}>
            {result.label_display ?? (isHealthy ? "Sehat" : "Sakit")}
          </p>
          {/* Nama penyakit spesifik untuk padi */}
          {isRiceDiseased && result.disease_name && (
            <p className="text-xs font-medium text-red-600 dark:text-red-400">
              {result.disease_name}
            </p>
          )}
          <p className="text-sm text-zinc-500 dark:text-zinc-400">
            {result.description}
          </p>
        </div>
      </div>

      {/* Confidence bar */}
      <div className="flex flex-col gap-1.5">
        <div className="flex items-center justify-between text-sm">
          <span className="text-zinc-600 dark:text-zinc-400">Tingkat kepercayaan</span>
          <span className={`font-semibold tabular-nums ${theme.scoreColor}`}>
            {confidence.toFixed(1)}%
          </span>
        </div>
        <div className="h-2.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-700">
          <div
            className={`h-full rounded-full transition-all duration-700 ${theme.barColor}`}
            style={{ width: `${confidence}%` }}
          />
        </div>
      </div>

      {/* Detail skor padi (multi-class) */}
      {isRiceDiseased && result.raw_score && typeof result.raw_score === "object" && (
        <RiceScoreDetail scores={result.raw_score as Record<string, number>} />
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

      <button
        onClick={onReset}
        className="mt-1 self-start rounded-lg bg-white px-4 py-2 text-sm font-medium text-zinc-700 shadow-sm ring-1 ring-zinc-200 transition-colors hover:bg-zinc-50 dark:bg-zinc-800 dark:text-zinc-300 dark:ring-zinc-700 dark:hover:bg-zinc-700"
      >
        Analisis gambar lain
      </button>
    </div>
  );
}

// ── Detail skor penyakit padi ─────────────────────────────────────────────────

const RICE_DISEASE_LABELS: Record<string, string> = {
  bacterial_leaf_blight: "Hawar Daun Bakteri",
  brown_spot: "Bercak Coklat",
  leaf_smut: "Gosong Daun",
  leaf_blast: "Leaf Blast",
  leaf_scald: "Leaf Scald",
  sheath_blight: "Sheath Blight",
  healthy_rice_leaf: "Sehat",
  healthy: "Sehat",
};

function RiceScoreDetail({ scores }: { scores: Record<string, number> }) {
  return (
    <div className="rounded-xl bg-white/60 px-4 py-3 dark:bg-zinc-900/40">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
        Probabilitas per kelas
      </p>
      <div className="flex flex-col gap-2">
        {Object.entries(scores)
          .sort(([, a], [, b]) => b - a)
          .map(([key, prob]) => (
            <div key={key} className="flex flex-col gap-0.5">
              <div className="flex items-center justify-between text-xs">
                <span className="text-zinc-600 dark:text-zinc-400">
                  {RICE_DISEASE_LABELS[key] ?? key}
                </span>
                <span className="tabular-nums font-medium text-zinc-700 dark:text-zinc-300">
                  {(prob * 100).toFixed(1)}%
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-700">
                <div
                  className="h-full rounded-full bg-red-400 transition-all duration-500"
                  style={{ width: `${prob * 100}%` }}
                />
              </div>
            </div>
          ))}
      </div>
    </div>
  );
}

// ── Peringatan OOD ────────────────────────────────────────────────────────────

function OodWarning({ onReset }: { onReset: () => void }) {
  return (
    <div className="flex flex-col gap-4 rounded-2xl border border-amber-200 bg-amber-50 p-6 dark:border-amber-900 dark:bg-amber-950/30">
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-amber-100 dark:bg-amber-900/50">
          <svg
            xmlns="http://www.w3.org/2000/svg"
            className="h-5 w-5 text-amber-600 dark:text-amber-400"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth={2}
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z"
            />
          </svg>
        </div>

        <div className="flex flex-col gap-1">
          <p className="text-base font-semibold text-amber-800 dark:text-amber-300">
            Bukan gambar daun tanaman
          </p>
          <p className="text-sm text-amber-700 dark:text-amber-400">
            Gambar yang Anda upload tidak terdeteksi sebagai daun tanaman.
            Sistem hanya dapat menganalisis daun tomat atau daun padi.
          </p>
        </div>
      </div>

      <div className="rounded-xl bg-amber-100/60 px-4 py-3 dark:bg-amber-900/20">
        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-amber-700 dark:text-amber-400">
          Tips foto yang baik
        </p>
        <ul className="flex flex-col gap-1 text-xs text-amber-700 dark:text-amber-400">
          <li className="flex items-center gap-1.5">
            <span className="text-amber-500">•</span>
            Pastikan daun terlihat jelas dan mengisi sebagian besar frame
          </li>
          <li className="flex items-center gap-1.5">
            <span className="text-amber-500">•</span>
            Gunakan pencahayaan yang cukup, hindari bayangan berlebih
          </li>
          <li className="flex items-center gap-1.5">
            <span className="text-amber-500">•</span>
            Foto dari jarak dekat (15–30 cm dari daun)
          </li>
          <li className="flex items-center gap-1.5">
            <span className="text-amber-500">•</span>
            Tanaman yang didukung: daun tomat dan daun padi
          </li>
        </ul>
      </div>

      <button
        onClick={onReset}
        className="self-start rounded-lg bg-white px-4 py-2 text-sm font-medium text-zinc-700 shadow-sm ring-1 ring-zinc-200 transition-colors hover:bg-zinc-50 dark:bg-zinc-800 dark:text-zinc-300 dark:ring-zinc-700 dark:hover:bg-zinc-700"
      >
        Coba gambar lain
      </button>
    </div>
  );
}

// ── Kartu error teknis ────────────────────────────────────────────────────────

function ErrorCard({ message, onReset }: { message: string; onReset: () => void }) {
  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-red-200 bg-red-50 p-5 dark:border-red-900 dark:bg-red-950/30">
      <div className="flex items-start gap-3">
        <svg
          xmlns="http://www.w3.org/2000/svg"
          className="mt-0.5 h-5 w-5 shrink-0 text-red-500"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2}
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z"
          />
        </svg>
        <p className="text-sm text-red-700 dark:text-red-400">{message}</p>
      </div>
      <button
        onClick={onReset}
        className="self-start rounded-lg bg-red-100 px-4 py-2 text-sm font-medium text-red-700 transition-colors hover:bg-red-200 dark:bg-red-900/40 dark:text-red-400 dark:hover:bg-red-900/60"
      >
        Coba lagi
      </button>
    </div>
  );
}
