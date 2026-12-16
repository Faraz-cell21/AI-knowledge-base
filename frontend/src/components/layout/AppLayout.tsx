import { useMutation, useQueryClient } from "@tanstack/react-query";
import { BookOpen, LogOut } from "lucide-react";
import { useState } from "react";
import { Link, Outlet } from "react-router-dom";

import type { WorkspaceSession } from "../../features/auth/session";
import { useApiHealth } from "../../hooks/useApiHealth";
import { StatusBadge } from "../ui/StatusBadge";
import { buttonStyle } from "../ui/controls";
import { Sidebar } from "./Sidebar";

export function AppLayout() {
  const [session, setSession] = useState<WorkspaceSession | null>(null);
  const client = useQueryClient();
  const logout = useMutation({
    mutationFn: (current: WorkspaceSession) => current.signOut(),
    onMutate: (current) => {
      setSession(null);
      client.removeQueries({ queryKey: [current.id] });
    },
  });
  const { data, isLoading, isError } = useApiHealth();
  const isOnline = !isError && data?.status === "ok";

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[13.5rem_minmax(0,1fr)] lg:grid-rows-[auto_1fr]">
      <header className="flex min-h-16 items-center justify-between gap-x-4 gap-y-2 border-b border-brand/20 bg-canvas px-4 py-3 lg:col-span-2 lg:px-6">
        <Link to="/" className="flex min-w-0 items-center gap-2.5 text-sm leading-tight font-semibold text-brand sm:text-base">
          <BookOpen size={21} aria-hidden="true" className="shrink-0" />
          <span>Universal AI Knowledge Base</span>
        </Link>

        <div className="flex shrink-0 items-center gap-2 sm:gap-3">
          <div role="status" className="hidden sm:block">
            <StatusBadge status={isLoading ? "neutral" : isOnline ? "success" : "error"}>
              {isLoading ? "Checking API" : isOnline ? "API connected" : "API unavailable"}
            </StatusBadge>
          </div>
          {session && (
            <button type="button" className={buttonStyle} onClick={() => logout.mutate(session)}>
              <LogOut size={14} aria-hidden="true" /> Sign out
            </button>
          )}
        </div>
      </header>

      <Sidebar />
      <main className="min-w-0">
        <div className="mx-auto max-w-7xl px-4 py-7 sm:px-8 lg:px-10 lg:py-9">
          <Outlet context={{ session, setSession }} />
        </div>
      </main>
    </div>
  );
}
