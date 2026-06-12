"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  type ColumnDef,
  flexRender,
  getCoreRowModel,
  getPaginationRowModel,
  useReactTable,
} from "@tanstack/react-table";
import type { Analysis,  AnnotatedBox, ColumnMeta, PredictResult, SummaryTone } from "@/types/types";
import { AlertTriangle, Check, Clock, Warning } from "@/components/Icons";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Pagination,
  PaginationContent,
  PaginationItem,
  PaginationLink,
} from "@/components/ui/pagination";
import SummaryCard from "@/components/moleculs/SummaryCard";
import StatusCharts from "@/components/moleculs/StatusCharts";
import PlantType from "@/components/moleculs/PlantType";
import PlantLabel from "@/components/moleculs/PlantLabel";
import { AverageDayAnalyze } from "@/components/moleculs/AverageDayAnalyze";
import MapComponent from "@/components/map-component";
import {
  buildPlantLabelSummary,
  formatDate,
  getCoordinatePair,
  getErrorMessage,
  statusBadgeClass,
  statusLabel,
} from "@/lib/utils";

const EMPTY_ANALYSES: Analysis[] = [];

async function fetchAnalyses(): Promise<Analysis[]> {
  const res = await fetch("/api/analyses", { cache: "no-store" });
  const data = await res.json();

  if (!res.ok) {
    throw new Error(getErrorMessage(data));
  }

  return Array.isArray(data) ? (data as Analysis[]) : [];
}

