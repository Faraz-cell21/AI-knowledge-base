import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Download, FileText, RotateCcw, Trash2 } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { ErrorText } from "../../../components/ui/ErrorText";
import { PageHeader } from "../../../components/ui/PageHeader";
import { QueryError } from "../../../components/ui/QueryError";
import { buttonStyle } from "../../../components/ui/controls";
import { json } from "../../../lib/api";
import { WorkspaceAccess } from "../../auth/WorkspaceAccess";
import type { WorkspaceSession } from "../../auth/session";
import { useWorkspaceSession } from "../../auth/useWorkspaceSession";
import { documentsPath, fileBody, formatDate, formatSize, isProcessing, type DocumentRecord } from "../api";
import { DocumentPreview } from "../components/DocumentPreview";
import { DocumentStatusBadge } from "../components/DocumentStatusBadge";
import { FileForm } from "../components/FileForm";

function DocumentDetail({ session, baseId, documentId }: {
  session: WorkspaceSession;
  baseId: string;
  documentId: string;
}) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const back = `/documents?base=${encodeURIComponent(baseId)}`;
  const path = `${documentsPath(baseId)}/${encodeURIComponent(documentId)}`;
  const key = [session.id, "documents", baseId, "detail", documentId];
  const detail = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => session.request<DocumentRecord>(path, { signal }),
    refetchInterval: (query) => query.state.data && isProcessing(query.state.data.status) ? 3000 : false,
  });
  const refreshSummaries = () => {
    void client.invalidateQueries({ queryKey: [session.id, "documents", baseId, "list"] });
    void client.invalidateQueries({ queryKey: [session.id, "dashboard"] });
  };
  const update = useMutation({
    mutationFn: (file?: File) => file
      ? session.request<DocumentRecord>(path, { method: "PUT", body: fileBody(file) })
      : session.request<DocumentRecord>(`${path}/retry`, { method: "POST" }),
    onSuccess: async (document) => {
      await client.cancelQueries({ queryKey: key });
      client.setQueryData(key, document);
      refreshSummaries();
    },
  });
  const remove = useMutation({
    mutationFn: () => session.request<void>(path, { method: "DELETE" }),
    onSuccess: () => {
      refreshSummaries();
      client.removeQueries({ queryKey: key });
      client.removeQueries({ queryKey: [session.id, "document-preview", path] });
    },
  });
  const download = useMutation({
    mutationFn: async (filename: string) => {
      const blob = await session.request<Blob>(`${path}/download`, {}, "blob");
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      anchor.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    },
  });
  const summarize = useMutation({
    mutationFn: (filename: string) => session.request<{ id: string }>("/conversations", json("POST", {
      title: `Summary of ${filename}`.slice(0, 200), knowledge_base_ids: [baseId],
    })),
    onSuccess: (conversation, filename) => void navigate(`/chat?conversation=${conversation.id}`, {
      state: { summaryDocument: { id: documentId, filename } },
    }),
  });
  const record = detail.data;
  const busy = update.isPending || remove.isPending || download.isPending || summarize.isPending;
  const metadata = record ? [
    ["Size", formatSize(record.file_size_bytes)],
    ["Type", record.mime_type],
    ["Indexed chunks", record.chunk_count.toLocaleString()],
    ["Added", formatDate(record.created_at)],
    ...(record.page_count == null ? [] : [["Pages", record.page_count.toLocaleString()]]),
  ] : [];

  return (
    <>
      <Link className="mb-4 inline-flex items-center gap-2 text-sm text-brand hover:underline" to={back}>
        <ArrowLeft size={16} /> Back to documents
      </Link>
      <PageHeader title="Document details" description="Review processing status and inspect the indexed content." />
      <div className="grid min-w-0 gap-5">
        {detail.isPending && <p role="status" className="text-sm text-muted">Loading document…</p>}
        {detail.error && <QueryError error={detail.error} retry={() => void detail.refetch()} />}
        {record && !detail.error && (
          <>
            <section className="grid gap-4 panel p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent-soft text-accent-ink"><FileText size={20} aria-hidden="true" /></span>
                  <h2 className="min-w-0 text-lg font-semibold [overflow-wrap:anywhere]">{record.original_filename}</h2>
                </div>
                <DocumentStatusBadge status={record.status} />
              </div>
              <dl className="grid gap-4 rounded-xl border border-line bg-nav p-4 sm:grid-cols-2 xl:grid-cols-3">
                {metadata.map(([label, value]) => (
                  <div key={label} className="min-w-0">
                    <dt className="text-xs text-muted">{label}</dt>
                    <dd className="mt-1 text-sm text-ink [overflow-wrap:anywhere]">{value}</dd>
                  </div>
                ))}
              </dl>
              {record.error_message && <p role="alert" className="text-sm text-danger [overflow-wrap:anywhere]">{record.error_message}</p>}
              {isProcessing(record.status) && <p role="status" className="text-sm text-muted">Processing status updates automatically.</p>}
              <ErrorText error={download.error ?? remove.error ?? summarize.error} />
              {update.variables === undefined && <ErrorText error={update.error} />}
              <div className="flex flex-wrap gap-2">
                {record.status === "completed" && record.chunk_count > 0 && (
                  <button className={buttonStyle} disabled={busy} onClick={() => summarize.mutate(record.original_filename)}>
                    <FileText size={16} /> {summarize.isPending ? "Opening chat…" : "Summarize in chat"}
                  </button>
                )}
                <button className={buttonStyle} disabled={busy} onClick={() => download.mutate(record.original_filename)}>
                  <Download size={16} /> {download.isPending ? "Downloading…" : "Download original"}
                </button>
                {record.status === "failed" && (
                  <button className={buttonStyle} disabled={busy} onClick={() => update.mutate(undefined)}>
                    <RotateCcw size={16} /> Retry ingestion
                  </button>
                )}
                <button className={`${buttonStyle} text-danger`} disabled={busy} onClick={() => {
                  if (window.confirm(`Delete “${record.original_filename}”?`)) remove.mutate(undefined, { onSuccess: () => void navigate(back, { replace: true }) });
                }}><Trash2 size={16} /> Delete document</button>
              </div>
            </section>
            {record.status === "completed" && <DocumentPreview key={record.updated_at} session={session} path={path} version={record.updated_at} />}
            <FileForm label="Replace document" inputLabel="Replacement file" pending={update.isPending && update.variables !== undefined} disabled={busy} error={update.variables ? update.error : null} onFile={(file, reset) => {
              if (window.confirm(`Replace “${record.original_filename}” and process the new file?`)) update.mutate(file, { onSuccess: reset });
            }} />
          </>
        )}
      </div>
    </>
  );
}

export function DocumentDetailPage() {
  const { baseId, documentId } = useParams();
  const { session, setSession } = useWorkspaceSession();
  if (session && baseId && documentId) {
    return <DocumentDetail key={`${session.id}/${baseId}/${documentId}`} session={session} baseId={baseId} documentId={documentId} />;
  }
  return (
    <>
      <PageHeader title="Document details" description="Sign in to review this document." />
      <WorkspaceAccess icon={FileText} title="Inspect a document" onSignIn={setSession} features={[
        "Check processing status and document details.",
        "Review extracted content when indexing is complete.",
        "Download the original file from your library.",
      ]} />
    </>
  );
}
