"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  type ColumnDef,
  flexRender,
  getCoreRowModel,
  getPaginationRowModel,
  useReactTable,
} from "@tanstack/react-table";
import type {
  Analysis,
  AnnotatedBox,
  AnnotationStatus,
  ColumnMeta,
  NoteState,
  PredictResult,
  ReviewState,
  SummaryTone,
} from "@/types/types";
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import SummaryCard from "@/components/moleculs/SummaryCard";
import StatusCharts from "@/components/moleculs/StatusCharts";
import PlantType from "@/components/moleculs/PlantType";
import PlantLabel from "@/components/moleculs/PlantLabel";
import { AverageDayAnalyze } from "@/components/moleculs/AverageDayAnalyze";
import {
  buildPlantLabelSummary,
  formatDate,
  getCoordinatePair,
  getErrorMessage,
  getLabelOptions,
  statusBadgeClass,
  statusLabel,
  toReviewState,
} from "@/lib/utils";
import { Textarea } from "@/components/ui/textarea";

const EMPTY_ANALYSES: Analysis[] = [];
const EMPTY_FINAL_LABEL_VALUE = "__none__";


async function fetchAnalyses(): Promise<Analysis[]> {
  const res = await fetch("/api/analyses", { cache: "no-store" });
  const data = await res.json();

  if (!res.ok) {
    throw new Error(getErrorMessage(data));
  }

  return Array.isArray(data) ? (data as Analysis[]) : [];
}


