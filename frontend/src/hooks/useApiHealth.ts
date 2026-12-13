import { useQuery } from "@tanstack/react-query";

import { apiRequest } from "../lib/api";
import type { HealthResponse } from "../types/api";

export function useApiHealth() {
  return useQuery({
    queryKey: ["system", "health"],
    queryFn: () => apiRequest<HealthResponse>("/health"),
    refetchInterval: 30_000,
  });
}