export default function ManagerDashboard() {
  const [pagination, setPagination] = useState({
    pageIndex: 0,
    pageSize: 5,
  });

  const analysesQuery = useQuery<Analysis[], Error>({
    queryKey: ["analyses"],
    queryFn: fetchAnalyses,
  });

  const analyses = analysesQuery.data ?? EMPTY_ANALYSES;

  const summary = useMemo(() => {
    const valid = analyses.filter((item) => item.is_valid_input);
    const invalid = analyses.length - valid.length;
    const healthy = valid.filter(
      (item) => (item.result_json as PredictResult).label === "healthy"
    ).length;
    const pending = analyses.filter((item) => (item.annotation_status ?? "pending") === "pending").length;
    const verified = analyses.filter((item) => item.annotation_status === "verified").length;
    const rejected = analyses.filter((item) => item.annotation_status === "rejected").length;
    return { total: analyses.length, valid: valid.length, healthy, invalid, pending, verified, rejected };
  }, [analyses]);

  const summaryItems: Array<{ label: string; value: number; tone: SummaryTone }> = [
    { label: "Total Tanaman", value: summary.total, tone: "blue" },
    { label: "Input Valid", value: summary.valid, tone: "frost" },
    { label: "Daun Sehat", value: summary.healthy, tone: "neutral" },
    { label: "Input Ditolak", value: summary.invalid, tone: "rose" },
  ];

  const statusCounts = {
    verified: summary.verified,
    pending: summary.pending,
    rejected: summary.rejected,
  };

  const plantTypeCounts = useMemo(() => {
    const counts = { rice: 0, tomato: 0 };

    for (const item of analyses) {
      const plantType = item.plant_type ?? (item.result_json as PredictResult).plant_type;

      if (plantType === "rice") {
        counts.rice += 1;
        continue;
      }
      if (plantType === "tomato") {
        counts.tomato += 1;
      }
    }

    return counts;
  }, [analyses]);

  const plantLabelSummary = useMemo(() => buildPlantLabelSummary(analyses), [analyses]);

  const columns = useMemo<ColumnDef<Analysis>[]>(
    () => [
      {
        id: "preview",
        header: "Preview",
        meta: { headClassName: "min-w-[160px]", cellClassName: "min-w-[160px]" } as ColumnMeta,
        cell: ({ row }) => {
          const analysis = row.original;
          const result = analysis.result_json as PredictResult;
          const imageUrl =
            analysis.annotated_image_url ??
            result.annotated_image_url ??
            analysis.image_url ??
            analysis.image_path;

          return (
            <div className="overflow-hidden rounded-[12px] border border-[var(--color-cloud-mist)] bg-[var(--color-surface-frost)]">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={imageUrl}
                alt={analysis.filename}
                className="h-[96px] w-[150px] object-cover"
                loading="lazy"
              />
            </div>
          );
        },
      },
      {
        id: "plant",
        header: "Data Tanaman",
        meta: { headClassName: "min-w-[230px]", cellClassName: "min-w-[230px]" } as ColumnMeta,
        cell: ({ row }) => {
          const analysis = row.original;
          const result = analysis.result_json as PredictResult;
          return (
            <div>
              <p className="font-medium text-[var(--color-graphite-black)]">{analysis.filename}</p>
              <p className="mt-1 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                {analysis.plant_type_label ?? result.plant_type_label ?? "-"}
              </p>
              <p className="mt-1 inline-flex items-center gap-1 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                <Clock className="h-3.5 w-3.5" />
                {formatDate(analysis.created_at)}
              </p>
              {analysis.reviewed_at && (
                <p className="mt-1 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                  Update Label: {formatDate(analysis.reviewed_at)}
                </p>
              )}
            </div>
          );
        },
      },
      {
        id: "location",
        header: "Lokasi (Lat, Lng)",
        meta: { headClassName: "min-w-[220px]", cellClassName: "min-w-[220px]" } as ColumnMeta,
        cell: ({ row }) => {
          const analysis = row.original;
          const coordinate = getCoordinatePair(analysis);
          if (!coordinate) {
            return <p className="text-[var(--text-caption)] text-[var(--color-smoke-gray)]">-</p>;
          }

          const latText = coordinate.latitude.toFixed(6);
          const lngText = coordinate.longitude.toFixed(6);
          const mapsUrl = `https://www.google.com/maps?q=${coordinate.latitude},${coordinate.longitude}`;

          return (
            <div>
              <p className="text-[var(--text-caption)] text-[var(--color-stone-gray)]">
                Lat: <span className="font-medium text-[var(--color-graphite-black)]">{latText}</span>
              </p>
              <p className="text-[var(--text-caption)] text-[var(--color-stone-gray)]">
                Lng: <span className="font-medium text-[var(--color-graphite-black)]">{lngText}</span>
              </p>
              <a
                href={mapsUrl}
                target="_blank"
                rel="noreferrer"
                className="mt-1 inline-flex text-[var(--text-caption)] font-medium text-[#324994] underline"
              >
                Buka peta
              </a>
            </div>
          );
        },
      },
      {
        id: "aiStatus",
        header: "Status Hasil AI",
        meta: { headClassName: "min-w-[300px]", cellClassName: "min-w-[300px]" } as ColumnMeta,
        cell: ({ row }) => {
          const analysis = row.original;
          const result = analysis.result_json as PredictResult;
          const isHealthy = result.label === "healthy";
          const boxes = (analysis.annotated_boxes ?? result.annotated_boxes ?? []) as AnnotatedBox[];
          const confidenceText =
            result.confidence != null ? `${result.confidence.toFixed(1)}%` : "-";

          return (
            <div>
              <span
                className={[
                  "inline-flex items-center gap-1 rounded-full border px-3 py-1 text-[var(--text-caption)]",
                  analysis.is_valid_input
                    ? isHealthy
                      ? "border-[var(--color-cloud-mist)] bg-[var(--color-surface-frost)] text-[var(--color-storm-gray)]"
                      : "border-[var(--color-cloud-mist)] bg-[#f8e8e7] text-[var(--color-action-red)]"
                    : "border-[var(--color-cloud-mist)] bg-[#f8e8e7] text-[var(--color-action-red)]",
                ].join(" ")}
              >
                {analysis.is_valid_input ? (
                  isHealthy ? (
                    <>
                      <Check className="h-3.5 w-3.5" />
                      Sehat
                    </>
                  ) : (
                    <>
                      <Warning className="h-3.5 w-3.5" />
                      Terindikasi Penyakit
                    </>
                  )
                ) : (
                  <>
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Input Ditolak
                  </>
                )}
              </span>
              <p className="mt-2 font-medium text-[var(--color-graphite-black)]">
                {analysis.label_display ?? result.label_display ?? "Tidak Ada Hasil Klasifikasi"}
              </p>
              <p className="mt-1 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                {result.disease_name ? `${result.disease_name} · ` : ""}
                Confidence {confidenceText}
              </p>
              {boxes.length > 0 && (
                <p className="mt-1 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                  {boxes.length} area indikasi terdeteksi
                </p>
              )}
            </div>
          );
        },
      },
      {
        id: "annotation",
        header: "Status Label",
        meta: { headClassName: "min-w-[180px]", cellClassName: "min-w-[180px]" } as ColumnMeta,
        cell: ({ row }) => {
          const annotationStatus = row.original.annotation_status ?? "pending";
          return (
            <span
              className={[
                "inline-flex rounded-full px-3 py-1 text-[var(--text-caption)]",
                statusBadgeClass(annotationStatus),
              ].join(" ")}
            >
              {statusLabel(annotationStatus)}
            </span>
          );
        },
      },
      {
        id: "finalLabel",
        header: "Label Final",
        meta: { headClassName: "min-w-[200px]", cellClassName: "min-w-[200px]" } as ColumnMeta,
        cell: ({ row }) => {
          const analysis = row.original;
          return (
            <div>
              <p className="font-medium text-[var(--color-graphite-black)]">
                {analysis.final_label_display ?? "-"}
              </p>
              {analysis.final_label && analysis.final_label_display !== analysis.final_label && (
                <p className="mt-1 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                  {analysis.final_label}
                </p>
              )}
            </div>
          );
        },
      },
      {
        id: "notes",
        header: "Catatan",
        meta: { headClassName: "min-w-[260px]", cellClassName: "min-w-[260px]" } as ColumnMeta,
        cell: ({ row }) => (
          <p className="text-[var(--text-body-sm)] text-[var(--color-stone-gray)]">
            {row.original.manager_note?.trim() ? row.original.manager_note : "-"}
          </p>
        ),
      },
    ],
    []
  );

  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data: analyses,
    columns,
    getCoreRowModel: getCoreRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    onPaginationChange: setPagination,
    state: {
      pagination,
    },
    initialState: {
      pagination: {
        pageIndex: 0,
        pageSize: 5,
      },
    },
  });

  const pageCount = table.getPageCount();
  const pageIndexes = Array.from({ length: pageCount }, (_, index) => index);

  if (analysesQuery.isLoading) {
    return (
      <div className="flex items-center gap-3 rounded-[var(--radius-card)] bg-[var(--color-canvas-white)] px-5 py-4 text-[var(--text-body-sm)] text-[var(--color-stone-gray)] shadow-[var(--shadow-sm)]">
        <div className="h-5 w-5 animate-spin rounded-full border-2 border-[var(--color-smoke-gray)] border-t-transparent" />
        Memuat data tanaman...
      </div>
    );
  }

  if (analysesQuery.isError) {
    return (
      <div className="rounded-[var(--radius-card)] bg-[var(--color-canvas-white)] p-5 shadow-[var(--shadow-sm)]">
        <div className="flex items-start gap-2">
          <Warning className="mt-0.5 h-5 w-5 shrink-0 text-[var(--color-action-red)]" />
          <p className="text-[var(--text-body-sm)] text-[var(--color-storm-gray)]">
            {analysesQuery.error.message}
          </p>
        </div>
        <Button onClick={() => void analysesQuery.refetch()} variant="ghost" className="mt-4">
          Coba lagi
        </Button>
      </div>
    );
  }

  if (analyses.length === 0) {
    return (
      <div className="flex flex-col gap-4">
        <MapComponent
          analyses={[]}
          title="Peta Lokasi Supervisi"
          description="Setiap titik menunjukkan lokasi saat supervisor melakukan upload dan analisis gambar."
          emptyMessage="Belum ada analisis dengan data lokasi."
        />
        <div className="rounded-[var(--radius-card)] bg-[var(--color-canvas-white)] p-8 text-center shadow-[var(--shadow-sm)]">
          <p className="text-[var(--text-body-sm)] text-[var(--color-stone-gray)]">
            Belum ada data tanaman dari Supervisor.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {summaryItems.map((item) => (
          <SummaryCard key={item.label} label={item.label} value={item.value} tone={item.tone} />
        ))}
      </div>
      <div className="grid lg:grid-cols-3 flex gap-3">
        <StatusCharts
          title="Distribusi Status Label"
          description="Ringkasan progres verifikasi label tanaman dari proses review terbaru."
          counts={statusCounts}
        />
        <PlantType
          title="Distribusi Jenis Tanaman"
          description="Komposisi data tanaman padi dan tomat yang sudah masuk ke dashboard manager."
          counts={plantTypeCounts}
        />
        {/* <div className="lg:col-span-12"> */}

        <AverageDayAnalyze
          analyses={analyses}
          title="Upload Harian Tanaman"
          description="Jumlah foto daun yang diupload supervisor per hari untuk tomat dan padi."
          />
        {/* </div> */}
      </div>
      <PlantLabel
        title="Distribusi Label Padi dan Tomat"
        description="Satu kartu untuk melihat ringkasan label tomat (sehat/sakit) dan distribusi label penyakit padi."
        tomato={plantLabelSummary.tomato}
        rice={plantLabelSummary.rice}
      />
      <MapComponent
        analyses={analyses}
        title="Peta Lokasi Supervisi"
        description="Setiap titik menunjukkan lokasi saat supervisor melakukan upload dan analisis gambar."
        emptyMessage="Belum ada analisis dengan data lokasi."
      />

      <div className="rounded-[var(--radius-card)] bg-[var(--color-canvas-white)] shadow-[var(--shadow-sm)]">
        <Table>
          <TableHeader>
            {table.getHeaderGroups().map((headerGroup) => (
              <TableRow key={headerGroup.id}>
                {headerGroup.headers.map((header) => {
                  const meta = header.column.columnDef.meta as ColumnMeta | undefined;
                  return (
                    <TableHead key={header.id} className={meta?.headClassName}>
                      {header.isPlaceholder
                        ? null
                        : flexRender(header.column.columnDef.header, header.getContext())}
                    </TableHead>
                  );
                })}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {table.getRowModel().rows.map((row) => (
              <TableRow key={row.id}>
                {row.getVisibleCells().map((cell) => {
                  const meta = cell.column.columnDef.meta as ColumnMeta | undefined;
                  return (
                    <TableCell key={cell.id} className={meta?.cellClassName}>
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </TableCell>
                  );
                })}
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <div className="border-t border-[var(--color-cloud-mist)] px-4 py-4">
          <Pagination>
            <PaginationContent className="flex-wrap justify-center">
              {pageIndexes.map((pageIndex) => (
                <PaginationItem key={pageIndex}>
                  <PaginationLink
                    href="#"
                    isActive={pageIndex === table.getState().pagination.pageIndex}
                    onClick={(event) => {
                      event.preventDefault();
                      table.setPageIndex(pageIndex);
                    }}
                  >
                    {pageIndex + 1}
                  </PaginationLink>
                </PaginationItem>
              ))}
            </PaginationContent>
          </Pagination>
        </div>
      </div>
    </div>
  );
}
