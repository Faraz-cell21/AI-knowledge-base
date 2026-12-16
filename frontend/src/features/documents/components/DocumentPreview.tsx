import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { Pagination } from "../../../components/ui/Pagination";
import { QueryError } from "../../../components/ui/QueryError";
import { buttonStyle } from "../../../components/ui/controls";
import { formatSourceLocation } from "../../../lib/source-location";
import type { Page, SourceLocation } from "../../../types/api";
import type { WorkspaceSession } from "../../auth/session";

type ExtractedContent = {
  units: { text: string; source: SourceLocation; ocr: boolean }[];
  warnings: string[];
};

type Chunk = {
  id: string;
  chunk_index: number;
  text: string;
  metadata: {
    sources: { location: SourceLocation; ocr: boolean }[];
  };
};

interface PreviewProps {
  session: WorkspaceSession;
  path: string;
  version: string;
}

const pageSize = 20;

function ExtractedText({ session, path, version }: PreviewProps) {
  const [page, setPage] = useState(1);
  const content = useQuery({
    queryKey: [session.id, "document-preview", path, version, "content"],
    queryFn: ({ signal }) => session.request<ExtractedContent>(`${path}/content`, { signal }),
  });

  if (content.error) return <QueryError error={content.error} retry={() => void content.refetch()} />;
  if (!content.data) return <p role="status" className="text-sm text-muted">Loading extracted text…</p>;

  const { units, warnings } = content.data;
  const start = (page - 1) * pageSize;
  const visible = units.slice(start, start + pageSize);

  return (
    <div className="grid gap-4">
      {warnings.length > 0 && (
        <ul className="list-disc space-y-1 rounded-lg bg-warn-soft p-4 pl-8 text-sm text-warn">
          {warnings.map((warning, index) => <li key={index}>{warning}</li>)}
        </ul>
      )}
      {visible.length ? (
        <div className="divide-y divide-line rounded-lg border border-line">
          {visible.map((unit, index) => (
            <article key={start + index} className="p-4">
              <h3 className="mb-2 text-xs text-brand [overflow-wrap:anywhere]">{formatSourceLocation(unit.source, unit.ocr) || `Excerpt ${start + index + 1}`}</h3>
              <p className="whitespace-pre-wrap text-sm leading-6 text-body [overflow-wrap:anywhere]">{unit.text}</p>
            </article>
          ))}
        </div>
      ) : <p className="text-sm text-muted">There is no extracted text for this document.</p>}
      <Pagination data={{ items: visible, page, page_size: pageSize, total: units.length, total_pages: Math.ceil(units.length / pageSize) }} onPage={setPage} />
    </div>
  );
}

function IndexedChunks({ session, path, version }: PreviewProps) {
  const [page, setPage] = useState(1);
  const chunks = useQuery({
    queryKey: [session.id, "document-preview", path, version, "chunks", page],
    queryFn: ({ signal }) => session.request<Page<Chunk>>(`${path}/chunks?page=${page}&page_size=${pageSize}`, { signal }),
  });

  if (chunks.error) return <QueryError error={chunks.error} retry={() => void chunks.refetch()} />;
  if (!chunks.data) return <p role="status" className="text-sm text-muted">Loading indexed chunks…</p>;

  return (
    <div className="grid gap-4">
      {chunks.data.items.length === 0 && <p className="text-sm text-muted">There are no indexed chunks on this page.</p>}
      {chunks.data.items.map((chunk) => {
        const sources = [...new Set(chunk.metadata.sources.map(({ location, ocr }) => formatSourceLocation(location, ocr)).filter(Boolean))];
        return (
          <article key={chunk.id} className="rounded-lg border border-line p-4">
            <h3 className="text-sm font-semibold text-ink">Chunk {chunk.chunk_index + 1}</h3>
            {sources.length > 0 && <p className="mt-1 text-xs text-brand [overflow-wrap:anywhere]">{sources.join(" / ")}</p>}
            <p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-body [overflow-wrap:anywhere]">{chunk.text}</p>
          </article>
        );
      })}
      <Pagination data={chunks.data} onPage={setPage} />
    </div>
  );
}

export function DocumentPreview(props: PreviewProps) {
  const [preview, setPreview] = useState<"text" | "chunks" | null>(null);
  const toggle = (target: "text" | "chunks") => setPreview(preview === target ? null : target);

  return (
    <section aria-label="Document preview" className="grid gap-4 panel p-5">
      <h2 className="font-semibold">Document preview</h2>
      <div className="flex flex-wrap gap-2">
        <button className={`${buttonStyle} aria-pressed:border-focus`} aria-pressed={preview === "text"} onClick={() => toggle("text")}>Extracted text</button>
        <button className={`${buttonStyle} aria-pressed:border-focus`} aria-pressed={preview === "chunks"} onClick={() => toggle("chunks")}>Indexed chunks</button>
      </div>
      {preview === "text" && <ExtractedText {...props} />}
      {preview === "chunks" && <IndexedChunks {...props} />}
    </section>
  );
}
