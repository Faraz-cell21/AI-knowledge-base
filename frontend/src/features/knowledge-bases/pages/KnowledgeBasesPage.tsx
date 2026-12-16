import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Boxes, Plus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { EmptyState } from "../../../components/ui/EmptyState";
import { ErrorText } from "../../../components/ui/ErrorText";
import { PageHeader } from "../../../components/ui/PageHeader";
import { Pagination } from "../../../components/ui/Pagination";
import { QueryError } from "../../../components/ui/QueryError";
import { buttonStyle, inputStyle, primaryStyle } from "../../../components/ui/controls";
import { json } from "../../../lib/api";
import type { Page } from "../../../types/api";
import { SignIn } from "../../auth/SignIn";
import type { WorkspaceSession } from "../../auth/session";
import { useWorkspaceSession } from "../../auth/useWorkspaceSession";
import type { KnowledgeBase } from "../api";

function KnowledgeBaseEditor({ base, session, onClose }: {
  base: KnowledgeBase | null;
  session: WorkspaceSession;
  onClose: () => void;
}) {
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: ({ name, description }: { name: string; description: string | null }) =>
      session.request<KnowledgeBase>(
        base ? `/knowledge-bases/${base.id}` : "/knowledge-bases",
        json(base ? "PATCH" : "POST", { name, description }),
      ),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: [session.id] });
      onClose();
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const name = String(form.get("name")).trim();
    if (!name) {
      event.currentTarget.querySelector("input")?.focus();
      return;
    }
    save.mutate({ name, description: String(form.get("description")).trim() || null });
  }

  return (
    <form className="grid gap-4 panel p-5" onSubmit={submit}>
      <h2 className="font-semibold">{base ? "Edit knowledge base" : "New knowledge base"}</h2>
      <fieldset className="grid gap-4" disabled={save.isPending}>
        <label className="grid gap-2 text-sm">Name
          <input className={inputStyle} name="name" autoFocus defaultValue={base?.name} required maxLength={150} pattern=".*\S.*" />
        </label>
        <label className="grid gap-2 text-sm">Description
          <textarea className={inputStyle} name="description" defaultValue={base?.description ?? ""} maxLength={2000} rows={3} />
        </label>
      </fieldset>
      <ErrorText error={save.error} />
      <div className="flex gap-3">
        <button className={primaryStyle} disabled={save.isPending}>{save.isPending ? "Saving…" : "Save knowledge base"}</button>
        <button type="button" className={buttonStyle} disabled={save.isPending} onClick={onClose}>Cancel</button>
      </div>
    </form>
  );
}

function KnowledgeBaseList({ session }: { session: WorkspaceSession }) {
  const client = useQueryClient();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [editor, setEditor] = useState<KnowledgeBase | null>();
  const bases = useQuery({
    queryKey: [session.id, "knowledge-bases", "list", search.trim(), page],
    queryFn: ({ signal }) => session.request<Page<KnowledgeBase>>(
      `/knowledge-bases?${new URLSearchParams({ page: String(page), search: search.trim() })}`, { signal },
    ),
  });
  const remove = useMutation({
    mutationFn: (id: string) => session.request<void>(`/knowledge-bases/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: [session.id] });
      if (bases.data?.items.length === 1) setPage(Math.max(1, page - 1));
    },
  });

  return (
    <>
      <PageHeader title="Knowledge bases" description="Group related documents into collections." action={
        <button className={primaryStyle} disabled={editor !== undefined || remove.isPending} onClick={() => setEditor(null)}><Plus size={17} /> New knowledge base</button>
      } />
      <div className="grid gap-5">
        {editor !== undefined && <KnowledgeBaseEditor key={editor?.id ?? "new"} base={editor} session={session} onClose={() => setEditor(undefined)} />}
        <section className="panel grid min-w-0 gap-3 p-4 sm:p-5" aria-labelledby="collections-heading">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id="collections-heading" className="flex items-center gap-2 text-sm font-semibold">
              <Boxes size={17} aria-hidden="true" /> Collections
              {bases.data && <span className="text-xs font-normal text-muted">({bases.data.total.toLocaleString()})</span>}
            </h2>
            <input type="search" aria-label="Search knowledge bases" placeholder="Search by name" value={search} className={`${inputStyle} max-w-56`} maxLength={150} onChange={(event) => {
              setSearch(event.target.value);
              setPage(1);
            }} />
          </div>
          <ErrorText error={remove.error} />
          {bases.isPending && <p role="status" className="text-sm text-muted">Loading knowledge bases…</p>}
          {bases.error && <QueryError error={bases.error} retry={() => void bases.refetch()} />}
          {bases.data && <>
            {bases.data.items.length === 0 ? (
              <EmptyState icon={<Boxes size={26} />} title={search.trim() ? "No matching knowledge bases" : "No knowledge bases on this page"} description={search.trim() ? "Try a different name." : "Create a knowledge base to start uploading documents."} />
            ) : (
              <ul className="divide-y divide-line border-t border-line">
                {bases.data.items.map((base) => (
                  <li key={base.id} className="flex min-w-0 flex-wrap items-center justify-between gap-3 py-3">
                    <div className="min-w-0 flex-1 basis-48">
                      <h3 className="text-sm font-medium">
                        <Link className="hover:text-brand hover:underline [overflow-wrap:anywhere]" to={`/documents?base=${base.id}`}>{base.name}</Link>
                      </h3>
                      {base.description && <p className="mt-1 whitespace-pre-wrap text-[13px] text-muted [overflow-wrap:anywhere]">{base.description}</p>}
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Link className={buttonStyle} to={`/documents?base=${base.id}`}>View documents</Link>
                      <button className={buttonStyle} aria-label={`Edit ${base.name}`} disabled={editor !== undefined || remove.isPending} onClick={() => setEditor(base)}>Edit</button>
                      <button className={`${buttonStyle} text-danger`} aria-label={`Delete ${base.name}`} disabled={editor !== undefined || remove.isPending} onClick={() => {
                        if (window.confirm(`Delete “${base.name}” and all of its documents?`)) remove.mutate(base.id);
                      }}>Delete</button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
            <Pagination data={bases.data} onPage={setPage} />
          </>}
        </section>
      </div>
    </>
  );
}

export function KnowledgeBasesPage() {
  const { session, setSession } = useWorkspaceSession();
  if (session) return <KnowledgeBaseList key={session.id} session={session} />;
  return (
    <>
      <PageHeader title="Knowledge bases" description="Group related documents into collections." />
      <SignIn onSignIn={setSession} />
    </>
  );
}
