import { useInfiniteQuery } from "@tanstack/react-query";

import type { Page } from "../../types/api";
import type { WorkspaceSession } from "../auth/session";

export interface KnowledgeBase {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export function useKnowledgeBaseOptions(session: WorkspaceSession) {
  return useInfiniteQuery({
    queryKey: [session.id, "knowledge-bases", "options"],
    queryFn: ({ pageParam, signal }) => session.request<Page<KnowledgeBase>>(
      `/knowledge-bases?page=${pageParam}`, { signal },
    ),
    initialPageParam: 1,
    getNextPageParam: (page) => page.page < page.total_pages ? page.page + 1 : undefined,
  });
}
