export interface HealthResponse {
    status: string;
    service: string;
    version: string;
    environment: string;
}

export interface ApiErrorResponse {
    detail?: string | { msg: string }[];
    message?: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export type SourceLocation = Partial<Record<
  "page" | "slide" | "sheet" | "section" | "line" | "table" | "row" | "path",
  string | number | null
>>;
