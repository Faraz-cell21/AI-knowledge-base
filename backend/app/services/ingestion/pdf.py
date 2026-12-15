from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf

from app.services.ingestion.content import (
    ContentBuilder,
    ExtractionError,
    SourceLocation,
    normalize_text,
)
from app.services.ingestion.ocr import ocr_pdf

MAX_PDF_PAGES = 500


def parse_pdf(path: Path, output: ContentBuilder) -> None:
    pending = []
    pages = []
    with pymupdf.open(path) as document:
        if document.needs_pass:
            raise ExtractionError("Password-protected PDFs are unsupported.")
        if document.page_count > MAX_PDF_PAGES:
            raise ExtractionError("The PDF exceeds the limit of 500 pages.")
        output.content.page_count = document.page_count
        metadata = document.metadata or {}
        output.metadata(
            title=metadata.get("title"),
            author=metadata.get("author"),
            subject=metadata.get("subject"),
        )
        native_characters = 0
        for number, page in enumerate(document, start=1):
            text = normalize_text(page.get_text(sort=True))
            native_characters += len(text)
            if native_characters > 2_000_000:
                raise ExtractionError("The PDF exceeds the extracted content limit.")
            if not text and page.get_bboxlog():
                pending.append(number)
            pages.append(text)

    if pending:
        with TemporaryDirectory(prefix="ukb-pdf-") as temporary_directory:
            destination = Path(temporary_directory) / "ocr.pdf"
            ocr_pdf(path, destination, pending)
            with pymupdf.open(destination) as recognized:
                if recognized.page_count != len(pages):
                    raise ExtractionError("OCR returned an unexpected page count.", retryable=True)
                for number in pending:
                    text = normalize_text(recognized[number - 1].get_text(sort=True))
                    native_characters += len(text)
                    if native_characters > 2_000_000:
                        raise ExtractionError("The PDF exceeds the extracted content limit.")
                    pages[number - 1] = text
                    if not text:
                        output.content.warnings.append(
                            f"OCR found no readable text on page {number}."
                        )

    if pending and not any(pages[number - 1] for number in pending):
        if not any(pages):
            raise ExtractionError("OCR did not find readable text in the PDF.", retryable=True)

    ocr_pages = set(pending)
    for number, text in enumerate(pages, start=1):
        output.add(text, SourceLocation(page=number), ocr=number in ocr_pages)
