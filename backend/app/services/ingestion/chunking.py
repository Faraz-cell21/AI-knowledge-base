import re
from bisect import bisect_right
from dataclasses import dataclass
from itertools import groupby

from pydantic import BaseModel

from app.services.ingestion.content import ContentUnit, ExtractedContent, SourceLocation

MAX_CHUNK_CHARACTERS = 1_200
CHUNK_OVERLAP_CHARACTERS = 150
WHITESPACE = re.compile(r"\s+")
NON_WHITESPACE = re.compile(r"\S")
BREAK_PATTERNS = (
    re.compile(r"\n[^\S\n]*\n"),
    re.compile(r"\n"),
    re.compile(r"[.!?。！？]\s+"),
    WHITESPACE,
)


class ChunkSource(BaseModel):
    unit_index: int
    start_offset: int
    end_offset: int
    location: SourceLocation
    ocr: bool
    ocr_confidence: float | None = None


class ChunkMetadata(BaseModel):
    parser: str
    filename: str
    mime_type: str
    title: str | None = None
    character_count: int
    ocr: bool
    sources: list[ChunkSource]


@dataclass(slots=True)
class TextChunk:
    text: str
    sources: list[ChunkSource]


def _source_group(item: tuple[int, ContentUnit]) -> tuple:
    unit = item[1]
    source = unit.source
    return source.page, source.slide, source.sheet, source.section, source.table


def _window_end(text: str, ends: list[int], start: int, *, tabular: bool) -> int:
    limit = start + MAX_CHUNK_CHARACTERS
    if limit >= len(text):
        return len(text)

    search_start = start + MAX_CHUNK_CHARACTERS * 2 // 3
    previous_unit = bisect_right(ends, limit) - 1
    if previous_unit >= 0:
        boundary = ends[previous_unit]
        if boundary >= search_start or (tabular and boundary > start):
            return boundary

    # A row that exceeds the size limit still needs to fit in multiple chunks.
    for pattern in BREAK_PATTERNS:
        matches = list(pattern.finditer(text, search_start, limit))
        if matches:
            return matches[-1].end()
    return limit


def chunk_content(content: ExtractedContent) -> list[TextChunk]:
    chunks: list[TextChunk] = []
    for (_, _, _, _, table), group in groupby(enumerate(content.units), key=_source_group):
        units = list(group)
        tabular = table is not None
        separator = "\n" if tabular else "\n\n"
        text = separator.join(unit.text for _, unit in units)
        starts: list[int] = []
        ends: list[int] = []
        offset = 0
        for _, unit in units:
            starts.append(offset)
            ends.append(offset + len(unit.text))
            offset = ends[-1] + len(separator)

        start = 0
        while first_character := NON_WHITESPACE.search(text, start):
            start = first_character.start()
            end = _window_end(text, ends, start, tabular=tabular)
            trimmed = text[start:end].rstrip()
            right = start + len(trimmed)
            sources = []
            for i in range(bisect_right(ends, start), len(units)):
                if starts[i] >= right:
                    break
                unit_index, unit = units[i]
                sources.append(
                    ChunkSource(
                        unit_index=unit_index,
                        start_offset=max(start - starts[i], 0),
                        end_offset=min(right, ends[i]) - starts[i],
                        location=unit.source,
                        ocr=unit.ocr,
                        ocr_confidence=unit.ocr_confidence,
                    )
                )
            chunks.append(TextChunk(text=trimmed, sources=sources))

            if end == len(text):
                break
            start = end
            if not tabular:
                overlap_start = end - CHUNK_OVERLAP_CHARACTERS
                if text[overlap_start - 1].isspace():
                    start = overlap_start
                else:
                    boundary = WHITESPACE.search(text, overlap_start, end)
                    start = boundary.end() if boundary else overlap_start
    return chunks
