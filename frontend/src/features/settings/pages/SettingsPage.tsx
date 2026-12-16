import { useQuery } from "@tanstack/react-query";
import { Activity, CircleUser, LogOut, RefreshCw } from "lucide-react";

import { PageHeader } from "../../../components/ui/PageHeader";
import { QueryError } from "../../../components/ui/QueryError";
import { StatusBadge } from "../../../components/ui/StatusBadge";
import { buttonStyle } from "../../../components/ui/controls";
import { useApiHealth } from "../../../hooks/useApiHealth";
import { SignIn } from "../../auth/SignIn";
import type { WorkspaceSession } from "../../auth/session";
import { useWorkspaceSession } from "../../auth/useWorkspaceSession";

function AccountSettings({ session, signOut }: { session: WorkspaceSession; signOut: () => void }) {
  const profile = useQuery({
    queryKey: [session.id, "profile"],
    queryFn: ({ signal }) => session.request<{ email: string; full_name: string | null }>("/auth/me", { signal }),
  });

  return (
    <section className="panel min-w-0 p-5 sm:p-6" aria-labelledby="account-heading">
      <div className="mb-4 flex items-center gap-3">
        <span className="grid size-10 place-items-center rounded-xl bg-accent-soft text-accent-ink"><CircleUser size={20} aria-hidden="true" /></span>
        <h2 id="account-heading" className="text-lg font-semibold">Account</h2>
      </div>
      {profile.isPending && <p role="status" className="text-sm text-muted">Loading account…</p>}
      {profile.error && <QueryError error={profile.error} retry={() => void profile.refetch()} />}
      {profile.data && (
        <dl className="grid gap-3 border-t border-line pt-4 text-sm">
          {profile.data.full_name && <div><dt className="text-muted">Name</dt><dd className="mt-0.5 font-medium [overflow-wrap:anywhere]">{profile.data.full_name}</dd></div>}
          <div><dt className="text-muted">Email</dt><dd className="mt-0.5 font-medium [overflow-wrap:anywhere]">{profile.data.email}</dd></div>
        </dl>
      )}
      <button type="button" className={`${buttonStyle} mt-5`} onClick={signOut}><LogOut size={16} aria-hidden="true" /> Sign out</button>
    </section>
  );
}

function ConnectionSettings() {
  const { data, isLoading, isError, isFetching, refetch } = useApiHealth();
  const online = !isError && data?.status === "ok";

  return (
    <section className="panel min-w-0 self-start p-5 sm:p-6" aria-labelledby="connection-heading">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-xl bg-accent-soft text-accent-ink"><Activity size={20} aria-hidden="true" /></span>
          <h2 id="connection-heading" className="text-lg font-semibold">API connection</h2>
        </div>
        <span role="status">
          <StatusBadge status={isLoading ? "neutral" : online ? "success" : "error"}>
            {isLoading ? "Checking" : online ? "Connected" : "Unavailable"}
          </StatusBadge>
        </span>
      </div>
      {online && data && (
        <dl className="mt-4 grid gap-3 border-t border-line pt-4 text-sm">
          {[["Service", data.service], ["API version", data.version], ["Environment", data.environment]].map(([label, value]) => (
            <div key={label}>
              <dt className="text-muted">{label}</dt>
              <dd className="mt-0.5 font-medium [overflow-wrap:anywhere]">{value}</dd>
            </div>
          ))}
        </dl>
      )}
      {!isLoading && !online && <p className="mt-3 text-sm text-muted">The workspace could not reach the API.</p>}
      <button type="button" className={`${buttonStyle} mt-5`} disabled={isFetching} onClick={() => void refetch()}>
        <RefreshCw size={16} aria-hidden="true" /> {isFetching ? "Checking connection…" : "Check connection"}
      </button>
    </section>
  );
}

export function SettingsPage() {
  const { session, setSession, signOut } = useWorkspaceSession();

  return (
    <>
      <PageHeader title="Settings" description="View your account and check your workspace connection." />
      <div className="grid gap-5 md:grid-cols-2">
        {session ? <AccountSettings key={session.id} session={session} signOut={signOut} /> : <SignIn onSignIn={setSession} />}
        <ConnectionSettings />
      </div>
    </>
  );
}
