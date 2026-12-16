import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, Upload } from "lucide-react";
import { useId, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { EmptyState } from "../../../components/ui/EmptyState";
import { PageHeader } from "../../../components/ui/PageHeader";
import { Pagination } from "../../../components/ui/Pagination";
import { QueryError } from "../../../components/ui/QueryError";
import { buttonStyle, inputStyle, primaryStyle } from "../../../components/ui/controls";
import type { Page } from "../../../types/api";
import { WorkspaceAccess } from "../../auth/WorkspaceAccess";
import type { WorkspaceSession } from "../../auth/session";
import { useWorkspaceSession } from "../../auth/useWorkspaceSession";
import { useKnowledgeBaseOptions, type KnowledgeBase } from "../../knowledge-bases/api";
import { documentLink, documentsPath, fileBody, formatDate, formatSize, isProcessing, type DocumentRecord } from "../api";
import { DocumentStatusBadge } from "../components/DocumentStatusBadge";
import { FileForm } from "../components/FileForm";

function DocumentList({ session, baseId, scope, startWithUpload }: {
  session: WorkspaceSession;
  baseId: string;
  scope: ReactNode;
  startWithUpload: boolean;
}) {
  const [page, setPage] = useState(1);
  const [showUpload, setShowUpload] = useState(startWithUpload);
  const uploadId = useId();
  const client = useQueryClient();
  const path = documentsPath(baseId);
  const key = [session.id, "documents", baseId];
  const documents = useQuery({
    queryKey: [...key, "list", page],
    queryFn: ({ signal }) => session.request<Page<DocumentRecord>>(`${path}?page=${page}`, { signal }),
    refetchInterval: (query) => query.state.data?.items.some(({ status }) => isProcessing(status)) ? 3000 : false,
  });
  const upload = useMutation({
    mutationFn: (file: File) => session.request<DocumentRecord>(path, { method: "POST", body: fileBody(file) }),
    onSuccess: () => {
      setPage(1);
      void client.invalidateQueries({ queryKey: key });
      void client.invalidateQueries({ queryKey: [session.id, "dashboard"] });
    },
  });

  return (
    <section aria-labelledby="document-list-heading" className="panel grid min-w-0 gap-4 p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="document-list-heading" className="flex items-center gap-2 text-sm font-semibold">
          <FileText size={17} aria-hidden="true" />
          Document library
          {documents.data && <span className="text-xs font-normal text-muted">({documents.data.total.toLocaleString()})</span>}
        </h2>
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          {scope}
          <button
            type="button"
            className={primaryStyle}
            aria-expanded={showUpload}
            aria-controls={uploadId}
            disabled={upload.isPending}
            onClick={() => setShowUpload(!showUpload)}
          >
            <Upload size={14} aria-hidden="true" />
            {showUpload ? "Hide upload" : "Upload document"}
          </button>
        </div>
      </div>
      <div id={uploadId} hidden={!showUpload}>
        <FileForm label="Upload document" inputLabel="File to upload" pending={upload.isPending} error={upload.error} onFile={(file, reset) => upload.mutate(file, { onSuccess: reset })} />
      </div>
      {upload.isSuccess && <p role="status" className="text-sm text-brand">Uploaded {upload.data.original_filename}. Processing status updates automatically.</p>}
      {documents.isPending && <p role="status" className="text-sm text-muted">Loading documents…</p>}
      {documents.error && <QueryError error={documents.error} retry={() => void documents.refetch()} />}
      {documents.data && (
        <>
          {documents.data.items.length === 0 ? (
            <EmptyState icon={<FileText size={23} />} title={page === 1 ? "No documents yet" : "No documents on this page"} description="Add a file to this collection. It becomes available in Chat once it’s indexed." action={
              page === 1 && !showUpload && (
                <button className={primaryStyle} aria-controls={uploadId} onClick={() => {
                  setShowUpload(true);
                  requestAnimationFrame(() => document.getElementById(uploadId)?.querySelector("input")?.focus());
                }}><Upload size={16} aria-hidden="true" /> Upload document</button>
              )
            } />
          ) : (
            <div role="region" aria-label="Document results" tabIndex={0} className="overflow-x-auto focus-visible:-outline-offset-2">
              <table aria-label="Documents" className="w-full text-left text-[13px]">
                <thead className="border-b border-line text-xs text-muted">
                  <tr>{["Document", "Status", "Size", "Chunks", "Added"].map((label) =>
                    <th key={label} scope="col" className="whitespace-nowrap px-2 py-2 font-semibold">{label}</th>,
                  )}</tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {documents.data.items.map((document) => (
                    <tr key={document.id} className="hover:bg-nav">
                      <th scope="row" className="min-w-40 px-2 py-3.5 font-medium">
                        <Link className="hover:text-brand hover:underline [overflow-wrap:anywhere]" to={documentLink(document)}>{document.original_filename}</Link>
                        {document.error_message && <p className="mt-1 text-xs font-normal text-danger [overflow-wrap:anywhere]">{document.error_message}</p>}
                      </th>
                      <td className="whitespace-nowrap px-2 py-2"><DocumentStatusBadge status={document.status} /></td>
                      <td className="whitespace-nowrap px-2 py-2 text-body">{formatSize(document.file_size_bytes)}</td>
                      <td className="px-2 py-2 text-body tabular-nums">{document.chunk_count.toLocaleString()}</td>
                      <td className="whitespace-nowrap px-2 py-2 text-body">{formatDate(document.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pagination data={documents.data} onPage={setPage} />
        </>
      )}
    </section>
  );
}

function DocumentsWorkspace({ session }: { session: WorkspaceSession }) {
  const [params, setParams] = useSearchParams();
  const scopeId = useId();
  const bases = useKnowledgeBaseOptions(session);
  const items = bases.data?.pages.flatMap((page) => page.items) ?? [];
  const baseId = params.get("base") || items[0]?.id;
  const selected = useQuery({
    queryKey: [session.id, "knowledge-bases", "detail", baseId],
    queryFn: ({ signal }) => session.request<KnowledgeBase>(`/knowledge-bases/${encodeURIComponent(baseId!)}`, { signal }),
    enabled: Boolean(baseId) && !items.some((base) => base.id === baseId),
  });
  const options = selected.data && !items.some(({ id }) => id === selected.data.id)
    ? [selected.data, ...items]
    : items;
  const validBase = options.find(({ id }) => id === baseId);

  const scope = (
    <div className="flex min-w-0 flex-wrap items-center gap-2">
      {(options.length > 0 || baseId) && (
        <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-xs font-medium text-body">
          <label htmlFor={scopeId}>Knowledge base</label>
          <select id={scopeId} className={`${inputStyle} w-auto! max-w-full text-xs! sm:max-w-52`} value={validBase?.id ?? ""} onChange={(event) => {
            setParams((current) => {
              const next = new URLSearchParams(current);
              next.set("base", event.target.value);
              return next;
            });
          }}>
            {!validBase && <option value="" disabled>Choose a knowledge base</option>}
            {options.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
          </select>
        </div>
      )}
      {bases.hasNextPage && <button className={buttonStyle} disabled={bases.isFetching} onClick={() => void bases.fetchNextPage()}>Load more knowledge bases</button>}
    </div>
  );

  return (
    <div className="grid min-w-0 gap-5">
      {bases.error && <QueryError error={bases.error} retry={() => void bases.refetch()} />}
      {bases.isPending && <p role="status" className="text-sm text-muted">Loading knowledge bases…</p>}
      {!validBase && scope}
      {selected.isEnabled && selected.isPending && <p role="status" className="text-sm text-muted">Loading selected knowledge base…</p>}
      {selected.error && <QueryError error={selected.error} retry={() => void selected.refetch()} />}
      {bases.isSuccess && !baseId && (
        <EmptyState icon={<FileText size={23} />} title="Create a knowledge base first" description="Set up a collection to hold the files you want to upload." action={
          <Link className={primaryStyle} to="/knowledge-bases">Go to knowledge bases</Link>
        } />
      )}
      {validBase && (
        <DocumentList key={validBase.id} session={session} baseId={validBase.id} scope={scope} startWithUpload={params.get("upload") === "1"} />
      )}
    </div>
  );
}

export function DocumentsPage() {
  const { session, setSession } = useWorkspaceSession();
  return (
    <>
      <PageHeader title="Documents" description="Upload files and track their processing status." />
      {session ? <DocumentsWorkspace key={session.id} session={session} /> : (
        <WorkspaceAccess icon={FileText} title="From files to searchable sources" onSignIn={setSession} features={[
          "Upload PDFs, Office files, text, and supported images.",
          "Track processing and open extracted content once indexing is complete.",
          "Download originals or open an indexed document in Chat for a summary.",
        ]} />
      )}
    </>
  );
}
