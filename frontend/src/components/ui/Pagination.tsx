import type { Page } from "../../types/api";
import { buttonStyle } from "./controls";

export function Pagination({ data, onPage }: {
  data: Page<unknown>;
  onPage: (page: number) => void;
}) {
  if (data.total_pages < 2 && data.page === 1) return null;

  return (
    <nav aria-label="Pagination" className="flex flex-wrap items-center justify-end gap-2 text-xs text-muted">
      <button type="button" className={buttonStyle} disabled={data.page <= 1} onClick={() => onPage(Math.min(data.page - 1, Math.max(1, data.total_pages)))}>
        Previous page
      </button>
      <span className="tabular-nums">Page {data.page} of {Math.max(1, data.total_pages)}</span>
      <button type="button" className={buttonStyle} disabled={data.page >= data.total_pages} onClick={() => onPage(data.page + 1)}>
        Next page
      </button>
    </nav>
  );
}
