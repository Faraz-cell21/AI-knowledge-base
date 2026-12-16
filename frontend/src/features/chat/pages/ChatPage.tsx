import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, MessageSquare, Plus, Send } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";

import { EmptyState } from "../../../components/ui/EmptyState";
import { ErrorText } from "../../../components/ui/ErrorText";
import { PageHeader } from "../../../components/ui/PageHeader";
import { buttonStyle, inputStyle, primaryStyle } from "../../../components/ui/controls";
import { WorkspaceAccess } from "../../auth/WorkspaceAccess";
import { useWorkspaceSession } from "../../auth/useWorkspaceSession";
import type { WorkspaceSession } from "../../auth/session";
import { useKnowledgeBaseOptions } from "../../knowledge-bases/api";
import { json } from "../../../lib/api";
import { formatSourceLocation } from "../../../lib/source-location";
import type { Page } from "../../../types/api";
import type { Citation, Conversation, History, Message, TurnMode } from "../api";
import { DocumentChoices } from "../components/DocumentChoices";

function CitationDetails({ citation, id }: { citation: Citation; id: string }) {
  const labels = new Set(citation.sources.map(({ location, ocr }) =>
    formatSourceLocation(location, ocr),
  ).filter(Boolean));

  return (
    <details id={id} className="rounded-lg border border-line bg-canvas px-3 py-2">
      <summary className="cursor-pointer break-words text-sm text-brand">
        [{citation.number}] {citation.filename}
      </summary>
      <div className="mt-2 grid gap-2 text-sm text-body">
        <p className="text-xs text-muted">{[...labels].join(" / ") || `Chunk ${citation.chunk_index + 1}`}</p>
        <blockquote className="whitespace-pre-wrap break-words border-l border-focus/50 pl-3">{citation.excerpt}</blockquote>
      </div>
    </details>
  );
}

