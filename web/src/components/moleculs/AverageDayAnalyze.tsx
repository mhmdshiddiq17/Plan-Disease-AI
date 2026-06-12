"use client";

import * as React from "react";
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";
import type { Analysis } from "@/types/types";
import {
  buildAverageDayAnalyzeData,
  type AverageDayAnalyzeDatum,
  cn,
} from "@/lib/utils";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";

type AverageDayAnalyzeProps = {
  analyses: Analysis[];
  title?: string;
  description?: string;
  className?: string;
  maxDays?: number;
};

const MONTH_SHORT = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "Mei",
  "Jun",
  "Jul",
  "Agu",
  "Sep",
  "Okt",
  "Nov",
  "Des",
] as const;

const chartConfig = {
  tomato: {
    label: "Tomat",
    color: "#d04841",
  },
  rice: {
    label: "Padi",
    color: "#324994",
  },
} satisfies ChartConfig;

function formatCompactNumber(value: number) {
  return String(value).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}

function parseDateKey(dateKey: string) {
  const [yearRaw, monthRaw, dayRaw] = dateKey.split("-");
  const year = Number(yearRaw);
  const month = Number(monthRaw);
  const day = Number(dayRaw);

  if (
    Number.isNaN(year) ||
    Number.isNaN(month) ||
    Number.isNaN(day) ||
    month < 1 ||
    month > 12
  ) {
    return null;
  }

  return { year, month, day };
}

function formatDateLabelShort(dateKey: string) {
  const parts = parseDateKey(dateKey);
  if (!parts) return dateKey;

  const month = MONTH_SHORT[parts.month - 1] ?? String(parts.month).padStart(2, "0");
  return `${parts.day} ${month}`;
}

function formatDateLabelLong(dateKey: string) {
  const parts = parseDateKey(dateKey);
  if (!parts) return dateKey;

  const month = MONTH_SHORT[parts.month - 1] ?? String(parts.month).padStart(2, "0");
  return `${parts.day} ${month} ${parts.year}`;
}

export function AverageDayAnalyze({
  analyses,
  title = "Upload Harian Supervisor",
  description = "Jumlah upload tanaman padi dan tomat per hari.",
  className,
  maxDays = 30,
}: AverageDayAnalyzeProps) {
  const chartData = React.useMemo<AverageDayAnalyzeDatum[]>(
    () => buildAverageDayAnalyzeData(analyses, { maxDays }),
    [analyses, maxDays]
  );

  const total = React.useMemo(
    () => ({
      tomato: chartData.reduce((sum, item) => sum + item.tomato, 0),
      rice: chartData.reduce((sum, item) => sum + item.rice, 0),
      total: chartData.reduce((sum, item) => sum + item.total, 0),
    }),
    [chartData]
  );

  return (
    <Card
      className={cn(
        "rounded-[var(--radius-card)] border border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)] py-0 shadow-[var(--shadow-sm)]",
        className
      )}
    >
      <CardHeader className="border-b border-[var(--color-cloud-mist)] px-6 pt-4 pb-3">
        <div className="flex flex-col gap-1">
          <CardTitle className="text-[var(--text-subheading)] leading-[var(--leading-subheading)] tracking-[var(--tracking-subheading)] text-[var(--color-graphite-black)]">
            {title}
          </CardTitle>
          <CardDescription className="text-[var(--text-body-sm)] text-[var(--color-smoke-gray)]">
            {description}
          </CardDescription>
        </div>
        <div className="mt-3 flex flex-wrap gap-4 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
          <span className="inline-flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full bg-[#d04841]" />
            Tomat:{" "}
            <span className="font-semibold text-[var(--color-graphite-black)]">
              {formatCompactNumber(total.tomato)}
            </span>
          </span>
          <span className="inline-flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full bg-[#324994]" />
            Padi:{" "}
            <span className="font-semibold text-[var(--color-graphite-black)]">
              {formatCompactNumber(total.rice)}
            </span>
          </span>
          <span>
            Total upload:{" "}
            <span className="font-semibold text-[var(--color-graphite-black)]">
              {formatCompactNumber(total.total)}
            </span>
          </span>
        </div>
      </CardHeader>

      <CardContent className="px-2 pt-4 pb-2 sm:p-6">
        {chartData.length === 0 ? (
          <div className="rounded-[12px] border border-dashed border-[var(--color-cloud-mist)] bg-[var(--color-surface-frost)] px-4 py-8 text-center text-[var(--text-body-sm)] text-[var(--color-smoke-gray)]">
            Belum ada data upload supervisor untuk ditampilkan pada grafik.
          </div>
        ) : (
          <ChartContainer config={chartConfig} className="aspect-auto h-[160px] w-full">
            <BarChart
              accessibilityLayer
              data={chartData}
              margin={{
                left: 0,
                right: 0,
                top: 0,
              }}
            >
              <CartesianGrid vertical={false} />
              <XAxis
                dataKey="date"
                tickLine={false}
                axisLine={false}
                tickMargin={8}
                minTickGap={28}
                tickFormatter={formatDateLabelShort}
              />
              <YAxis allowDecimals={false} tickLine={false} axisLine={false} width={28} />
              <ChartTooltip
                content={
                  <ChartTooltipContent
                    className="w-[170px] bg-[var(--color-canvas-white)]"
                    labelFormatter={(value) => formatDateLabelLong(String(value))}
                  />
                }
              />
              <Bar dataKey="tomato" fill="var(--color-tomato)" radius={[7, 7, 0, 0]} />
              <Bar dataKey="rice" fill="var(--color-rice)" radius={[7, 7, 0, 0]} />
            </BarChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  );
}
