import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, LogOut, MessageSquare, Plus, Send } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useOutletContext } from "react-router-dom";

import type { WorkspaceSession } from "../../../components/layout/AppLayout";

import { PageHeader } from "../../../components/ui/PageHeader";
import {
  ChatSession, json, type Citation, type Conversation, type History, type KnowledgeBase,
  type Message, type Page,
} from "../api";

const inputStyle = "w-full rounded-lg border border-white/15 bg-[#090d18] px-3 py-2 text-sm text-slate-100 focus:border-indigo-400 focus:outline-none";
const buttonStyle = "inline-flex items-center justify-center gap-2 rounded-lg border border-white/15 px-3 py-2 text-sm font-medium text-slate-200 hover:bg-white/5 disabled:opacity-50";
const primaryStyle = "inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-400 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-indigo-300 disabled:opacity-50";

function ErrorText({ error }: { error: Error | null }) {
  if (!error) return null;
  return <p role="alert" className="text-sm text-rose-300">{error.message}</p>;
}

function SignIn({ onSignIn }: { onSignIn: (session: ChatSession) => void }) {
  const [register, setRegister] = useState(false);
  const auth = useMutation({
    mutationFn: (form: FormData) => ChatSession.signIn(
      String(form.get("email")), String(form.get("password")), register,
    ),
    onSuccess: onSignIn,
  });

  return (
    <form className="grid max-w-md gap-4 rounded-xl border border-white/10 bg-white/3 p-5 sm:p-7" onSubmit={(event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      auth.mutate(new FormData(event.currentTarget));
    }}>
      <h2 className="text-lg font-semibold">{register ? "Create an account" : "Sign in to chat"}</h2>
      <label className="grid gap-2 text-sm">Email
        <input className={inputStyle} name="email" type="email" autoComplete="email" required />
      </label>
      <label className="grid gap-2 text-sm">Password
        <input className={inputStyle} name="password" type="password" autoComplete={register ? "new-password" : "current-password"} minLength={register ? 12 : 1} maxLength={128} required />
      </label>
      <ErrorText error={auth.error} />
      <div className="flex flex-wrap gap-3">
        <button className={primaryStyle} disabled={auth.isPending}>{register ? "Create account" : "Sign in"}</button>
        <button className={buttonStyle} type="button" disabled={auth.isPending} onClick={() => { auth.reset(); setRegister(!register); }}>
          {register ? "Back to sign in" : "Create an account"}
        </button>
      </div>
    </form>
  );
}

function CitationDetails({ citation, id }: { citation: Citation; id: string }) {
  const labels = new Set(citation.sources.map(({ location, ocr }) =>
    [
      location.page != null && `Page ${location.page}`,
      location.slide != null && `Slide ${location.slide}`,
      location.sheet && `Sheet ${location.sheet}`,
      location.section,
      location.table != null && `Table ${location.table}`,
      location.row != null && `Row ${location.row}`,
      location.line != null && `Line ${location.line}`,
      location.path,
      ocr && "OCR",
    ].filter(Boolean).join(" · "),
  ).filter(Boolean));

  return (
    <details id={id} className="rounded-lg border border-white/10 bg-[#090d18]/50 px-3 py-2">
      <summary className="cursor-pointer break-words text-sm text-indigo-200">
        [{citation.number}] {citation.filename}
      </summary>
      <div className="mt-2 grid gap-2 text-sm text-slate-300">
        <p className="text-xs text-slate-400">{[...labels].join(" / ") || `Chunk ${citation.chunk_index + 1}`}</p>
        <blockquote className="whitespace-pre-wrap break-words border-l border-indigo-400/50 pl-3">{citation.excerpt}</blockquote>
      </div>
    </details>
  );
}

