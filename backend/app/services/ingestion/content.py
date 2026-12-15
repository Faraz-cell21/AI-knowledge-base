import re
from unicodedata import normalize

from pydantic import BaseModel

MAX_CONTENT_CHARACTERS = 2_000_000
MAX_CONTENT_UNITS = 25_000
CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]")


class ExtractionError(Exception):
    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


def normalize_text(text: str) -> str:
    text = CONTROL_CHARACTERS.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    return normalize("NFC", text).strip()


class SourceLocation(BaseModel):
    page: int | None = None
    slide: int | None = None
    sheet: str | None = None
    section: str | None = None
    line: int | None = None
    table: int | None = None
    row: int | None = None
    path: str | None = None


class ContentUnit(BaseModel):
    text: str
    source: SourceLocation
    cells: list[str] | None = None
    ocr: bool = False
    ocr_confidence: float | None = None


class ExtractedContent(BaseModel):
    parser: str
    page_count: int | None = None
    units: list[ContentUnit]
    metadata: dict[str, str]
    warnings: list[str]


class ContentBuilder:
    def __init__(self, parser: str) -> None:
        self.content = ExtractedContent(parser=parser, units=[], metadata={}, warnings=[])
        self.characters = 0

    def add(
        self,
        text: str,
        source: SourceLocation,
        *,
        cells: list[str] | None = None,
        ocr: bool = False,
        ocr_confidence: float | None = None,
    ) -> None:
        text = normalize_text(text)
        if not text:
            return

        location_size = sum(
            len(str(value)) for value in source.model_dump(exclude_none=True).values()
        )
        self.characters += len(text) + location_size + sum(map(len, cells or ()))
        if self.characters > MAX_CONTENT_CHARACTERS or len(self.content.units) >= MAX_CONTENT_UNITS:
            raise ExtractionError("The document exceeds the extracted content limit.")

        self.content.units.append(
            ContentUnit(
                text=text,
                source=source,
                cells=cells,
                ocr=ocr,
                ocr_confidence=ocr_confidence,
            )
        )

    def add_row(self, cells: list[object], source: SourceLocation) -> None:
        values = [normalize_text(str(value)) if value is not None else "" for value in cells]
        while values and not values[-1]:
            values.pop()
        if values:
            self.add("\t".join(values), source, cells=values)

    def metadata(self, **values: str | None) -> None:
        for key, value in values.items():
            if value:
                self.content.metadata[key] = normalize_text(value)[:1000]