export default function AgronomistDashboard() {
  const queryClient = useQueryClient();
  const analysesQuery = useQuery<Analysis[], Error>({
    queryKey: ["analyses"],
    queryFn: fetchAnalyses,
  });

  const analyses = analysesQuery.data ?? EMPTY_ANALYSES;

  const noteDraftsRef = useRef<Record<string, string>>({});

  const [notes, setNotes] = useState<Record<string, NoteState>>({});
  const [reviews, setReviews] = useState<Record<string, ReviewState>>({});

  useEffect(() => {
    if (analyses.length === 0) return;

    setNotes((prev) => {
      const next = { ...prev };
      for (const item of analyses) {
        if (!next[item.id]) {
          next[item.id] = {
            value: item.manager_note ?? "",
            status: "idle",
            error: null,
          };
        }
        if (noteDraftsRef.current[item.id] == null) {
          noteDraftsRef.current[item.id] = item.manager_note ?? "";
        }
      }
      return next;
    });

    setReviews((prev) => {
      const next = { ...prev };
      for (const item of analyses) {
        if (!next[item.id]) next[item.id] = toReviewState(item);
      }
      return next;
    });
  }, [analyses]);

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
    { label: "Total Analisis", value: summary.total, tone: "blue" },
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

  function updateNoteValue(analysisId: string, value: string) {
    setNotes((prev) => ({
      ...prev,
      [analysisId]: {
        value,
        status: prev[analysisId]?.status === "saved" ? "idle" : (prev[analysisId]?.status ?? "idle"),
        error: null,
      },
    }));
  }

  async function saveNote(analysisId: string) {
    const current = notes[analysisId];
    if (!current) return;

    const draftValue = noteDraftsRef.current[analysisId] ?? current.value;

    setNotes((prev) => ({
      ...prev,
      [analysisId]: {
        ...prev[analysisId],
        status: "saving",
        error: null,
      },
    }));

    try {
      const res = await fetch(`/api/analyses/${analysisId}/note`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ note: draftValue.trim() }),
      });
      const data = await res.json();

      if (!res.ok) {
        setNotes((prev) => ({
          ...prev,
          [analysisId]: {
            ...prev[analysisId],
            status: "error",
            error: getErrorMessage(data),
          },
        }));
        return;
      }

      const trimmedNote = draftValue.trim();
      queryClient.setQueryData<Analysis[]>(["analyses"], (prev = []) =>
        prev.map((item) => (item.id === analysisId ? { ...item, manager_note: trimmedNote } : item))
      );

      noteDraftsRef.current[analysisId] = trimmedNote;

      setNotes((prev) => ({
        ...prev,
        [analysisId]: {
          ...prev[analysisId],
          status: "saved",
          error: null,
        },
      }));
    } catch {
      setNotes((prev) => ({
        ...prev,
        [analysisId]: {
          ...prev[analysisId],
          status: "error",
          error: "Tidak dapat terhubung ke server.",
        },
      }));
    }
  }

  async function updateReviewField(
    analysisId: string,
    patch: Partial<Pick<ReviewState, "annotationStatus" | "finalLabel">>
  ) {
    setReviews((prev) => ({
      ...prev,
      [analysisId]: {
        ...(prev[analysisId] ?? {
          annotationStatus: "pending",
          finalLabel: "",
          status: "idle",
          error: null,
        }),
        ...patch,
        status: "idle",
        error: null,
      },
    }));
  }

  async function saveReview(analysisId: string) {
    const current = reviews[analysisId];
    if (!current) return;

    setReviews((prev) => ({
      ...prev,
      [analysisId]: {
        ...prev[analysisId],
        status: "saving",
        error: null,
      },
    }));

    try {
      const res = await fetch(`/api/analyses/${analysisId}/review`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          annotation_status: current.annotationStatus,
          final_label: current.finalLabel.trim() || null,
        }),
      });
      const data = await res.json();

      if (!res.ok) {
        setReviews((prev) => ({
          ...prev,
          [analysisId]: {
            ...prev[analysisId],
            status: "error",
            error: getErrorMessage(data),
          },
        }));
        return;
      }

      queryClient.setQueryData<Analysis[]>(["analyses"], (prev = []) =>
        prev.map((item) =>
          item.id === analysisId
            ? {
                ...item,
                annotation_status: data.annotation_status as AnnotationStatus,
                final_label: data.final_label ?? null,
                final_label_display: data.final_label_display ?? null,
                reviewed_at: data.reviewed_at ?? null,
              }
            : item
        )
      );

      setReviews((prev) => ({
        ...prev,
        [analysisId]: {
          ...prev[analysisId],
          annotationStatus: (data.annotation_status as AnnotationStatus) ?? current.annotationStatus,
          finalLabel: data.final_label ?? "",
          status: "saved",
          error: null,
        },
      }));
    } catch {
      setReviews((prev) => ({
        ...prev,
        [analysisId]: {
          ...prev[analysisId],
          status: "error",
          error: "Tidak dapat terhubung ke server.",
        },
      }));
    }
  }

  const columns: ColumnDef<Analysis>[] = [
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
        id: "sampleInfo",
        header: "Info Sampel",
        meta: { headClassName: "min-w-[200px]", cellClassName: "min-w-[200px]" } as ColumnMeta,
        cell: ({ row }) => {
          const analysis = row.original;
          const result = analysis.result_json as PredictResult;
          return (
            <div>
              <p className="font-medium text-[var(--color-graphite-black)]">{analysis.filename}</p>
              <p className="mt-1 inline-flex items-center gap-1 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                <Clock className="h-3.5 w-3.5" />
                {formatDate(analysis.created_at)}
              </p>
              <p className="mt-1 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                {analysis.plant_type_label ?? result.plant_type_label ?? "-"}
              </p>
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
        id: "aiResult",
        header: "Hasil AI",
        meta: { headClassName: "min-w-[260px]", cellClassName: "min-w-[260px]" } as ColumnMeta,
        cell: ({ row }) => {
          const analysis = row.original;
          const result = analysis.result_json as PredictResult;
          const isHealthy = result.label === "healthy";
          const confidenceText =
            result.confidence != null ? `${result.confidence.toFixed(1)}%` : "-";
          const boxes = (analysis.annotated_boxes ?? result.annotated_boxes ?? []) as AnnotatedBox[];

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
                {boxes.length > 0 ? ` · ${boxes.length} area` : ""}
              </p>
              <p className="mt-1 line-clamp-2 text-[var(--text-caption)] text-[var(--color-stone-gray)]">
                {result.description}
              </p>
            </div>
          );
        },
      },
      {
        id: "annotationStatus",
        header: "Status Anotasi",
        meta: { headClassName: "min-w-[170px]", cellClassName: "min-w-[170px]" } as ColumnMeta,
        cell: ({ row }) => {
          const analysis = row.original;
          const reviewState = reviews[analysis.id] ?? toReviewState(analysis);
          const reviewDisabled = !analysis.is_valid_input;

          return (
            <div>
              <Select
                value={reviewState.annotationStatus}
                onValueChange={(value) =>
                  updateReviewField(analysis.id, {
                    annotationStatus: value as AnnotationStatus,
                  })
                }
                disabled={reviewState.status === "saving" || reviewDisabled}
              >
                <SelectTrigger className="w-full rounded-[var(--radius-button)] border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)] text-[var(--text-body-sm)] text-[var(--color-storm-gray)] shadow-none focus-visible:border-[var(--color-cloud-mist)] focus-visible:ring-0 disabled:cursor-not-allowed disabled:opacity-60">
                  <SelectValue placeholder="Pilih status..." />
                </SelectTrigger>
                <SelectContent className="overflow-hidden rounded-[14px] border border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)] p-1.5 text-[var(--color-storm-gray)] shadow-[0px_16px_32px_rgba(24,23,23,0.12)] backdrop-blur-sm">
                  <SelectItem value="pending">Pending</SelectItem>
                  <SelectItem value="verified">Verified</SelectItem>
                  <SelectItem value="rejected">Rejected</SelectItem>
                </SelectContent>
              </Select>
              <span
                className={[
                  "mt-2 inline-flex rounded-full px-3 py-1 text-[var(--text-caption)]",
                  statusBadgeClass(reviewState.annotationStatus),
                ].join(" ")}
              >
                {statusLabel(reviewState.annotationStatus)}
              </span>
              {analysis.reviewed_at && (
                <p className="mt-2 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                  {formatDate(analysis.reviewed_at)}
                </p>
              )}
            </div>
          );
        },
      },
      {
        id: "finalLabel",
        header: "Label Final",
        meta: { headClassName: "min-w-[200px]", cellClassName: "min-w-[200px]" } as ColumnMeta,
        cell: ({ row }) => {
          const analysis = row.original;
          const reviewState = reviews[analysis.id] ?? toReviewState(analysis);
          const reviewDisabled = !analysis.is_valid_input;
          const labelOptions = getLabelOptions(analysis);

          return (
            <div>
              <Select
                value={reviewState.finalLabel || EMPTY_FINAL_LABEL_VALUE}
                onValueChange={(value) =>
                  updateReviewField(analysis.id, {
                    finalLabel: value === EMPTY_FINAL_LABEL_VALUE ? "" : value,
                  })
                }
                disabled={
                  reviewState.status === "saving" ||
                  reviewDisabled ||
                  reviewState.annotationStatus === "rejected"
                }
              >
                <SelectTrigger className="w-full rounded-[var(--radius-button)] border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)] text-[var(--text-body-sm)] text-[var(--color-storm-gray)] shadow-none focus-visible:border-[var(--color-cloud-mist)] focus-visible:ring-0 disabled:cursor-not-allowed disabled:opacity-60">
                  <SelectValue placeholder="Pilih label final..." />
                </SelectTrigger>
                <SelectContent className="overflow-hidden rounded-[14px] border border-[var(--color-cloud-mist)] bg-[var(--color-canvas-white)] p-1.5 text-[var(--color-storm-gray)] shadow-[0px_16px_32px_rgba(24,23,23,0.12)] backdrop-blur-sm">
                  <SelectItem value={EMPTY_FINAL_LABEL_VALUE}>Pilih label final...</SelectItem>
                  {labelOptions.map((option) => (
                    <SelectItem key={`${analysis.id}-${option.value}`} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {analysis.final_label_display && (
                <p className="mt-2 text-[var(--text-caption)] text-[var(--color-smoke-gray)]">
                  Saat ini: {analysis.final_label_display}
                </p>
              )}
            </div>
          );
        },
      },
      {
        id: "notes",
        header: "Catatan Agronomist",
        meta: { headClassName: "min-w-[280px]", cellClassName: "min-w-[280px]" } as ColumnMeta,
        cell: ({ row }) => {
          const analysis = row.original;
          const noteState = notes[analysis.id] ?? { value: "", status: "idle", error: null };

          return (
            <div>
              <Textarea
                defaultValue={noteDraftsRef.current[analysis.id] ?? noteState.value}
                onChange={(event) => {
                  noteDraftsRef.current[analysis.id] = event.target.value;
                }}
                onBlur={(event) => updateNoteValue(analysis.id, event.target.value)}
                placeholder="Catatan evaluasi agronomist"
                className="min-h-[120px]"
              />

            </div>
          );
        },
      },
      {
        id: "actions",
        header: "Aksi",
        meta: { headClassName: "min-w-[220px]", cellClassName: "min-w-[220px]" } as ColumnMeta,
        cell: ({ row }) => {
          const analysis = row.original;
          const reviewState = reviews[analysis.id] ?? toReviewState(analysis);
          const noteState = notes[analysis.id] ?? { value: "", status: "idle", error: null };
          const reviewDisabled = !analysis.is_valid_input;

          return (
            <div className="flex flex-col gap-2">
              <Button
                onClick={() => void saveReview(analysis.id)}
                disabled={reviewState.status === "saving" || reviewDisabled}
                className="w-full"
              >
                {reviewState.status === "saving" ? "Menyimpan..." : "Simpan Label"}
              </Button>
              <Button
                onClick={() => void saveNote(analysis.id)}
                disabled={noteState.status === "saving"}
                variant="secondary"
                className="w-full"
              >
                {noteState.status === "saving" ? "Menyimpan..." : "Simpan Catatan"}
              </Button>
              {reviewDisabled && (
                <p className="text-[var(--text-caption)] text-[var(--color-action-red)]">
                  Input ditolak.
                </p>
              )}
              {reviewState.error && (
                <p className="text-[var(--text-caption)] text-[var(--color-action-red)]">
                  {reviewState.error}
                </p>
              )}
              {reviewState.status === "saved" && (
                <p className="text-[var(--text-caption)] text-[var(--color-storm-gray)]">
                  Label tersimpan.
                </p>
              )}
              {noteState.status === "saved" && (
                <p className="text-[var(--text-caption)] text-[var(--color-storm-gray)]">
                  Catatan tersimpan.
                </p>
              )}
            </div>
          );
        },
      },
    ];

  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data: analyses,
    columns,
    getCoreRowModel: getCoreRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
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
        Memuat data analisis...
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
      <div className="rounded-[var(--radius-card)] bg-[var(--color-canvas-white)] p-8 text-center shadow-[var(--shadow-sm)]">
        <p className="text-[var(--text-body-sm)] text-[var(--color-stone-gray)]">
          Belum ada data analisis dari Supervisor.
        </p>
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
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-6">
        <div className="lg:col-span-2">
          <StatusCharts
            title="Distribusi Status Labeling"
            description="Pantau jumlah data yang sudah terverifikasi, masih pending, dan ditolak oleh agronomist."
            counts={statusCounts}
          />
        </div>
        <div className="lg:col-span-2">
          <PlantType
            title="Distribusi Jenis Tanaman"
            description="Perbandingan jumlah sampel tanaman padi dan tomat yang masuk ke proses labeling."
            counts={plantTypeCounts}
          />
        </div>
        <div className="lg:col-span-2">
          <AverageDayAnalyze
            analyses={analyses}
            title="Upload Harian Tanaman"
            description="Rekap upload supervisor per hari untuk kategori tomat dan padi."
          />
        </div>
      </div>
          <PlantLabel
            title="Distribusi Label Padi dan Tomat"
            description="Satu kartu ringkasan untuk memantau label tomat (sehat/sakit) dan distribusi label penyakit padi."
            tomato={plantLabelSummary.tomato}
            rice={plantLabelSummary.rice}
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
