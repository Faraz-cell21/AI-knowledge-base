import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { ErrorText } from "../../../components/ui/ErrorText";
import { buttonStyle } from "../../../components/ui/controls";
import type { Page } from "../../../types/api";
import type { WorkspaceSession } from "../../auth/session";
import { documentsPath, documentStatusLabels, isProcessing, type DocumentRecord } from "../../documents/api";

export function DocumentChoices({ session, baseId, selected, limit, onToggle }: {
  session: WorkspaceSession;
  baseId: string;
  selected: string[];
  limit: number;
  onToggle: (id: string) => void;
}) {
  const base = useQuery({
    queryKey: [session.id, "chat", "document-base", baseId],
    queryFn: ({ signal }) => session.request<{ name: string }>(`/knowledge-bases/${baseId}`, { signal }),
  });
  const documents = useInfiniteQuery({
    queryKey: [session.id, "chat", "document-choices", baseId],
    queryFn: ({ pageParam, signal }) =>
      session.request<Page<DocumentRecord>>(`${documentsPath(baseId)}?page=${pageParam}`, { signal }),
    initialPageParam: 1,
    getNextPageParam: (page) => page.page < page.total_pages ? page.page + 1 : undefined,
    refetchInterval: (query) =>
      query.state.data?.pages.some((page) => page.items.some((item) => isProcessing(item.status)))
        ? 3000 : false,
  });
  const items = documents.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <fieldset className="grid gap-2 rounded-lg border border-line px-3 pb-3">
      <legend className="px-1 text-sm font-medium">{base.data?.name ?? "Knowledge base"}</legend>
      <ErrorText error={documents.error ?? base.error} />
      {documents.isPending && <p className="text-sm text-muted">Loading documents…</p>}
      {documents.isSuccess && items.length === 0 && <p className="text-sm text-muted">No documents in this knowledge base.</p>}
      {items.map((item) => (
        <label key={item.id} className="flex items-start gap-2 text-sm">
          <input
            type="checkbox"
            className="mt-1 accent-brand"
            checked={selected.includes(item.id)}
            disabled={!selected.includes(item.id) && (selected.length >= limit || item.status !== "completed" || !item.chunk_count)}
            onChange={() => onToggle(item.id)}
          />
          <span className="min-w-0 [overflow-wrap:anywhere]">
            {item.original_filename}
            {item.status !== "completed" && <span className="ml-2 text-xs text-muted">{documentStatusLabels[item.status]}</span>}
          </span>
        </label>
      ))}
      {documents.hasNextPage && (
        <button type="button" className={`${buttonStyle} justify-self-start`} disabled={documents.isFetchingNextPage} onClick={() => void documents.fetchNextPage()}>
          More documents
        </button>
      )}
    </fieldset>
  );
}
