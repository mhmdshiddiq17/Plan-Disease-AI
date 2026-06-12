import { SummaryTone } from "@/types/types";

function SummaryCard({ label, value, tone }: { label: string; value: number; tone: SummaryTone }) {
  const toneClassMap: Record<SummaryTone, { card: string; value: string }> = {
    blue: {
      card: "bg-[rgb(90_130_222_/_0.12)]",
      value: "text-[var(--color-graphite-black)]",
    },
    frost: {
      card: "bg-[var(--color-surface-frost)]",
      value: "text-[var(--color-graphite-black)]",
    },
    neutral: {
      card: "bg-[var(--color-canvas-white)]",
      value: "text-[var(--color-graphite-black)]",
    },
    rose: {
      card: "bg-[#f8e8e7]",
      value: "text-[var(--color-action-red)]",
    },
    mist: {
      card: "bg-[rgb(213_211_210_/_0.35)]",
      value: "text-[var(--color-storm-gray)]",
    },
    blueSoft: {
      card: "bg-[rgb(90_130_222_/_0.08)]",
      value: "text-[var(--color-storm-gray)]",
    },
    redSoft: {
      card: "bg-[rgb(208_72_65_/_0.14)]",
      value: "text-[var(--color-action-red)]",
    },
  };

  const toneClass = toneClassMap[tone];

  return (
    <div className={`rounded-[var(--radius-card)] p-4 shadow-[var(--shadow-sm)] ${toneClass.card}`}>
      <p className="text-[var(--text-caption)] uppercase tracking-[0.6px] text-[var(--color-smoke-gray)]">
        {label}
      </p>
      <p
        className={[
          "mt-1 text-[var(--text-heading)] font-semibold leading-[var(--leading-heading)] tracking-[var(--tracking-heading)]",
          toneClass.value,
        ].join(" ")}
      >
        {value}
      </p>
    </div>
  );
}

export default SummaryCard;