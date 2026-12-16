import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from shutil import which
from unittest.mock import AsyncMock, Mock

import pymupdf
import pytest
from docx import Document
from openpyxl import Workbook
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from sqlalchemy import select
from test_documents import (
    create_authenticated_user,
    create_knowledge_base,
    upload_text_document,
)

from app.db.dependencies import get_db_session
from app.models.document_chunk import DocumentChunk
from app.services import embeddings
from app.services.ingestion.chunking import MAX_CHUNK_CHARACTERS, chunk_content
from app.services.ingestion.content import (
    ContentBuilder,
    ExtractionError,
    SourceLocation,
)
from app.services.ingestion.jobs import (
    IngestionResult,
    claim_next_job,
    finish_job,
    process_next_job,
)
from app.services.ingestion.pipeline import extract_document


@pytest.fixture(autouse=True)
def vector_index(monkeypatch):
    monkeypatch.setattr("app.services.ingestion.jobs.VectorIndex.index_document", AsyncMock())


@pytest.mark.parametrize(
    ("extension", "source", "expected", "locator"),
    [
        (".txt", "line one\r\nline two", "line one\nline two", {"line": 1}),
        (".md", "# Heading\n\nContent", "Content", {"section": "Heading", "line": 2}),
        (".json", '{"outer":[{"a/b":"found"}]}', "found", {"path": "/outer/0/a~1b"}),
        (".csv", 'name,value\n"alpha,beta",found', "found", {"table": 1, "row": 2}),
        (".html", "<script>hidden</script><p>Visible text</p>", "Visible text", {}),
        (".htm", "<p>Visible text</p>", "Visible text", {}),
        (
            ".xml",
            "<root><item>Visible text</item></root>",
            "Visible text",
            {"path": "item", "line": 1},
        ),
    ],
)
def test_text_formats(tmp_path, extension, source, expected, locator):
    path = tmp_path / f"fixture{extension}"
    path.write_text(source, encoding="utf-8")

    content = extract_document(path, extension)

    unit = content.units[-1]
    assert expected in unit.text
    assert unit.source.model_dump(exclude_none=True) == locator
    assert "hidden" not in unit.text


def test_xml_rejects_doctype(tmp_path):
    path = tmp_path / "fixture.xml"
    path.write_text(
        '<!DOCTYPE root [<!ENTITY value SYSTEM "file:///etc/hostname">]><root>&value;</root>'
    )
    with pytest.raises(ExtractionError, match="DOCTYPE"):
        extract_document(path, ".xml")


def test_office_formats(tmp_path):
    word_path = tmp_path / "fixture.docx"
    word = Document()
    word.add_heading("Word heading", level=1)
    word.add_table(rows=1, cols=2).rows[0].cells[1].text = "Word cell"
    word.save(word_path)

    book_path = tmp_path / "fixture.xlsx"
    book = Workbook()
    book.active.title = "Inventory"
    book.active.append(["Stock", 42])
    book.save(book_path)
    book.close()

    slides_path = tmp_path / "fixture.pptx"
    slides = Presentation()
    slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = "Slide heading"
    slides.save(slides_path)

    word_content = extract_document(word_path, ".docx")
    assert word_content.units[-1].cells == ["", "Word cell"]
    assert word_content.units[-1].source.section == "Word heading"
    book_content = extract_document(book_path, ".xlsx")
    assert book_content.units[0].cells == ["Stock", "42"]
    assert book_content.units[0].source.sheet == "Inventory"
    slide_content = extract_document(slides_path, ".pptx")
    assert slide_content.units[0].source.slide == 1
    assert slide_content.units[0].text == "Slide heading"


@pytest.fixture
def scanned_image(tmp_path):
    if not which("tesseract"):
        pytest.skip("Tesseract is unavailable")
    font_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    if not font_path.is_file():
        pytest.skip("DejaVu font is unavailable")

    image = Image.new("RGB", (1400, 300), "white")
    font = ImageFont.truetype(str(font_path), 72)
    ImageDraw.Draw(image).text((40, 100), "Scanned invoice total", fill="black", font=font)
    path = tmp_path / "scan.png"
    image.save(path)
    return path


def test_image_ocr(scanned_image):
    content = extract_document(scanned_image, ".png")

    unit = content.units[0]
    assert "invoice" in unit.text.lower()
    assert unit.ocr
    assert unit.source.page == 1


def test_native_pdf(tmp_path):
    path = tmp_path / "native.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Native PDF text")
        pdf.save(path)

    content = extract_document(path, ".pdf")

    assert content.page_count == 1
    assert content.units[0].text == "Native PDF text"
    assert not content.units[0].ocr


