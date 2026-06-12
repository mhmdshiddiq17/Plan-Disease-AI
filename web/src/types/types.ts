export interface AnnotatedBox {
  x: number;
  y: number;
  w: number;
  h: number;
  score?: number;
}

export type SummaryTone =
  | "blue"
  | "frost"
  | "neutral"
  | "rose"
  | "mist"
  | "blueSoft"
  | "redSoft";

export type AnnotationStatus = "pending" | "verified" | "rejected";

export interface LabelOption {
  value: string;
  label: string;
}

export interface PredictResult {
  filename: string;
  is_valid_input: boolean;
  plant_type: "tomato" | "rice" | null;
  plant_type_label: string | null;
  plant_type_confidence?: number;
  label: string | null;
  label_display: string | null;
  disease_name: string | null;
  confidence: number | null;
  raw_score: number | Record<string, number> | null;
  description: string;
  green_ratio?: number;
  annotated_boxes?: AnnotatedBox[];
  annotated_image_url?: string | null;
  latitude?: number | null;
  longitude?: number | null;
}

export interface Analysis {
  id: string;
  filename: string;
  image_path: string;
  image_url?: string;
  annotated_image_path?: string | null;
  annotated_image_url?: string | null;
  annotated_boxes?: AnnotatedBox[];
  plant_type: string | null;
  plant_type_label?: string | null;
  label: string | null;
  label_display: string | null;
  disease_name: string | null;
  confidence: number | null;
  is_valid_input: boolean;
  result_json: PredictResult;
  manager_note: string | null;
  annotation_status: AnnotationStatus;
  final_label: string | null;
  final_label_display?: string | null;
  reviewed_at?: string | null;
  allowed_final_labels?: LabelOption[];
  latitude?: number | null;
  longitude?: number | null;
  created_at: string;
}

export type SaveStatus = "idle" | "saving" | "saved" | "error";

export type NoteState = {
  value: string;
  status: SaveStatus;
  error: string | null;
};

export type ReviewState = {
  annotationStatus: AnnotationStatus;
  finalLabel: string;
  status: SaveStatus;
  error: string | null;
};

export type ColumnMeta = {
  headClassName?: string;
  cellClassName?: string;
};
