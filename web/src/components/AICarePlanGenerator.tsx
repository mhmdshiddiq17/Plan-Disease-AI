"use client";

import { useState } from "react";

type CareContext = {
  plant_type: string | null;
  plant_type_label?: string | null;
  label: string | null;
  label_display?: string | null;
  disease_name?: string | null;
  confidence?: number | null;
  description?: string;
};

type CarePlanResponse = {
  care_plan: string;
};

type ErrorResponse = {
  error?: string;
};

export default function AICarePlanGenerator({ context }: { context: CareContext }) {
  const [loading, setLoading] = useState(false);
  const [plan, setPlan] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const isDiseased = Boolean(context.label && context.label !== "healthy" && context.label !== "unknown");
  if (!isDiseased) return null;

  async function generateCarePlan() {
    setLoading(true);
    setErrorMsg(null);

    try {
      const res = await fetch("/api/care-plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(context),
      });

      const data = (await res.json()) as CarePlanResponse & ErrorResponse;
      if (!res.ok) {
        setErrorMsg(data.error ?? "Gagal membuat solusi perawatan.");
        return;
      }

      setPlan(data.care_plan);
    } catch {
      setErrorMsg("Tidak dapat terhubung ke layanan AI.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-4 rounded-[var(--radius-card)] bg-[var(--color-canvas-white)] p-6 shadow-[var(--shadow-sm)]">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <p className="text-[var(--text-caption)] font-medium uppercase tracking-[0.6px] text-[var(--color-smoke-gray)]">
            Asisten AI
          </p>
          <p className="text-[var(--text-body)] font-medium text-[var(--color-graphite-black)]">
            Butuh panduan perawatan berbasis AI?
          </p>
        </div>
        <button
          onClick={() => void generateCarePlan()}
          disabled={loading}
          className="shrink-0 rounded-[var(--radius-button)] bg-[var(--color-action-red)] px-4 py-2.5 text-[var(--text-body-sm)] font-medium text-white transition hover:shadow-[var(--shadow-md)] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading ? "Membuat Solusi..." : "Generate Solusi AI"}
        </button>
      </div>

      {errorMsg && (
        <p className="rounded-[12px] border border-[var(--color-cloud-mist)] bg-[#f8e8e7] px-3 py-2 text-[var(--text-body-sm)] text-[var(--color-action-red)]">
          {errorMsg}
        </p>
      )}

      {plan && (
        <div className="rounded-[12px] border border-[var(--color-cloud-mist)] bg-[var(--color-surface-frost)] p-4">
          <p className="mb-1 text-[var(--text-caption)] font-semibold uppercase tracking-[0.6px] text-[var(--color-smoke-gray)]">
            Rekomendasi AI
          </p>
          <p className="whitespace-pre-wrap text-[var(--text-body-sm)] text-[var(--color-storm-gray)]">
            {plan}
          </p>
        </div>
      )}
    </div>
  );
}