def test_scanned_pdf_ocr(tmp_path, scanned_image):
    if not which("ocrmypdf"):
        pytest.skip("OCRmyPDF is unavailable")
    path = tmp_path / "scanned.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_image(page.rect, filename=scanned_image)
        pdf.save(path)

    content = extract_document(path, ".pdf")

    assert content.units[0].ocr
    assert "invoice" in content.units[0].text.lower()


def test_missing_file_is_retryable_and_unknown_format_is_not(tmp_path):
    with pytest.raises(ExtractionError) as missing:
        extract_document(tmp_path / "missing.txt", ".txt")
    assert missing.value.retryable

    with pytest.raises(ExtractionError) as unsupported:
        extract_document(tmp_path / "file.exe", ".exe")
    assert not unsupported.value.retryable


def session_factory(client):
    return asynccontextmanager(client.app.dependency_overrides[get_db_session])


def claim(client):
    async def run():
        async with session_factory(client)() as session:
            claimed = await claim_next_job(session)
            await session.commit()
            return claimed

    return asyncio.run(run())


def finish(client, claimed, outcome) -> bool:
    async def run():
        async with session_factory(client)() as session:
            recorded = await finish_job(session, claimed, outcome)
            await session.commit()
            return recorded

    return asyncio.run(run())


def document_url(knowledge_base: dict, document: dict) -> str:
    return f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents/{document['id']}"


@pytest.fixture
def embedding_model(monkeypatch):
    def encode(texts, **kwargs):
        vectors = []
        for index, _ in enumerate(texts):
            vector = [0.0] * embeddings.EMBEDDING_DIMENSION
            vector[index] = 1.0
            vectors.append(vector)
        return Mock(tolist=Mock(return_value=vectors))

    model = Mock(encode=Mock(side_effect=encode))
    monkeypatch.setattr(embeddings, "load_embedding_model", lambda: model)
    return model


def test_worker_extracts_uploaded_document(client, embedding_model):
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)
    document = upload_text_document(client, headers, knowledge_base["id"]).json()
    url = document_url(knowledge_base, document)

    assert client.get(f"{url}/content", headers=headers).status_code == 409

    assert asyncio.run(process_next_job(session_factory(client)))
    assert not asyncio.run(process_next_job(session_factory(client)))

    current = client.get(url, headers=headers).json()
    assert current["status"] == "completed"
    assert current["chunk_count"] == 1
    content = client.get(f"{url}/content", headers=headers)
    assert content.status_code == 200
    assert content.json()["units"] == [
        {"text": "Document content for testing.", "source": {"line": 1}, "ocr": False}
    ]
    chunks = client.get(f"{url}/chunks", headers=headers)
    assert chunks.status_code == 200
    chunk = chunks.json()["items"][0]
    assert chunk["text"] == "Document content for testing."
    assert chunk["chunk_index"] == 0
    assert chunk["metadata"]["filename"] == "notes.txt"
    assert chunk["metadata"]["sources"][0]["location"] == {"line": 1}
    assert "embedding" not in chunk

    async def stored_embedding():
        async with session_factory(client)() as session:
            result = await session.execute(
                select(DocumentChunk.embedding, DocumentChunk.embedding_model)
            )
            return result.one()

    vector, model_id = asyncio.run(stored_embedding())
    assert vector == [1.0] + [0.0] * (embeddings.EMBEDDING_DIMENSION - 1)
    assert model_id == embeddings.EMBEDDING_MODEL
    assert embedding_model.encode.call_args.args == ([chunk["text"]],)
    assert embedding_model.encode.call_args.kwargs["normalize_embeddings"] is True


def test_chunking_prose_bounds_overlap_and_source_offsets():
    builder = ContentBuilder("pdf")
    text = " ".join(f"word{i:03d}" for i in range(400))
    builder.add(text, SourceLocation(page=1), ocr=True, ocr_confidence=87.5)
    builder.add("Second page", SourceLocation(page=2))

    chunks = chunk_content(builder.content)

    assert len(chunks) >= 4
    preceding_end = 0
    for chunk in chunks[:-1]:
        (source,) = chunk.sources
        assert 0 < len(chunk.text) <= MAX_CHUNK_CHARACTERS
        assert source.location.page == 1
        assert source.ocr
        assert source.ocr_confidence == 87.5
        assert text[source.start_offset : source.end_offset] == chunk.text
        assert source.start_offset <= preceding_end < source.end_offset
        preceding_end = source.end_offset
    assert preceding_end == len(text)
    assert chunks[-1].text == "Second page"
    assert chunks[-1].sources[0].location.page == 2


