import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CircleUser, LogOut } from "lucide-react";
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
  const signOut = () => {
    if (session) logout.mutate(session);
  };

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[14rem_minmax(0,1fr)]">
      <Sidebar controls={session && (
        <button type="button" className="inline-flex min-h-10 items-center gap-2 rounded-lg px-2 text-sm text-sidebar-text hover:text-white focus-visible:outline-accent" onClick={signOut}>
          <LogOut size={16} aria-hidden="true" /> Sign out
        </button>
      )} />
      <div className="min-w-0">
        <header className="hidden min-h-16 items-center justify-between gap-4 border-b border-line bg-nav px-10 lg:flex">
          <span className="text-sm font-semibold text-body">Workspace</span>
          <div className="flex items-center gap-3">
            <Link to="/settings" aria-label="View connection settings" className="rounded-full">
              <span role="status">
                <StatusBadge status={isLoading ? "neutral" : isOnline ? "success" : "error"}>
                  {isLoading ? "Checking API" : isOnline ? "API connected" : "API unavailable"}
                </StatusBadge>
              </span>
            </Link>
            {session && (
              <>
                <Link to="/settings" className={buttonStyle}><CircleUser size={16} aria-hidden="true" /> Account</Link>
                <button type="button" className={buttonStyle} onClick={signOut}>
                  <LogOut size={16} aria-hidden="true" /> Sign out
                </button>
              </>
            )}
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-7 sm:px-8 lg:px-10 lg:py-9">
          <Outlet context={{ session, setSession, signOut }} />
        </main>
      </div>
    </div>
  );
}
