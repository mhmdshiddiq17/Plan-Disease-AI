"use client";

import { useMemo } from "react";
import { Cell, Pie, PieChart } from "recharts";
import { cn } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";

const PLANT_TYPE_COLORS = {
  rice: "#5a82de",
  tomato: "var(--color-action-red)",
} as const;

type PlantTypeKey = keyof typeof PLANT_TYPE_COLORS;

type PlantTypeChartProps = {
  title: string;
  description: string;
  counts: Record<PlantTypeKey, number>;
  className?: string;
};

type PlantTypeDatum = {
  key: PlantTypeKey;
  name: string;
  total: number;
  fill: string;
};

const chartConfig = {
  total: {
    label: "Jumlah",
  },
  rice: {
    label: "Padi",
    color: PLANT_TYPE_COLORS.rice,
  },
  tomato: {
    label: "Tomat",
    color: PLANT_TYPE_COLORS.tomato,
  },
} satisfies ChartConfig;

export default function PlantType({
  title,
  description,
  counts,
  className,
}: PlantTypeChartProps) {
  const chartData = useMemo<PlantTypeDatum[]>(
    () => [
      { key: "rice", name: "Padi", total: counts.rice ?? 0, fill: PLANT_TYPE_COLORS.rice },
      { key: "tomato", name: "Tomat", total: counts.tomato ?? 0, fill: PLANT_TYPE_COLORS.tomato },
    ],
    [counts.rice, counts.tomato]
  );

  const totalPlants = useMemo(
    () => chartData.reduce((total, item) => total + item.total, 0),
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

      <CardContent className="px-5 pb-2">
        <ChartContainer config={chartConfig} className="mx-auto h-auto w-full max-w-[310px]">
          <PieChart>
            <ChartTooltip
              cursor={false}
              content={<ChartTooltipContent hideLabel nameKey="key" className="bg-white"/>}
              
            />
            <Pie
              data={chartData}
              dataKey="total"
              nameKey="name"
              innerRadius={52}
              outerRadius={86}
              strokeWidth={0}
              label
            >
              {chartData.map((item) => (
                <Cell key={item.key} fill={item.fill} />
              ))}
            </Pie>
          </PieChart>
        </ChartContainer>

        <div className="mt-1 flex justify-center gap-3">
          {chartData.map((item) => (
            <div
              key={item.key}
              className="px-3 py-2"
            >
              <p className="flex items-center justify-content gap-2">
                <span
                  className="inline-block h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: item.fill }}
                />
                {item.name}
              </p>
            </div>
          ))}
        </div>

        <p className="mt-3 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
          Total sampel tanaman:{" "}
          <span className="font-semibold text-[var(--color-graphite-black)]">
            {totalPlants}
          </span>
        </p>
      </CardContent>
    </Card>
  );
}
