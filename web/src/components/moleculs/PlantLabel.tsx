"use client";

import { useMemo } from "react";
import { Cell, Pie, PieChart, PolarAngleAxis, PolarGrid, Radar, RadarChart } from "recharts";
import type { PlantLabelRiceSummary, PlantLabelTomatoSummary } from "@/lib/utils";
import { cn } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";

type PlantLabelProps = {
  title: string;
  description: string;
  tomato: PlantLabelTomatoSummary;
  rice: PlantLabelRiceSummary;
  className?: string;
};

type PlantLabelTomatProps = {
  counts: PlantLabelTomatoSummary;
};

type PlantLabelPadiProps = {
  data: PlantLabelRiceSummary;
};

const tomatoChartConfig = {
  total: { label: "Jumlah" },
  healthy: { label: "Sehat", color: "#5a82de" },
  sick: { label: "Sakit", color: "var(--color-action-red)" },
} satisfies ChartConfig;

const riceChartConfig = {
  total: { label: "Jumlah" },
} satisfies ChartConfig;

export function PlantLabelTomat({ counts }: PlantLabelTomatProps) {
  const chartData = useMemo(
    () => [
      { key: "healthy", label: "Sehat", total: counts.healthy, fill: "#5a82de" },
      { key: "sick", label: "Sakit", total: counts.sick, fill: "var(--color-action-red)" },
    ],
    [counts.healthy, counts.sick]
  );

  const totalTomat = counts.healthy + counts.sick;

  return (
    <div className="rounded-[14px] border border-[var(--color-cloud-mist)] bg-[var(--color-surface-frost)] p-4">

      <ChartContainer config={tomatoChartConfig} className="mx-auto h-[190px] w-full max-w-[280px]">
        <PieChart>
          <ChartTooltip
            cursor={false}
            content={<ChartTooltipContent hideLabel nameKey="key" className="bg-white"/>}
          />
          <Pie
            data={chartData}
            dataKey="total"
            nameKey="label"
            innerRadius={46}
            outerRadius={76}
            strokeWidth={0}
            label
          >
            {chartData.map((item) => (
              <Cell key={item.key} fill={item.fill} />
            ))}
          </Pie>
        </PieChart>
      </ChartContainer>

      <div className="flex justify-center gap-2">
        {chartData.map((item) => (
          <div
            key={item.key}
            className="rounded-[10px] borde px-3 py-2"
          >
            <p className="flex items-center gap-2">
              <span
                className="inline-block h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: item.fill }}
              />
              {item.label}
            </p>
          </div>
        ))}
      </div>
      <p className="mt-3 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
        Total Kondisi Tanaman Tomat:{" "}
        <span className="font-semibold text-[var(--color-graphite-black)]">
          {totalTomat}
        </span>
      </p>
    </div>
  );
}

export function PlantLabelPadi({ data }: PlantLabelPadiProps) {
  const chartData = useMemo(
    () => (data.length > 0 ? data : [{ key: "empty", label: "Belum ada data", total: 0 }]),
    [data]
  );

  return (
    <div className="rounded-[14px] border border-[var(--color-cloud-mist)] bg-[var(--color-surface-frost)]">

      <ChartContainer config={riceChartConfig} className="mx-auto h-[290px] w-full max-w-[320px]">
        <RadarChart data={chartData} outerRadius="72%">
          <ChartTooltip cursor={false} content={<ChartTooltipContent indicator="line" className="bg-white"/>} />
          <PolarAngleAxis
            dataKey="label"
            tick={{ fill: "var(--color-smoke-gray)", fontSize: 10 }}
          />
          <PolarGrid />
          <Radar
            dataKey="total"
            stroke="var(--color-action-red)"
            fill="var(--color-action-red)"
            fillOpacity={0.22}
            dot={{ r: 3, fill: "var(--color-action-red)" }}
          />
        </RadarChart>
      </ChartContainer>

      {/* <div className="mt-2 max-h-[122px] space-y-1 overflow-auto pr-1">
        {data.length === 0 ? (
          <p className="text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
            Belum ada data label padi.
          </p>
        ) : (
          data.map((item) => (
            <div key={item.key} className="flex items-center justify-between text-[var(--text-caption)]">
              <span className="text-[var(--color-smoke-gray)]">{item.label}</span>
              <span className="font-semibold text-[var(--color-graphite-black)]">{item.total}</span>
            </div>
          ))
        )}
      </div> */}
    </div>
  );
}

export default function PlantLabel({ title, description, tomato, rice, className }: PlantLabelProps) {
  return (
    <Card
      className={cn(
        "rounded-[var(--radius-card)] border border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)] py-4 shadow-[var(--shadow-sm)]",
        className
      )}
    >
      <CardHeader className="px-5 pb-1">
        <CardTitle className="text-[var(--text-subheading)] leading-[var(--leading-subheading)] tracking-[var(--tracking-subheading)] text-[var(--color-graphite-black)]">
          {title}
        </CardTitle>
        <CardDescription className="text-[var(--text-body-sm)] text-[var(--color-smoke-gray)]">
          {description}
        </CardDescription>
      </CardHeader>

      <CardContent className="px-5 pb-2">
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          <PlantLabelTomat counts={tomato} />
          <PlantLabelPadi data={rice} />
        </div>
      </CardContent>
    </Card>
  );
}
