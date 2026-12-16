import { Activity, CircleHelp } from "lucide-react";
import { useState } from "react";
import { Outlet } from "react-router-dom";

import { Sidebar } from "./Sidebar";
import type { ChatSession } from "../../features/chat/api";
import { useApiHealth } from "../../hooks/useApiHealth";

export interface WorkspaceSession {
  session: ChatSession | null;
  setSession: (session: ChatSession | null) => void;
}

export function AppLayout() {
  const [session, setSession] = useState<ChatSession | null>(null);
  const { data, isLoading, isError } = useApiHealth();

  const isOnline = data?.status === "ok";

  return (
    <div className="min-h-screen bg-[#090d18] text-slate-100">
      <Sidebar />

      <main className="min-h-screen lg:pl-64">
        <header className="flex h-20 items-center justify-between border-b border-white/[0.07] px-5 sm:px-8">
          <div>
            <p className="text-xs text-slate-500">
              Universal AI Knowledge Base
            </p>
            <p className="mt-1 text-sm font-medium text-slate-200">
              Document intelligence workspace
            </p>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden items-center gap-2 rounded-full border border-white/[0.07] bg-white/[0.025] px-3 py-2 sm:flex">
              <span
                className={`h-2 w-2 rounded-full ${
                  isLoading
                    ? "bg-amber-400"
                    : isOnline
                      ? "bg-emerald-400"
                      : "bg-rose-400"
                }`}
              />

              <span className="text-xs text-slate-400">
                {isLoading
                  ? "Checking API"
                  : isOnline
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
          <Outlet context={{ session, setSession } satisfies WorkspaceSession} />

          <footer className="mt-12 flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.07] pt-5 text-[11px] text-slate-600">
            <span>Universal AI Knowledge Base</span>
            <span className="flex items-center gap-2">
              <Activity size={12} />
              {isError ? "Backend connection unavailable" : "Development"}
            </span>
          </footer>
        </div>
      </main>
    </div>
  );
}