def test_chunking_keeps_rows_together_and_tracks_oversize_rows():
    builder = ContentBuilder("xlsx")
    rows = ["a" * 700, "b" * 700, "c" * 1800, "d" * 100]
    for row, text in enumerate(rows, start=1):
        builder.add_row([text], SourceLocation(sheet="Inventory", table=1, row=row))
    builder.add_row(["other"], SourceLocation(sheet="Archive", table=1, row=1))

    chunks = chunk_content(builder.content)

    assert chunks[0].text == rows[0]
    assert chunks[1].text == rows[1]
    assert max(len(chunk.text) for chunk in chunks) == MAX_CHUNK_CHARACTERS
    row_parts = [
        rows[2][source.start_offset : source.end_offset]
        for chunk in chunks
        for source in chunk.sources
        if source.location.sheet == "Inventory" and source.location.row == 3
    ]
    assert "".join(row_parts) == rows[2]
    assert chunks[-1].text == "other"


def test_chunk_listing_paginates_and_respects_ownership_and_replacement(client, embedding_model):
    headers = create_authenticated_user(client)
    other_headers = create_authenticated_user(client, "other@example.com")
    knowledge_base = create_knowledge_base(client, headers)
    document = upload_text_document(
        client, headers, knowledge_base["id"], content=b"a" * 2400
    ).json()
    url = document_url(knowledge_base, document)
    assert client.get(f"{url}/chunks", headers=headers).status_code == 409

    assert asyncio.run(process_next_job(session_factory(client)))
    response = client.get(f"{url}/chunks?page=2&page_size=1", headers=headers)
    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert response.json()["items"][0]["chunk_index"] == 1
    assert client.get(f"{url}/chunks", headers=other_headers).status_code == 404

    replaced = client.put(
        url,
        headers=headers,
        files={"file": ("new.txt", b"Replacement content.", "text/plain")},
    )
    assert replaced.json()["chunk_count"] == 0
    assert client.get(f"{url}/chunks", headers=headers).status_code == 409

    assert asyncio.run(process_next_job(session_factory(client)))
    chunks = client.get(f"{url}/chunks", headers=headers).json()
    assert chunks["total"] == 1
    assert chunks["items"][0]["text"] == "Replacement content."


def test_retryable_error_requeues_job(client):
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)
    document = upload_text_document(client, headers, knowledge_base["id"]).json()

    claimed = claim(client)
    assert finish(client, claimed, ExtractionError("busy", retryable=True))

    url = document_url(knowledge_base, document)
    assert client.get(url, headers=headers).json()["status"] == "queued"
    assert claim(client).job_id == claimed.job_id


def test_failed_document_can_be_retried(client, embedding_model):
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)
    document = upload_text_document(client, headers, knowledge_base["id"]).json()
    url = document_url(knowledge_base, document)

    assert client.post(f"{url}/retry", headers=headers).status_code == 409

    assert finish(client, claim(client), ExtractionError("broken"))
    failed = client.get(url, headers=headers).json()
    assert failed["status"] == "failed"
    assert failed["error_message"] == "broken"

    retried = client.post(f"{url}/retry", headers=headers)
    assert retried.status_code == 200
    assert retried.json()["status"] == "queued"
    assert retried.json()["error_message"] is None

    assert asyncio.run(process_next_job(session_factory(client)))
    assert client.get(url, headers=headers).json()["status"] == "completed"


def test_invalid_embeddings_cannot_complete_ingestion(client, embedding_model):
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)
    document = upload_text_document(client, headers, knowledge_base["id"]).json()
    url = document_url(knowledge_base, document)
    embedding_model.encode.side_effect = None
    embedding_model.encode.return_value.tolist.return_value = [
        [float("nan")] * embeddings.EMBEDDING_DIMENSION
    ]

    for status in ("queued", "queued", "failed"):
        assert asyncio.run(process_next_job(session_factory(client)))
        current = client.get(url, headers=headers).json()
        assert current["status"] == status
        assert current["chunk_count"] == 0

    assert current["error_message"] == "Local embedding failed."
    assert not asyncio.run(process_next_job(session_factory(client)))


def test_result_for_replaced_document_is_discarded(client):
    headers = create_authenticated_user(client)
    knowledge_base = create_knowledge_base(client, headers)
    document = upload_text_document(client, headers, knowledge_base["id"]).json()
    url = document_url(knowledge_base, document)

    claimed = claim(client)
    replaced = client.put(
        url,
        headers=headers,
        files={"file": ("new.txt", b"Replacement content.", "text/plain")},
    )
    assert replaced.status_code == 200

    builder = ContentBuilder("text")
    builder.add("Stale content.", SourceLocation(line=1))
    vector = [1.0] + [0.0] * (embeddings.EMBEDDING_DIMENSION - 1)
    stale = IngestionResult(builder.content, chunk_content(builder.content), [vector])
    assert not finish(client, claimed, stale)
    assert client.get(url, headers=headers).json()["status"] == "queued"
