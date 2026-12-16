import type { SourceLocation } from "../types/api";

export function formatSourceLocation(location: SourceLocation, ocr = false) {
  return [
    location.page != null && `Page ${location.page}`,
    location.slide != null && `Slide ${location.slide}`,
    location.sheet && `Sheet ${location.sheet}`,
    location.section,
    location.table != null && `Table ${location.table}`,
    location.row != null && `Row ${location.row}`,
    location.line != null && `Line ${location.line}`,
    location.path,
    ocr && "OCR",
  ].filter(Boolean).join(" · ");
}
