import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, MessageSquare, Plus, Send } from "lucide-react";
import { useState, type FormEvent } from "react";

import { ErrorText } from "../../../components/ui/ErrorText";
import { PageHeader } from "../../../components/ui/PageHeader";
import { buttonStyle, inputStyle, primaryStyle } from "../../../components/ui/controls";
import { SignIn } from "../../auth/SignIn";
import { useWorkspaceSession } from "../../auth/useWorkspaceSession";
import type { WorkspaceSession } from "../../auth/session";
import { useKnowledgeBaseOptions } from "../../knowledge-bases/api";
import { json } from "../../../lib/api";
import { formatSourceLocation } from "../../../lib/source-location";
import type { Page } from "../../../types/api";
import type { Citation, Conversation, History, Message } from "../api";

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

  return (
    <article className={`rounded-xl border border-line p-4 ${message.role === "user" ? "ml-auto max-w-[90%] bg-brand-soft" : "bg-surface"}`}>
      <h3 className="mb-2 text-xs font-semibold text-muted">{message.role === "user" ? "You" : "Assistant"}</h3>
      <p className="whitespace-pre-wrap break-words text-sm leading-6">
        {message.content.split(/(\[\d+\])/).map((part, index) => {
          const number = /^\[(\d+)\]$/.exec(part)?.[1];
          if (!number || !sourceNumbers.has(Number(number))) return part;
          const id = citationId(Number(number));
          return (
            <a key={index} className="rounded bg-brand-soft px-1 text-brand underline" href={`#${id}`} onClick={() => {
              const details = document.getElementById(id);
              if (details instanceof HTMLDetailsElement) details.open = true;
            }}>{part}</a>
          );
        })}
      </p>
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

  return (
    <form className="grid gap-5 p-5 sm:p-7" onSubmit={(event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      create.mutate(String(new FormData(event.currentTarget).get("title")));
    }}>
      <h2 className="flex items-center gap-2 text-lg font-semibold"><MessageSquare size={19} /> New conversation</h2>
      <label className="grid gap-2 text-sm">Title
        <input className={inputStyle} name="title" maxLength={200} placeholder="New conversation" />
      </label>
      <fieldset className="grid gap-2">
        <legend className="mb-2 flex items-center gap-2 text-sm"><BookOpen size={16} /> Knowledge bases</legend>
        {bases.isPending && <p className="text-sm text-muted">Loading knowledge bases…</p>}
        {bases.isSuccess && items.length === 0 && <p className="text-sm text-muted">Create a knowledge base and upload documents before starting a conversation.</p>}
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

function ConversationView({ session, id, onChange, onDelete }: { session: WorkspaceSession; id: string; onChange: () => void; onDelete: () => void }) {
  const client = useQueryClient();
  const [question, setQuestion] = useState("");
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
  const send = useMutation({
    mutationFn: () => session.request(`${path}/messages`, json("POST", { content: question.trim(), request_id: requestId })),
    onSuccess: async () => {
      setQuestion("");
      setRequestId(crypto.randomUUID());
      onChange();
      await client.invalidateQueries({ queryKey: [...key, "messages"] });
    },
  });
  const messages = [...(history.data?.pages ?? [])].reverse().flatMap((page) => page.items);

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
        {history.isSuccess && messages.length === 0 && <p className="text-sm text-muted">Ask a question about the selected knowledge bases.</p>}
        {history.hasNextPage && <button className={`${buttonStyle} justify-self-center`} disabled={history.isFetching} onClick={() => void history.fetchNextPage()}>Load earlier messages</button>}
        {messages.map((message) => <ChatMessage key={message.id} message={message} />)}
        {send.isPending && <p role="status" className="text-sm text-brand">Finding sources and preparing an answer…</p>}
      </div>
      <form className="grid gap-3 border-t border-line p-4 sm:px-6" onSubmit={(event) => {
        event.preventDefault();
        if (question.trim() && !send.isPending) send.mutate();
      }}>
        <textarea className={inputStyle} aria-label="Your question" placeholder="Ask about your documents…" value={question} onChange={(event) => {
          setQuestion(event.target.value);
          setRequestId(crypto.randomUUID());
          send.reset();
        }} rows={3} maxLength={2000} disabled={send.isPending || deleting || !conversation.data?.knowledge_base_ids.length} />
        {conversation.data?.knowledge_base_ids.length === 0 && <p className="text-sm text-muted">The knowledge bases for this conversation have been deleted.</p>}
        <ErrorText error={send.error} />
        <button className={`${primaryStyle} justify-self-end`} disabled={!question.trim() || send.isPending || deleting || !conversation.data?.knowledge_base_ids.length}><Send size={15} /> Send</button>
      </form>
    </div>
  );
}

function ChatWorkspace({ session }: { session: WorkspaceSession }) {
  const [active, setActive] = useState<string | null>(null);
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
      <div className="grid gap-4 lg:grid-cols-[16rem_minmax(0,1fr)]">
        <aside className="self-start panel p-3">
          <button className={`${buttonStyle} w-full`} onClick={() => setActive(null)}><Plus size={17} /> New conversation</button>
          <nav aria-label="Conversation history" className="mt-3 grid gap-1">
            {conversations.isPending && <p className="p-2 text-sm text-muted">Loading conversations…</p>}
            <ErrorText error={conversations.error} />
            {conversations.data?.pages.flatMap((page) => page.items).map((item) => (
              <button key={item.id} aria-current={active === item.id ? "true" : undefined} className={`break-words rounded-md px-3 py-2 text-left text-sm ${active === item.id ? "bg-brand-soft font-medium text-brand" : "text-body hover:bg-subtle"}`} onClick={() => setActive(item.id)}>{item.title}</button>
            ))}
            {conversations.hasNextPage && <button className={buttonStyle} onClick={() => void conversations.fetchNextPage()} disabled={conversations.isFetching}>More conversations</button>}
          </nav>
        </aside>
        <section aria-label="Chat" className="min-w-0 panel">
          {active ? <ConversationView key={active} session={session} id={active} onChange={refreshList} onDelete={() => { setActive(null); refreshList(); }} /> :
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
      <SignIn onSignIn={setSession} />
    </>
  );
}
