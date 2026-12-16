import { useOutletContext } from "react-router-dom";

import type { WorkspaceSession } from "./session";

export function useWorkspaceSession() {
  return useOutletContext<{
    session: WorkspaceSession | null;
    setSession: (session: WorkspaceSession | null) => void;
    signOut: () => void;
  }>();
}
