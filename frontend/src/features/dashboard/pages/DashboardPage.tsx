import { useQuery } from "@tanstack/react-query";
import { Activity, Boxes, FileText, Layers, MessageSquare, Upload } from "lucide-react";
import { Link } from "react-router-dom";

import { EmptyState } from "../../../components/ui/EmptyState";
import { PageHeader } from "../../../components/ui/PageHeader";
import { QueryError } from "../../../components/ui/QueryError";
import { StatusBadge } from "../../../components/ui/StatusBadge";
import { buttonStyle, primaryStyle } from "../../../components/ui/controls";
import { useApiHealth } from "../../../hooks/useApiHealth";
import { SignIn } from "../../auth/SignIn";
import type { WorkspaceSession } from "../../auth/session";
import { useWorkspaceSession } from "../../auth/useWorkspaceSession";
import { documentLink, formatDate, isProcessing, type DocumentRecord, type DocumentStatus } from "../../documents/api";
import { DocumentStatusBadge } from "../../documents/components/DocumentStatusBadge";

interface DashboardSummary {
  knowledge_bases: number;
  documents: number;
  indexed_chunks: number;
  conversations: number;
  document_statuses: Partial<Record<DocumentStatus, number>>;
  recent_documents: (Pick<DocumentRecord, "id" | "knowledge_base_id" | "original_filename" | "status" | "created_at"> & {
    knowledge_base_name: string;
  })[];
}

const metrics = [
  { key: "knowledge_bases", label: "Knowledge bases", icon: Boxes, to: "/knowledge-bases" },
  { key: "documents", label: "Documents", icon: FileText, to: "/documents" },
  { key: "indexed_chunks", label: "Indexed chunks", icon: Layers, to: "/documents" },
  { key: "conversations", label: "Conversations", icon: MessageSquare, to: "/chat" },
] as const;

const statuses: DocumentStatus[] = ["completed", "processing", "queued", "pending", "failed"];

function DashboardOverview({ session }: { session: WorkspaceSession }) {
  const summary = useQuery({
    queryKey: [session.id, "dashboard"],
    queryFn: ({ signal }) => session.request<DashboardSummary>("/dashboard", { signal }),
    refetchInterval: ({ state }) => statuses.some((status) => isProcessing(status) && state.data?.document_statuses[status]) ? 3000 : 30000,
  });

  if (summary.error) return <QueryError error={summary.error} retry={() => void summary.refetch()} />;
  if (!summary.data) return <p role="status" className="text-sm text-muted">Loading workspace overview…</p>;

  const data = summary.data;
  return (
    <div className="grid gap-6">
      <section aria-label="Workspace totals" className="panel grid overflow-hidden sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map(({ key, label, icon: Icon, to }) => (
          <Link key={key} to={to} className="border-b border-line px-5 py-4 last:border-b-0 hover:bg-nav focus-visible:-outline-offset-2 sm:odd:border-r sm:nth-last-2:border-b-0 xl:border-r xl:border-b-0 xl:last:border-r-0">
            <p className="flex items-center gap-2 text-sm font-medium text-body">
              <Icon size={16} aria-hidden="true" className="text-brand" /> {label}
            </p>
            <p className="mt-2 text-2xl leading-none font-semibold tabular-nums">{data[key].toLocaleString()}</p>
          </Link>
        ))}
      </section>
      {data.documents === 0 ? (
        <EmptyState icon={<FileText size={26} />} title="Your workspace has no documents" description={data.knowledge_bases ? "Upload a document to start building your index." : "Create a knowledge base to start organizing documents."} action={
          <Link className={primaryStyle} to={data.knowledge_bases ? "/documents" : "/knowledge-bases"}>{data.knowledge_bases ? "Upload a document" : "Manage knowledge bases"}</Link>
        } />
      ) : (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <section className="min-w-0 panel p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="flex items-center gap-2 text-sm font-semibold"><FileText size={17} aria-hidden="true" /> Recent documents</h2>
              <Link className={buttonStyle} to="/documents">View documents</Link>
            </div>
            <ul className="mt-4 divide-y divide-line">
              {data.recent_documents.map((document) => (
                <li key={document.id} className="flex items-start justify-between gap-3 py-2.5">
                  <div className="min-w-0">
                    <Link className="text-[13px] font-medium hover:text-brand hover:underline [overflow-wrap:anywhere]" to={documentLink(document)}>{document.original_filename}</Link>
                    <p className="mt-1 text-xs text-muted [overflow-wrap:anywhere]">{document.knowledge_base_name} · {formatDate(document.created_at)}</p>
                  </div>
                  <DocumentStatusBadge status={document.status} />
                </li>
              ))}
            </ul>
          </section>
          <section className="panel p-5">
            <h2 className="text-sm font-semibold">Document status</h2>
            <dl className="mt-4 divide-y divide-line">
              {statuses.map((status) => (
                <div key={status} className="flex justify-between gap-3 py-2.5 text-sm">
                  <dt><DocumentStatusBadge status={status} /></dt>
                  <dd className="font-medium tabular-nums">{(data.document_statuses[status] ?? 0).toLocaleString()}</dd>
                </div>
              ))}
            </dl>
          </section>
        </div>
      )}
    </div>
  );
}

function BackendStatus() {
  const { data, isLoading, isError } = useApiHealth();
  const online = !isError && data?.status === "ok";
  return (
    <section className="mt-6 panel p-5">
      <div className="flex items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 text-sm font-semibold"><Activity size={17} className="text-brand" /> Backend connection</h2>
        <StatusBadge status={isLoading ? "warning" : online ? "success" : "error"}>
          {isLoading ? "Checking" : online ? "Connected" : "Disconnected"}
        </StatusBadge>
      </div>
      {data && (
        <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-3">
          {[["Service", data.service], ["API version", data.version], ["Environment", data.environment]].map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs text-muted">{label}</dt>
              <dd className="mt-1 text-body">{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}

export function DashboardPage() {
  const { session, setSession } = useWorkspaceSession();
  return (
    <>
      <PageHeader title="Dashboard" description="View your workspace activity and document status." action={session && (
        <Link className={primaryStyle} to="/documents?upload=1"><Upload size={15} aria-hidden="true" /> Upload document</Link>
      )} />
      {session ? <DashboardOverview key={session.id} session={session} /> : <SignIn onSignIn={setSession} />}
      <BackendStatus />
    </>
  );
}