function ChatMessage({ message }: { message: Message }) {
  const citationId = (number: number) => `citation-${message.id}-${number}`;
  const sourceNumbers = new Set(message.citations.map((citation) => citation.number));
  const cite = (number: number, key: number) => {
    const id = citationId(number);
    return (
      <a key={key} className="rounded bg-brand-soft px-1 text-brand underline" href={`#${id}`} onClick={() => {
        const details = document.getElementById(id);
        if (details instanceof HTMLDetailsElement) details.open = true;
      }}>[{number}]</a>
    );
  };

  return (
    <article className={`min-w-0 rounded-xl border border-line p-4 ${message.role === "user" ? "ml-auto max-w-[90%] bg-brand-soft" : "bg-surface"}`}>
      <h3 className="mb-2 text-xs font-semibold text-muted">{message.role === "user" ? "You" : "Assistant"}</h3>
      <p className="whitespace-pre-wrap break-words text-sm leading-6">
        {message.content.split(/(\[\d+\])/).map((part, index) => {
          const number = /^\[(\d+)\]$/.exec(part)?.[1];
          if (!number || !sourceNumbers.has(Number(number))) return part;
          return cite(Number(number), index);
        })}
      </p>
      {message.comparison && (
        <div className="mt-3 overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <caption className="sr-only">Comparison by document</caption>
            <thead className="bg-subtle">
              <tr>
                <th scope="col" className="p-3">Topic</th>
                {message.comparison.documents.map((item) => (
                  <th key={item.id} scope="col" className="min-w-40 p-3 [overflow-wrap:anywhere]">{item.filename}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {message.comparison.rows.map((row, index) => (
                <tr key={index} className="border-t border-line align-top">
                  <th scope="row" className="p-3 font-medium [overflow-wrap:anywhere]">{row.topic}</th>
                  {row.cells.map((cell, column) => (
                    <td key={message.comparison?.documents[column].id} className="p-3 [overflow-wrap:anywhere]">
                      {cell ? (
                        <>
                          {cell.text}
                          <span className="ml-1 inline-flex flex-wrap gap-1">{cell.citations.map((number) => cite(number, number))}</span>
                        </>
                      ) : <span className="text-muted">No supporting excerpt</span>}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {message.citations.length > 0 && (
        <div className="mt-4 grid gap-2">
          {message.citations.map((citation) => <CitationDetails key={citation.number} citation={citation} id={citationId(citation.number)} />)}
        </div>
      )}
    </article>
  );
}

function NewConversation({ session, onCreate }: { session: WorkspaceSession; onCreate: (conversation: Conversation) => void }) {
  const [selected, setSelected] = useState<string[]>([]);
  const bases = useKnowledgeBaseOptions(session);
  const create = useMutation({
    mutationFn: (title: string) => session.request<Conversation>("/conversations", json("POST", {
      title: title.trim() || "New conversation", knowledge_base_ids: selected,
    })),
    onSuccess: onCreate,
  });
  const items = bases.data?.pages.flatMap((page) => page.items) ?? [];

  if (bases.isSuccess && items.length === 0) {
    return (
      <div className="p-4 sm:p-5">
        <EmptyState icon={<MessageSquare size={23} />} title="Add sources to start chatting" description="Create a knowledge base and add documents. Once indexed, they can support answers, summaries, and comparisons." action={
          <Link className={primaryStyle} to="/knowledge-bases">Go to knowledge bases</Link>
        } />
      </div>
    );
  }

  return (
    <form className="grid gap-5 p-5 sm:p-7" onSubmit={(event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      create.mutate(String(new FormData(event.currentTarget).get("title")));
    }}>
      <div>
        <span className="mb-3 grid size-10 place-items-center rounded-xl bg-accent-soft text-accent-ink"><MessageSquare size={19} aria-hidden="true" /></span>
        <h2 className="text-lg font-semibold">New conversation</h2>
        <p className="mt-1 text-sm text-muted">Choose the collections Chat can use as sources.</p>
      </div>
      <label className="grid gap-2 text-sm">Title
        <input className={inputStyle} name="title" maxLength={200} placeholder="New conversation" />
      </label>
      <fieldset className="grid gap-2">
        <legend className="mb-2 flex items-center gap-2 text-sm"><BookOpen size={16} /> Knowledge bases</legend>
        {bases.isPending && <p className="text-sm text-muted">Loading knowledge bases…</p>}
        {items.map((base) => (
          <label className="flex items-center gap-2 rounded-lg border border-line px-3 py-2 text-sm" key={base.id}>
            <input type="checkbox" className="accent-brand" checked={selected.includes(base.id)} disabled={create.isPending || (selected.length >= 25 && !selected.includes(base.id))} onChange={(event) => {
              setSelected(event.target.checked ? [...selected, base.id] : selected.filter((id) => id !== base.id));
            }} />
            {base.name}
          </label>
        ))}
      </fieldset>
      {bases.hasNextPage && <button className={`${buttonStyle} justify-self-start`} type="button" disabled={bases.isFetchingNextPage} onClick={() => void bases.fetchNextPage()}>More knowledge bases</button>}
      <ErrorText error={bases.error ?? create.error} />
      <button className={`${primaryStyle} justify-self-start`} disabled={selected.length === 0 || create.isPending}>Start conversation</button>
    </form>
  );
}

function ConversationView({ session, id, summaryDocument, onChange, onDelete }: {
  session: WorkspaceSession;
  id: string;
  summaryDocument: { id: string; filename: string } | null;
  onChange: () => void;
  onDelete: () => void;
}) {
  const client = useQueryClient();
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState<TurnMode>(summaryDocument ? "summary" : "question");
  const [selection, setSelection] = useState<string[] | null>(summaryDocument ? [summaryDocument.id] : null);
  const [showDocuments, setShowDocuments] = useState(false);
  const [requestId, setRequestId] = useState(() => crypto.randomUUID());
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const path = `/conversations/${id}`;
  const key = [session.id, "chat", id];
  const conversation = useQuery({
    queryKey: key,
    queryFn: () => session.request<Conversation>(path),
  });
  const history = useInfiniteQuery({
    queryKey: [...key, "messages"],
    queryFn: ({ pageParam }) => session.request<History>(`${path}/messages${pageParam ? `?before_sequence=${pageParam}` : ""}`),
    initialPageParam: null as number | null,
    getNextPageParam: (page) => page.next_before_sequence ?? undefined,
  });
  const rename = useMutation({
    mutationFn: (title: string) => session.request<Conversation>(path, json("PATCH", { title })),
    onSuccess: (updated) => {
      client.setQueryData(key, updated);
      setEditing(false);
      onChange();
    },
  });
  const remove = useMutation({
    mutationFn: () => session.request<void>(path, { method: "DELETE" }),
    onSuccess: onDelete,
  });
  const messages = [...(history.data?.pages ?? [])].reverse().flatMap((page) => page.items);
  const selected = selection ?? messages.findLast((message) => message.role === "user")?.document_ids ?? [];
  const limit = mode === "summary" ? 1 : mode === "compare" ? 4 : 50;
  const content = mode === "summary" ? question.trim() || "Summarize this document." : question.trim();
  const ready = Boolean(content && conversation.data?.knowledge_base_ids.length && history.isSuccess)
    && (mode !== "summary" || selected.length === 1)
    && (mode !== "compare" || (selected.length >= 2 && selected.length <= limit));
  const send = useMutation({
    mutationFn: () => session.request(`${path}/messages`, json("POST", {
      content, request_id: requestId, mode, document_ids: selected,
    })),
    onSuccess: async () => {
      setQuestion("");
      setSelection(selected);
      setMode("question");
      setRequestId(crypto.randomUUID());
      onChange();
      await client.invalidateQueries({ queryKey: [...key, "messages"] });
    },
  });
  const updateSelection = (ids: string[]) => {
    setSelection(ids);
    setRequestId(crypto.randomUUID());
    send.reset();
  };

  return (
    <div className="flex min-h-[30rem] flex-col">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line p-4 sm:px-6">
        {editing ? (
          <form className="flex flex-wrap gap-2" onSubmit={(event: FormEvent<HTMLFormElement>) => {
            event.preventDefault();
            rename.mutate(String(new FormData(event.currentTarget).get("title")).trim());
          }}>
            <input className={`${inputStyle} max-w-64`} name="title" aria-label="Conversation title" defaultValue={conversation.data?.title} maxLength={200} required />
            <button className={primaryStyle} disabled={rename.isPending}>Save</button>
            <button className={buttonStyle} type="button" disabled={rename.isPending} onClick={() => { rename.reset(); setEditing(false); }}>Cancel</button>
          </form>
        ) : <h2 className="min-w-0 break-words font-semibold">{conversation.data?.title ?? "Conversation"}</h2>}
        {conversation.data && !editing && !deleting && (
          <div className="flex gap-2">
            <button className={buttonStyle} disabled={send.isPending} onClick={() => setEditing(true)}>Rename</button>
            <button className={buttonStyle} disabled={send.isPending} onClick={() => setDeleting(true)}>Delete</button>
          </div>
        )}
        {deleting && (
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span>Delete this conversation?</span>
            <button className={`${buttonStyle} text-danger`} disabled={remove.isPending} onClick={() => remove.mutate()}>Confirm delete</button>
            <button className={buttonStyle} disabled={remove.isPending} onClick={() => { remove.reset(); setDeleting(false); }}>Cancel</button>
          </div>
        )}
        <ErrorText error={conversation.error ?? rename.error ?? remove.error} />
      </header>
      <div className="grid flex-1 content-start gap-4 p-4 sm:p-6">
        <ErrorText error={history.error} />
        {history.isPending && <p className="text-sm text-muted">Loading messages…</p>}
        {history.isSuccess && messages.length === 0 && (
          <EmptyState icon={<MessageSquare size={23} />} title="Start with a question" description="Ask about a specific detail, or choose a task below to summarize or compare indexed documents." />
        )}
        {history.hasNextPage && <button className={`${buttonStyle} justify-self-center`} disabled={history.isFetching} onClick={() => void history.fetchNextPage()}>Load earlier messages</button>}
        {messages.map((message) => <ChatMessage key={message.id} message={message} />)}
        {send.isPending && <p role="status" className="text-sm text-brand">Finding sources and preparing an answer…</p>}
      </div>
      <form className="grid gap-3 border-t border-line p-4 sm:px-6" onSubmit={(event) => {
        event.preventDefault();
        if (ready && !deleting && !send.isPending) send.mutate();
      }}>
        {Boolean(conversation.data?.knowledge_base_ids.length) && (
          <fieldset className="grid gap-3" disabled={send.isPending || deleting}>
            <div className="flex flex-wrap items-end gap-2">
              <label className="grid gap-1 text-sm">Task
                <select className={inputStyle} value={mode} onChange={(event) => {
                  const next = event.target.value as TurnMode;
                  setMode(next);
                  setRequestId(crypto.randomUUID());
                  send.reset();
                  if (next !== "question") setShowDocuments(true);
                }}>
                  <option value="question">Ask a question</option>
                  <option value="summary">Summarize a document</option>
                  <option value="compare">Compare documents</option>
                </select>
              </label>
              <button type="button" className={buttonStyle} aria-expanded={showDocuments} onClick={() => setShowDocuments(!showDocuments)}>
                {selected.length ? `${selected.length} selected` : mode === "question" ? "All documents" : "Select documents"}
              </button>
              {selected.length > 0 && <button type="button" className={buttonStyle} onClick={() => updateSelection([])}>Clear selection</button>}
            </div>
            {summaryDocument && selected.includes(summaryDocument.id) && (
              <p className="text-sm text-muted [overflow-wrap:anywhere]">{summaryDocument.filename}</p>
            )}
            {mode !== "question" && (
              <p className="text-sm text-muted">
                {mode === "summary" ? "Select one indexed document." : "Select two to four indexed documents."}
              </p>
            )}
            {showDocuments && conversation.data?.knowledge_base_ids.map((baseId) => (
              <DocumentChoices
                key={baseId}
                session={session}
                baseId={baseId}
                selected={selected}
                limit={limit}
                onToggle={(id) => updateSelection(selected.includes(id) ? selected.filter((item) => item !== id) : [...selected, id])}
              />
            ))}
          </fieldset>
        )}
        <textarea className={inputStyle}
          aria-label={mode === "summary" ? "Summary focus" : mode === "compare" ? "Comparison topic" : "Your question"}
          placeholder={mode === "summary" ? "Optional summary focus…" : mode === "compare" ? "What should the comparison focus on?" : "Ask about your documents…"}
          value={question} onChange={(event) => {
          setQuestion(event.target.value);
          setRequestId(crypto.randomUUID());
          send.reset();
        }} rows={3} maxLength={2000} disabled={send.isPending || deleting || !conversation.data?.knowledge_base_ids.length} />
        {conversation.data?.knowledge_base_ids.length === 0 && <p className="text-sm text-muted">The knowledge bases for this conversation have been deleted.</p>}
        <ErrorText error={send.error} />
        <button className={`${primaryStyle} justify-self-end`} disabled={!ready || send.isPending || deleting}>
          <Send size={15} /> {mode === "summary" ? "Generate summary" : mode === "compare" ? "Compare" : "Send"}
        </button>
      </form>
    </div>
  );
}

function ChatWorkspace({ session }: { session: WorkspaceSession }) {
  const [params, setParams] = useSearchParams();
  const location = useLocation();
  const active = params.get("conversation");
  const summaryDocument = (location.state as { summaryDocument?: { id: string; filename: string } } | null)?.summaryDocument ?? null;
  const setActive = (id: string | null) => setParams(id ? { conversation: id } : {});
  const client = useQueryClient();
  const listKey = [session.id, "chat", "conversations"];
  const refreshList = () => {
    void client.invalidateQueries({ queryKey: listKey });
    void client.invalidateQueries({ queryKey: [session.id, "dashboard"] });
  };
  const conversations = useInfiniteQuery({
    queryKey: listKey,
    queryFn: ({ pageParam }) => session.request<Page<Conversation>>(`/conversations?page=${pageParam}`),
    initialPageParam: 1,
    getNextPageParam: (page) => page.page < page.total_pages ? page.page + 1 : undefined,
  });
  return (
    <>
      <PageHeader title="Chat" description="Ask questions across your documents and check the cited sources." />
      <div className="grid gap-4 md:grid-cols-[minmax(11rem,1fr)_minmax(0,3fr)]">
        <aside className="self-start panel p-3">
          <button className={`${primaryStyle} w-full`} onClick={() => setActive(null)}><Plus size={17} aria-hidden="true" /> New conversation</button>
          <nav aria-label="Conversation history" className="mt-3 grid gap-1">
            {conversations.isPending && <p className="p-2 text-sm text-muted">Loading conversations…</p>}
            <ErrorText error={conversations.error} />
            {conversations.isSuccess && conversations.data.pages.every((page) => page.items.length === 0) && <p className="p-2 text-sm text-muted">Your conversations will appear here.</p>}
            {conversations.data?.pages.flatMap((page) => page.items).map((item) => (
              <button key={item.id} aria-current={active === item.id ? "true" : undefined} className={`break-words rounded-md px-3 py-2 text-left text-sm ${active === item.id ? "bg-brand-soft font-medium text-brand" : "text-body hover:bg-subtle"}`} onClick={() => setActive(item.id)}>{item.title}</button>
            ))}
            {conversations.hasNextPage && <button className={buttonStyle} onClick={() => void conversations.fetchNextPage()} disabled={conversations.isFetching}>More conversations</button>}
          </nav>
        </aside>
        <section aria-label="Chat" className="min-w-0 panel">
          {active ? <ConversationView key={active} session={session} id={active} summaryDocument={summaryDocument} onChange={refreshList} onDelete={() => { setActive(null); refreshList(); }} /> :
            <NewConversation session={session} onCreate={(conversation) => { setActive(conversation.id); refreshList(); }} />}
        </section>
      </div>
    </>
  );
}

export function ChatPage() {
  const { session, setSession } = useWorkspaceSession();

  if (session) return <ChatWorkspace key={session.id} session={session} />;
  return (
    <>
      <PageHeader title="Chat" description="Ask questions across your documents and check the cited sources." />
      <WorkspaceAccess icon={MessageSquare} title="Ask your documents" onSignIn={setSession} features={[
        "Ask questions across one or more knowledge bases.",
        "Summarize one document or compare up to four indexed files.",
        "Open a citation to read the excerpt that supports an answer.",
      ]} />
    </>
  );
}