function ChatMessage({ message }: { message: Message }) {
  const citationId = (number: number) => `citation-${message.id}-${number}`;
  const sourceNumbers = new Set(message.citations.map((citation) => citation.number));

  return (
    <article className={`rounded-xl border border-white/10 p-4 ${message.role === "user" ? "ml-auto max-w-[90%] bg-indigo-500/15" : "bg-white/3"}`}>
      <h3 className="mb-2 text-xs font-semibold text-slate-400">{message.role === "user" ? "You" : "Assistant"}</h3>
      <p className="whitespace-pre-wrap break-words text-sm leading-6">
        {message.content.split(/(\[\d+\])/).map((part, index) => {
          const number = /^\[(\d+)\]$/.exec(part)?.[1];
          if (!number || !sourceNumbers.has(Number(number))) return part;
          const id = citationId(Number(number));
          return (
            <a key={index} className="rounded bg-indigo-400/15 px-1 text-indigo-200 underline" href={`#${id}`} onClick={() => {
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

function NewConversation({ session, onCreate }: { session: ChatSession; onCreate: (conversation: Conversation) => void }) {
  const [selected, setSelected] = useState<string[]>([]);
  const bases = useInfiniteQuery({
    queryKey: ["chat", session.id, "knowledge-bases"],
    queryFn: ({ pageParam }) => session.request<Page<KnowledgeBase>>(`/knowledge-bases?page=${pageParam}`),
    initialPageParam: 1,
    getNextPageParam: (page) => page.page < page.total_pages ? page.page + 1 : undefined,
  });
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
        {bases.isPending && <p className="text-sm text-slate-400">Loading knowledge bases…</p>}
        {bases.isSuccess && items.length === 0 && <p className="text-sm text-slate-400">Create a knowledge base and upload documents before starting a conversation.</p>}
        {items.map((base) => (
          <label className="flex items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-sm" key={base.id}>
            <input type="checkbox" className="accent-indigo-400" checked={selected.includes(base.id)} disabled={create.isPending || (selected.length >= 25 && !selected.includes(base.id))} onChange={(event) => {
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

function ConversationView({ session, id, onChange, onDelete }: { session: ChatSession; id: string; onChange: () => void; onDelete: () => void }) {
  const client = useQueryClient();
  const [question, setQuestion] = useState("");
  const [requestId, setRequestId] = useState(() => crypto.randomUUID());
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const path = `/conversations/${id}`;
  const key = ["chat", session.id, id];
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
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 p-4 sm:px-6">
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
            <button className={`${buttonStyle} text-rose-300`} disabled={remove.isPending} onClick={() => remove.mutate()}>Confirm delete</button>
            <button className={buttonStyle} disabled={remove.isPending} onClick={() => { remove.reset(); setDeleting(false); }}>Cancel</button>
          </div>
        )}
        <ErrorText error={conversation.error ?? rename.error ?? remove.error} />
      </header>
      <div className="grid flex-1 content-start gap-4 p-4 sm:p-6">
        <ErrorText error={history.error} />
        {history.isPending && <p className="text-sm text-slate-400">Loading messages…</p>}
        {history.isSuccess && messages.length === 0 && <p className="text-sm text-slate-400">Ask a question about the selected knowledge bases.</p>}
        {history.hasNextPage && <button className={`${buttonStyle} justify-self-center`} disabled={history.isFetching} onClick={() => void history.fetchNextPage()}>Load earlier messages</button>}
        {messages.map((message) => <ChatMessage key={message.id} message={message} />)}
        {send.isPending && <p role="status" className="text-sm text-indigo-200">Finding sources and preparing an answer…</p>}
      </div>
      <form className="grid gap-3 border-t border-white/10 p-4 sm:px-6" onSubmit={(event) => {
        event.preventDefault();
        if (question.trim() && !send.isPending) send.mutate();
      }}>
        <textarea className={inputStyle} aria-label="Your question" placeholder="Ask about your documents…" value={question} onChange={(event) => {
          setQuestion(event.target.value);
          setRequestId(crypto.randomUUID());
          send.reset();
        }} rows={3} maxLength={2000} disabled={send.isPending || deleting || !conversation.data?.knowledge_base_ids.length} />
        {conversation.data?.knowledge_base_ids.length === 0 && <p className="text-sm text-slate-400">The knowledge bases for this conversation have been deleted.</p>}
        <ErrorText error={send.error} />
        <button className={`${primaryStyle} justify-self-end`} disabled={!question.trim() || send.isPending || deleting || !conversation.data?.knowledge_base_ids.length}><Send size={15} /> Send</button>
      </form>
    </div>
  );
}

function ChatWorkspace({ session, onSignOut }: { session: ChatSession; onSignOut: () => void }) {
  const [active, setActive] = useState<string | null>(null);
  const client = useQueryClient();
  const listKey = ["chat", session.id, "conversations"];
  const refreshList = () => void client.invalidateQueries({ queryKey: listKey });
  const conversations = useInfiniteQuery({
    queryKey: listKey,
    queryFn: ({ pageParam }) => session.request<Page<Conversation>>(`/conversations?page=${pageParam}`),
    initialPageParam: 1,
    getNextPageParam: (page) => page.page < page.total_pages ? page.page + 1 : undefined,
  });
  const logout = useMutation({
    mutationFn: () => session.signOut(),
    onSettled: () => {
      client.removeQueries({ queryKey: ["chat", session.id] });
      onSignOut();
    },
  });

  return (
    <>
      <PageHeader title="AI chat" description="Ask questions across your documents and check the cited sources." action={
        <button className={buttonStyle} onClick={() => logout.mutate()} disabled={logout.isPending}><LogOut size={15} /> Sign out</button>
      } />
      <div className="grid gap-4 lg:grid-cols-[16rem_minmax(0,1fr)]">
        <aside className="self-start rounded-xl border border-white/10 bg-white/3 p-3">
          <button className={`${buttonStyle} w-full`} onClick={() => setActive(null)}><Plus size={17} /> New conversation</button>
          <nav aria-label="Conversation history" className="mt-3 grid gap-1">
            {conversations.isPending && <p className="p-2 text-sm text-slate-400">Loading conversations…</p>}
            <ErrorText error={conversations.error} />
            {conversations.data?.pages.flatMap((page) => page.items).map((item) => (
              <button key={item.id} aria-current={active === item.id ? "true" : undefined} className={`break-words rounded-lg px-3 py-2 text-left text-sm hover:bg-white/5 ${active === item.id ? "bg-indigo-500/15 text-indigo-100" : "text-slate-300"}`} onClick={() => setActive(item.id)}>{item.title}</button>
            ))}
            {conversations.hasNextPage && <button className={buttonStyle} onClick={() => void conversations.fetchNextPage()} disabled={conversations.isFetching}>More conversations</button>}
          </nav>
        </aside>
        <section aria-label="Chat" className="min-w-0 rounded-xl border border-white/10 bg-white/3">
          {active ? <ConversationView key={active} session={session} id={active} onChange={refreshList} onDelete={() => { setActive(null); refreshList(); }} /> :
            <NewConversation session={session} onCreate={(conversation) => { setActive(conversation.id); refreshList(); }} />}
        </section>
      </div>
    </>
  );
}

export function ChatPage() {
  const { session, setSession } = useOutletContext<WorkspaceSession>();

  if (session) return <ChatWorkspace session={session} onSignOut={() => setSession(null)} />;
  return (
    <>
      <PageHeader title="AI chat" description="Ask questions across your documents and check the cited sources." />
      <SignIn onSignIn={setSession} />
    </>
  );
}
