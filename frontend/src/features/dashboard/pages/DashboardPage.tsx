import {
  Activity,
  Boxes,
  FileText,
  FolderOpen,
  MessageSquare,
  ShieldCheck,
  Sparkles,
  Upload,
  Zap,
} from "lucide-react";

import { PageHeader } from "../../../components/ui/PageHeader";
import { StatusBadge } from "../../../components/ui/StatusBadge";
import { useApiHealth } from "../../../hooks/useApiHealth";

const stats = [
  { label: "Knowledge bases", icon: Boxes },
  { label: "Documents", icon: FileText },
  { label: "Indexed chunks", icon: FolderOpen },
  { label: "AI conversations", icon: MessageSquare },
];

const steps = [
  {
    number: "01",
    title: "Create a knowledge base",
    description: "Organize information into separate collections.",
    icon: Boxes,
  },
  {
    number: "02",
    title: "Upload documents",
    description: "Add PDFs, Office files, spreadsheets, and more.",
    icon: Upload,
  },
  {
    number: "03",
    title: "Ask your documents",
    description: "Get evidence-backed answers with source references.",
    icon: Zap,
  },
];

export function DashboardPage() {
  const { data, isLoading, isError } = useApiHealth();

  const apiOnline = data?.status === "ok";

  return (
    <>
      <PageHeader
        title="Dashboard"
        description="An overview of your document intelligence workspace."
      />

      <section className="relative overflow-hidden rounded-2xl border border-indigo-400/15 bg-gradient-to-br from-indigo-500/[0.16] via-[#171b35] to-[#111827] p-7 sm:p-10">
        <div className="pointer-events-none absolute -right-20 -top-32 h-80 w-80 rounded-full bg-indigo-500/10 blur-3xl" />

        <div className="relative max-w-2xl">
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-indigo-300/15 bg-indigo-400/10 px-3 py-1.5 text-xs text-indigo-200">
            <Sparkles size={13} />
            Your document intelligence workspace
          </div>

          <h2 className="text-3xl font-semibold leading-tight tracking-tight sm:text-4xl">
            Your knowledge,
            <br />
            <span className="text-indigo-300">connected.</span>
          </h2>

          <p className="mt-4 max-w-lg text-sm leading-6 text-slate-400">
            Bring your documents together, search across your knowledge, and
            get evidence-backed answers with source references.
          </p>
        </div>
      </section>

      <section className="mt-8">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-200">
            Workspace overview
          </h2>
          <StatusBadge status="neutral">Awaiting setup</StatusBadge>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {stats.map(({ label, icon: Icon }) => (
            <div
              key={label}
              className="rounded-xl border border-white/[0.07] bg-[#101625] p-5"
            >
              <div className="flex items-center justify-between">
                <p className="text-xs text-slate-500">{label}</p>
                <Icon size={17} className="text-slate-500" />
              </div>

              <p className="mt-5 text-sm font-medium text-slate-300">
                Not configured
              </p>
            </div>
          ))}
        </div>
      </section>

      <section className="mt-9">
        <h2 className="mb-4 text-sm font-semibold text-slate-200">
          Getting started
        </h2>

        <div className="grid gap-4 md:grid-cols-3">
          {steps.map(({ number, title, description, icon: Icon }) => (
            <div
              key={number}
              className="rounded-xl border border-white/[0.07] bg-[#101625] p-5"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium tracking-widest text-indigo-300">
                  {number}
                </span>
                <Icon size={18} className="text-slate-500" />
              </div>

              <h3 className="mt-5 text-sm font-semibold text-slate-200">
                {title}
              </h3>

              <p className="mt-2 text-xs leading-5 text-slate-500">
                {description}
              </p>
            </div>
          ))}
        </div>
      </section>

      <section className="mt-9 rounded-xl border border-white/[0.07] bg-[#101625] p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <Activity size={17} className="text-indigo-300" />
              <h2 className="text-sm font-semibold text-slate-200">
                Backend connection
              </h2>
            </div>

            <p className="mt-2 text-xs text-slate-500">
              Live status from your FastAPI health endpoint.
            </p>
          </div>

          <StatusBadge
            status={
              isLoading ? "warning" : apiOnline ? "success" : "error"
            }
          >
            {isLoading
              ? "Checking"
              : apiOnline
                ? "Connected"
                : "Disconnected"}
          </StatusBadge>
        </div>

        <div className="mt-5 grid gap-4 border-t border-white/[0.07] pt-5 sm:grid-cols-3">
          <div>
            <p className="text-[11px] text-slate-500">Service</p>
            <p className="mt-1 text-sm text-slate-300">
              {data?.service ?? "Unavailable"}
            </p>
          </div>

          <div>
            <p className="text-[11px] text-slate-500">API version</p>
            <p className="mt-1 text-sm text-slate-300">
              {data?.version ?? "Unavailable"}
            </p>
          </div>

          <div>
            <p className="text-[11px] text-slate-500">Environment</p>
            <p className="mt-1 text-sm text-slate-300">
              {data?.environment ?? "Unavailable"}
            </p>
          </div>
        </div>

        {isError && (
          <p className="mt-4 text-xs text-rose-300">
            The backend health endpoint could not be reached.
          </p>
        )}

        <div className="mt-5 flex items-center gap-2 text-xs text-slate-500">
          <ShieldCheck size={14} />
          Backend health is checked every 30 seconds.
        </div>
      </section>
    </>
  );
}