"use client";

import { useMemo } from "react";
import { Bar, BarChart, Cell, XAxis, YAxis } from "recharts";
import type { AnnotationStatus } from "@/types/types";
import { cn, statusLabel } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";

const STATUS_ORDER: AnnotationStatus[] = ["verified", "pending", "rejected"];

const STATUS_COLORS: Record<AnnotationStatus, string> = {
  verified: "var(--color-storm-gray)",
  pending: "#5a82de",
  rejected: "var(--color-action-red)",
};

type StatusChartsProps = {
  title: string;
  description: string;
  counts: Record<AnnotationStatus, number>;
  className?: string;
};

type StatusChartDatum = {
  status: AnnotationStatus;
  total: number;
  fill: string;
};

const chartConfig = {
  total: {
    label: "Jumlah",
  },
  verified: {
    label: statusLabel("verified"),
    color: STATUS_COLORS.verified,
  },
  pending: {
    label: statusLabel("pending"),
    color: STATUS_COLORS.pending,
  },
  rejected: {
    label: statusLabel("rejected"),
    color: STATUS_COLORS.rejected,
  },
} satisfies ChartConfig;

export default function StatusCharts({
  title,
  description,
  counts,
  className,
}: StatusChartsProps) {
  const chartData = useMemo<StatusChartDatum[]>(
    () =>
      STATUS_ORDER.map((status) => ({
        status,
        total: counts[status] ?? 0,
        fill: STATUS_COLORS[status],
      })),
    [counts]
  );

  const totalStatus = useMemo(
    () => chartData.reduce((sum, item) => sum + item.total, 0),
    [chartData]
  );

  return (
    <Card
      className={cn(
        "rounded-[var(--radius-card)] border border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)] py-4 shadow-[var(--shadow-sm)]",
        className
      )}
    >
      <CardHeader className="px-5 pb-0">
        <CardTitle className="text-[var(--text-subheading)] leading-[var(--leading-subheading)] tracking-[var(--tracking-subheading)] text-[var(--color-graphite-black)]">
          {title}
        </CardTitle>
        <CardDescription className="text-[var(--text-body-sm)] text-[var(--color-smoke-gray)]">
          {description}
        </CardDescription>
      </CardHeader>

      <CardContent className="px-5 pb-1">
        <ChartContainer config={chartConfig} className="h-[220px] w-full">
          <BarChart
            accessibilityLayer
            data={chartData}
            layout="vertical"
            margin={{ top: 8, right: 8, left: 8, bottom: 8 }}
          >
            <YAxis
              dataKey="status"
              type="category"
              tickLine={false}
              axisLine={false}
              tickMargin={12}
              width={112}
              tickFormatter={(value) =>
                String(chartConfig[value as AnnotationStatus]?.label ?? value)
              }
            />
            <XAxis
              dataKey="total"
              type="number"
              axisLine={false}
              tickLine={false}
              allowDecimals={false}
            />
            <ChartTooltip
              cursor={false}
              content={<ChartTooltipContent hideLabel nameKey="status" className="bg-white"/>}
            />
            <Bar dataKey="total" radius={8}>
              {chartData.map((item) => (
                <Cell key={item.status} fill={item.fill} />
              ))}
            </Bar>
          </BarChart>
        </ChartContainer>

        <p className="mt-3 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
          Total data status:{" "}
          <span className="font-semibold text-[var(--color-graphite-black)]">
            {totalStatus}
          </span>
        </p>
      </CardContent>
    </Card>
  );
}
