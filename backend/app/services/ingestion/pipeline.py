import csv
from collections.abc import Callable
from pathlib import Path
from zipfile import BadZipFile

from lxml.etree import XMLSyntaxError
from openpyxl.utils.exceptions import InvalidFileException
from pymupdf import FileDataError

from app.services.ingestion.content import (
    ContentBuilder,
    ExtractedContent,
    ExtractionError,
)
from app.services.ingestion.ocr import parse_image
from app.services.ingestion.office import parse_docx, parse_pptx, parse_xlsx
from app.services.ingestion.pdf import parse_pdf
from app.services.ingestion.text import (
    parse_csv,
    parse_html,
    parse_json,
    parse_markdown,
    parse_text,
    parse_xml,
)

Parser = Callable[[Path, ContentBuilder], None]
PARSERS: dict[str, Parser] = {
    ".pdf": parse_pdf,
    ".docx": parse_docx,
    ".txt": parse_text,
    ".md": parse_markdown,
    ".json": parse_json,
    ".csv": parse_csv,
    ".xlsx": parse_xlsx,
    ".pptx": parse_pptx,
    ".html": parse_html,
    ".htm": parse_html,
    ".xml": parse_xml,
    ".png": parse_image,
    ".jpg": parse_image,
    ".jpeg": parse_image,
}


def extract_document(path: Path, extension: str) -> ExtractedContent:
    parser = PARSERS.get(extension)
    if parser is None:
        raise ExtractionError("The document format is unsupported.")
    if not path.is_file():
        raise ExtractionError("The original document is unavailable.", retryable=True)

    output = ContentBuilder(parser.__name__.removeprefix("parse_"))
    try:
        parser(path, output)
    except (
        BadZipFile,
        FileDataError,
        InvalidFileException,
        XMLSyntaxError,
        ValueError,
        RecursionError,
        csv.Error,
    ):
        raise ExtractionError("The file could not be parsed with its declared format.") from None
    if not output.content.units:
        raise ExtractionError("No readable content was found in the document.")
    return output.content
