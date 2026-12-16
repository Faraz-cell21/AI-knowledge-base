import { StatusBadge } from "../../../components/ui/StatusBadge";
import { documentStatusLabels, type DocumentStatus } from "../api";

const toneByStatus = {
  completed: "success",
  failed: "error",
  pending: "neutral",
  queued: "neutral",
  processing: "progress",
} as const;

export function DocumentStatusBadge({ status }: { status: DocumentStatus }) {
  return <StatusBadge status={toneByStatus[status] ?? "neutral"}>{documentStatusLabels[status] ?? status}</StatusBadge>;
}
