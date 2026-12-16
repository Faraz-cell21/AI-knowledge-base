export type DocumentStatus = "pending" | "queued" | "processing" | "completed" | "failed";

export interface DocumentRecord {
  id: string;
  knowledge_base_id: string;
  original_filename: string;
  mime_type: string;
  file_extension: string;
  file_size_bytes: number;
  status: DocumentStatus;
  page_count: number | null;
  chunk_count: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export const acceptedFiles = ".pdf,.docx,.txt,.md,.json,.csv,.xlsx,.pptx,.html,.htm,.xml,.png,.jpg,.jpeg";

export function fileBody(file: File) {
  const body = new FormData();
  body.set("file", file);
  return body;
}

export function documentsPath(baseId: string) {
  return `/knowledge-bases/${encodeURIComponent(baseId)}/documents`;
}

export function documentLink(document: Pick<DocumentRecord, "knowledge_base_id" | "id">) {
  return `/documents/${document.knowledge_base_id}/${document.id}`;
}

export function isProcessing(status: DocumentStatus) {
  return status === "pending" || status === "queued" || status === "processing";
}

export const documentStatusLabels: Record<DocumentStatus, string> = {
  pending: "Pending",
  queued: "Queued",
  processing: "Processing",
  completed: "Indexed",
  failed: "Failed",
};

const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 });
const date = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" });

export function formatSize(bytes: number) {
  if (bytes < 1024) return `${number.format(bytes)} B`;
  if (bytes < 1024 ** 2) return `${number.format(bytes / 1024)} KiB`;
  return `${number.format(bytes / 1024 ** 2)} MiB`;
}

export function formatDate(value: string) {
  return date.format(new Date(value));
}
