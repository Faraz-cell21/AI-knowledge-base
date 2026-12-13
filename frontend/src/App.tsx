import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  Boxes,
  CheckCircle2,
  CircleHelp,
  FileText,
  FolderOpen,
  LayoutDashboard,
  MessageSquare,
  Plus,
  ShieldCheck,
  Sparkles,
  Upload,
  Zap,
} from "lucide-react";

import { getApiHealth } from "./lib/api";

const navigation = [
  {
    label: "Dashboard",
    icon: LayoutDashboard,
    active: true,
  },
  {
    label: "Knowledge bases",
    icon: Boxes,
    active: false,
  },
  {
    label: "Documents",
    icon: FileText,
    active: false,
  },
  {
    label: "AI chat",
    icon: MessageSquare,
    active: false,
  },
];

function Dashboard() {
  const {
    data: health,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ["api-health"],
    queryFn: getApiHealth,
    refetchInterval: 30_000,
  });

  const apiOnline = health?.status === "ok";

  return (
    <div className="min-h-screen bg-[#090d18] text-slate-100">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-64 flex-col border-r border-white/[0.07] bg-[#0d1220] lg:flex">
        <div className="flex h-20 items-center gap-3 border-b border-white/[0.07] px-6">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-300">
            <BookOpen size={21} />
          </div>

          <div>
            <p className="text-sm font-semibold tracking-tight">
              Universal AI
            </p>
            <p className="text-xs text-slate-500">Knowledge Base</p>
          </div>
        </div>

        <div className="flex-1 px-4 py-7">
          <p className="mb-3 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
            Workspace
          </p>

          <nav className="space-y-1">
            {navigation.map((item) => {
              const Icon = item.icon;

              return (
                <div
                  key={item.label}
                  className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm ${
                    item.active
                      ? "bg-indigo-500/10 font-medium text-indigo-300"
                      : "cursor-not-allowed text-slate-500"
                  }`}
                >
                  <Icon size={17} />
                  <span>{item.label}</span>

                  {!item.active && (
                    <span className="ml-auto text-[9px] uppercase tracking-wider text-slate-600">
                      Soon
                    </span>
                  )}
                </div>
              );
            })}
          </nav>

          <div className="mt-10 rounded-xl border border-white/[0.07] bg-white/[0.025] p-4">
            <div className="mb-3 flex items-center gap-2 text-slate-300">
              <ShieldCheck size={17} className="text-emerald-400" />
              <span className="text-xs font-medium">Private workspace</span>
            </div>
            <p className="text-xs leading-5 text-slate-500">
              Your documents will be isolated within your own workspace.
            </p>
          </div>
        </div>

        <div className="border-t border-white/[0.07] p-5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-slate-700 text-xs font-semibold text-slate-200">
              UK
            </div>
            <div>
              <p className="text-xs font-medium text-slate-300">
                Local development
              </p>
              <p className="text-[11px] text-slate-500">Environment</p>
            </div>
          </div>
        </div>
      </aside>

      <main className="min-h-screen lg:pl-64">
        <header className="flex h-20 items-center justify-between border-b border-white/[0.07] px-5 sm:px-8">
          <div>
            <p className="text-xs text-slate-500">Workspace / Overview</p>
            <h1 className="mt-1 text-lg font-semibold tracking-tight">
              Dashboard
            </h1>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden items-center gap-2 rounded-full border border-white/[0.07] bg-white/[0.025] px-3 py-2 sm:flex">
              <span
                className={`h-2 w-2 rounded-full ${
                  isLoading
                    ? "bg-amber-400"
                    : apiOnline
                      ? "bg-emerald-400"
                      : "bg-rose-400"
                }`}
              />
              <span className="text-xs text-slate-400">
                {isLoading
                  ? "Checking API"
                  : apiOnline
                    ? "API connected"
                    : "API unavailable"}
              </span>
            </div>

            <div className="flex h-9 w-9 items-center justify-center rounded-full border border-white/[0.08] bg-white/[0.04] text-slate-400">
              <CircleHelp size={17} />
            </div>
          </div>
        </header>

        <div className="mx-auto max-w-7xl px-5 py-9 sm:px-8">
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
                Bring your documents together, search across your knowledge,
                and get evidence-backed answers with source references.
              </p>

              <div className="mt-7 inline-flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.05] px-4 py-2.5 text-sm text-slate-300">
                <Plus size={16} />
                Knowledge base creation is coming next
              </div>
            </div>

            <div className="pointer-events-none absolute bottom-8 right-10 hidden h-36 w-36 items-center justify-center rounded-3xl border border-indigo-300/10 bg-indigo-300/[0.04] lg:flex">
              <div className="flex h-20 w-20 items-center justify-center rounded-2xl border border-indigo-300/15 bg-indigo-400/10 text-indigo-200">
                <Boxes size={38} strokeWidth={1.3} />
              </div>
            </div>
          </section>

          <section className="mt-8">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-200">
                Workspace overview
              </h3>
              <span className="text-xs text-slate-500">Initial setup</span>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {[
                {
                  label: "Knowledge bases",
                  value: "Not configured",
                  icon: Boxes,
                },
                {
                  label: "Documents",
                  value: "Not configured",
                  icon: FileText,
                },
                {
                  label: "Indexed chunks",
                  value: "Not configured",
                  icon: FolderOpen,
                },
                {
                  label: "AI conversations",
                  value: "Not configured",
                  icon: MessageSquare,
                },
              ].map((item) => {
                const Icon = item.icon;

                return (
                  <div
                    key={item.label}
                    className="rounded-xl border border-white/[0.07] bg-[#101625] p-5"
                  >
                    <div className="flex items-center justify-between">
                      <p className="text-xs text-slate-500">{item.label}</p>
                      <Icon size={17} className="text-slate-500" />
                    </div>
                    <p className="mt-5 text-sm font-medium text-slate-300">
                      {item.value}
                    </p>
                  </div>
                );
              })}
            </div>
          </section>

          <section className="mt-9">
            <h3 className="mb-4 text-sm font-semibold text-slate-200">
              Getting started
            </h3>

            <div className="grid gap-4 md:grid-cols-3">
              {[
                {
                  number: "01",
                  title: "Create a knowledge base",
                  description:
                    "Organize your information into separate collections.",
                  icon: Boxes,
                },
                {
                  number: "02",
                  title: "Upload documents",
                  description:
                    "Add PDFs, Office files, spreadsheets, and more.",
                  icon: Upload,
                },
                {
                  number: "03",
                  title: "Ask your documents",
                  description:
                    "Search and ask questions using grounded AI answers.",
                  icon: Zap,
                },
              ].map((step) => {
                const Icon = step.icon;

                return (
                  <div
                    key={step.number}
                    className="rounded-xl border border-white/[0.07] bg-[#101625] p-5"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-medium tracking-widest text-indigo-300">
                        {step.number}
                      </span>
                      <Icon size={18} className="text-slate-500" />
                    </div>
                    <h4 className="mt-5 text-sm font-semibold text-slate-200">
                      {step.title}
                    </h4>
                    <p className="mt-2 text-xs leading-5 text-slate-500">
                      {step.description}
                    </p>
                  </div>
                );
              })}
            </div>
          </section>

          <section className="mt-9 rounded-xl border border-white/[0.07] bg-[#101625] p-5 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <Activity size={17} className="text-indigo-300" />
                  <h3 className="text-sm font-semibold text-slate-200">
                    Backend connection
                  </h3>
                </div>

                <p className="mt-2 text-xs text-slate-500">
                  Live status from your FastAPI health endpoint.
                </p>
              </div>

              <div
                className={`rounded-lg px-3 py-2 text-xs font-medium ${
                  isLoading
                    ? "bg-amber-400/10 text-amber-300"
                    : apiOnline
                      ? "bg-emerald-400/10 text-emerald-300"
                      : "bg-rose-400/10 text-rose-300"
                }`}
              >
                {isLoading
                  ? "Checking..."
                  : apiOnline
                    ? "Connected"
                    : "Disconnected"}
              </div>
            </div>

            <div className="mt-5 grid gap-4 border-t border-white/[0.07] pt-5 sm:grid-cols-3">
              <div>
                <p className="text-[11px] text-slate-500">Service</p>
                <p className="mt-1 text-sm text-slate-300">
                  {health?.service ?? "Unavailable"}
                </p>
              </div>

              <div>
                <p className="text-[11px] text-slate-500">API version</p>
                <p className="mt-1 text-sm text-slate-300">
                  {health?.version ?? "Unavailable"}
                </p>
              </div>

              <div>
                <p className="text-[11px] text-slate-500">Environment</p>
                <p className="mt-1 text-sm text-slate-300">
                  {health?.environment ?? "Unavailable"}
                </p>
              </div>
            </div>

            {isError && (
              <p className="mt-4 text-xs text-rose-300">
                {error instanceof Error
                  ? error.message
                  : "Could not connect to the backend."}
              </p>
            )}
          </section>

          <footer className="mt-10 flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.07] pt-5 text-[11px] text-slate-600">
            <span>Universal AI Knowledge Base</span>
            <span className="flex items-center gap-1.5">
              Built for reliable, evidence-backed knowledge
              <ArrowUpRight size={12} />
            </span>
          </footer>
        </div>
      </main>
    </div>
  );
}

export default function App() {
  return <Dashboard />;
}