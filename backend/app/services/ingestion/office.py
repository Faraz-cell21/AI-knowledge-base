from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from openpyxl import load_workbook
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from app.services.ingestion.content import (
    ContentBuilder,
    ExtractionError,
    SourceLocation,
    normalize_text,
)

MAX_SHEET_COLUMNS = 1_024
MAX_SHEET_ROWS = 100_000
MAX_SHEET_CELLS = 2_000_000


def parse_docx(path: Path, output: ContentBuilder) -> None:
    document = Document(str(path))
    output.metadata(
        title=document.core_properties.title,
        author=document.core_properties.author,
        subject=document.core_properties.subject,
    )
    section = None
    table_number = 0
    for block in document.iter_inner_content():
        if isinstance(block, Paragraph):
            if block.style and block.style.name.startswith(("Heading", "Title")):
                section = normalize_text(block.text)
            output.add(block.text, SourceLocation(section=section))
        elif isinstance(block, Table):
            table_number += 1
            for row_number, row in enumerate(block.rows, start=1):
                output.add_row(
                    [cell.text for cell in row.cells],
                    SourceLocation(section=section, table=table_number, row=row_number),
                )


def parse_xlsx(path: Path, output: ContentBuilder) -> None:
    workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        output.metadata(title=workbook.properties.title, author=workbook.properties.creator)
        rows_remaining = MAX_SHEET_ROWS
        cells_remaining = MAX_SHEET_CELLS
        for sheet in workbook.worksheets:
            name = normalize_text(sheet.title)
            # Ignore possibly incorrect dimensions, and count the rows and cells actually read.
            sheet.reset_dimensions()
            for row_number, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                rows_remaining -= 1
                cells_remaining -= len(row)
                if rows_remaining < 0 or cells_remaining < 0 or len(row) > MAX_SHEET_COLUMNS:
                    raise ExtractionError("The spreadsheet exceeds the supported size.")
                output.add_row(list(row), SourceLocation(sheet=name, table=1, row=row_number))
    finally:
        workbook.close()


def parse_pptx(path: Path, output: ContentBuilder) -> None:
    presentation = Presentation(str(path))
    output.metadata(
        title=presentation.core_properties.title,
        author=presentation.core_properties.author,
        subject=presentation.core_properties.subject,
    )
    for slide_number, slide in enumerate(presentation.slides, start=1):
        title = slide.shapes.title
        section = normalize_text(title.text) if title is not None else None
        table_number = 0
        pending = list(reversed(list(slide.shapes)))
        while pending:
            shape = pending.pop()
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                pending.extend(reversed(list(shape.shapes)))
            elif shape.has_table:
                table_number += 1
                for row_number, row in enumerate(shape.table.rows, start=1):
                    output.add_row(
                        [cell.text for cell in row.cells],
                        SourceLocation(
                            slide=slide_number,
                            section=section,
                            table=table_number,
                            row=row_number,
                        ),
                    )
            elif shape.has_text_frame:
                output.add(shape.text, SourceLocation(slide=slide_number, section=section))
