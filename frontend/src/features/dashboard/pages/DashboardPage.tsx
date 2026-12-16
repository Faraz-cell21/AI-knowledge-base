import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Boxes, FileText, Layers, MessageSquare, Upload } from "lucide-react";
import { Link } from "react-router-dom";

import { PageHeader } from "../../../components/ui/PageHeader";
import { QueryError } from "../../../components/ui/QueryError";
import { accentStyle, buttonStyle, primaryStyle } from "../../../components/ui/controls";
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

const workspaceLinks = [
  { title: "Knowledge bases", description: "Group documents by project or topic so related sources stay together.", icon: Boxes, to: "/knowledge-bases" },
  { title: "Documents", description: "Upload files, track indexing, and open the extracted content.", icon: FileText, to: "/documents" },
  { title: "Chat", description: "Ask questions, summarize files, or compare documents with citations.", icon: MessageSquare, to: "/chat" },
];

function WorkspaceLinks() {
  return (
    <section aria-labelledby="workspace-tools" className="mt-8">
      <h2 id="workspace-tools" className="mb-3 text-lg font-semibold tracking-tight">Explore your workspace</h2>
      <div className="grid gap-3 sm:grid-cols-3">
        {workspaceLinks.map(({ title, description, icon: Icon, to }) => (
          <Link key={to} to={to} className="group panel flex items-start gap-3 p-4 transition-colors hover:border-edge hover:bg-nav xl:p-5">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent-soft text-accent-ink"><Icon size={19} aria-hidden="true" /></span>
            <div className="min-w-0 flex-1">
              <h3 className="flex items-center justify-between gap-1 text-sm font-semibold">{title}<ArrowRight size={15} aria-hidden="true" className="shrink-0 text-muted group-hover:text-brand" /></h3>
              <p className="mt-1 text-sm leading-5 text-muted">{description}</p>
            </div>
          </Link>
        ))}
      </div>
    </section>
  );
}

function DashboardWelcome({ onSignIn }: { onSignIn: (session: WorkspaceSession) => void }) {
  return (
    <>
      <div className="grid gap-5 md:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <section className="flex flex-col justify-between overflow-hidden rounded-2xl bg-sidebar p-6 text-white sm:p-9">
          <div>
            <h1 className="max-w-md text-4xl leading-[1.08] font-semibold tracking-tight sm:text-5xl">Find answers in your documents.</h1>
            <p className="mt-4 max-w-sm text-sm leading-6 text-sidebar-text sm:text-base">Bring related files together and ask questions with answers you can trace back to the source.</p>
          </div>
          <div aria-hidden="true" className="relative mt-6 h-32 w-full max-w-94">
            <div className="absolute inset-x-0 top-1/2 border-t border-dashed border-white/30" />
            <div className="absolute top-6 left-[10%] grid h-21 w-24 -rotate-9 place-items-center rounded-2xl border border-white/25 bg-brand text-sidebar-text shadow-lg"><Boxes size={29} strokeWidth={1.5} /></div>
            <div className="absolute top-2 left-[35%] z-10 grid h-25 w-25 place-items-center rounded-2xl border border-white/20 bg-accent text-sidebar shadow-lg"><FileText size={38} strokeWidth={1.5} /></div>
            <div className="absolute top-6 right-[8%] grid h-21 w-24 rotate-9 place-items-center rounded-2xl border border-white/25 bg-brand text-sidebar-text shadow-lg"><MessageSquare size={29} strokeWidth={1.5} /></div>
          </div>
        </section>
        <SignIn onSignIn={onSignIn} />
      </div>
      <WorkspaceLinks />
    </>
  );
}

function DashboardOverview({ session }: { session: WorkspaceSession }) {
  const summary = useQuery({
    queryKey: [session.id, "dashboard"],
    queryFn: ({ signal }) => session.request<DashboardSummary>("/dashboard", { signal }),
    refetchInterval: ({ state }) => statuses.some((status) => isProcessing(status) && state.data?.document_statuses[status]) ? 3000 : 30000,
  });

  if (summary.error) return <QueryError error={summary.error} retry={() => void summary.refetch()} />;
  if (!summary.data) return <p role="status" className="panel p-6 text-sm text-muted">Loading workspace overview…</p>;

  const data = summary.data;
  return (
    <div className="grid gap-6">
      <section aria-label="Workspace totals" className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {metrics.map(({ key, label, icon: Icon, to }) => (
          <Link key={key} to={to} className="panel px-4 py-4 transition-colors hover:border-edge hover:bg-nav sm:p-5">
            <span className="flex items-center justify-between gap-2">
              <span className="grid size-9 place-items-center rounded-lg bg-accent-soft text-accent-ink"><Icon size={17} aria-hidden="true" /></span>
              <ArrowRight size={16} aria-hidden="true" className="text-muted" />
            </span>
            <p className="mt-4 text-sm font-medium text-body">{label}</p>
            <p className="mt-1 text-3xl leading-none font-semibold tracking-tight tabular-nums">{data[key].toLocaleString()}</p>
          </Link>
        ))}
      </section>
      {data.documents === 0 ? (
        <section className="flex flex-wrap items-center justify-between gap-5 rounded-2xl bg-sidebar p-6 text-white sm:p-8">
          <div className="max-w-lg">
            <h2 className="text-2xl font-semibold tracking-tight">{data.knowledge_bases ? "Add your first document" : "Create your first knowledge base"}</h2>
            <p className="mt-2 text-sm leading-6 text-sidebar-text">{data.knowledge_bases ? "Upload a file and wait for indexing to finish before asking about it in Chat." : "Start with a project or topic. You can upload files to the collection as soon as it’s created."}</p>
          </div>
          <Link className={accentStyle} to={data.knowledge_bases ? "/documents?upload=1" : "/knowledge-bases"}>
            {data.knowledge_bases ? <Upload size={16} aria-hidden="true" /> : <ArrowRight size={16} aria-hidden="true" />}
            {data.knowledge_bases ? "Upload document" : "Go to knowledge bases"}
          </Link>
        </section>
      ) : (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <section className="min-w-0 panel p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-base font-semibold">Recent documents</h2>
              <div className="flex flex-wrap gap-2">
                <Link className={buttonStyle} to="/documents">View all</Link>
                <Link className={primaryStyle} to="/documents?upload=1"><Upload size={16} aria-hidden="true" /> Upload document</Link>
              </div>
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
            <h2 className="text-base font-semibold">Document status</h2>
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

export function DashboardPage() {
  const { session, setSession } = useWorkspaceSession();
  if (!session) return <DashboardWelcome onSignIn={setSession} />;

  return (
    <>
      <PageHeader title="Dashboard" description="Track your collections, document indexing, and conversations." />
      <DashboardOverview key={session.id} session={session} />
      <WorkspaceLinks />
    </>
  );
}
