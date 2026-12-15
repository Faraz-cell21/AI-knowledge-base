import csv
import json
from collections.abc import Iterator
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString
from lxml import etree
from markdown_it import MarkdownIt

from app.services.ingestion.content import (
    ContentBuilder,
    ExtractionError,
    SourceLocation,
    normalize_text,
)


def parse_text(path: Path, output: ContentBuilder) -> None:
    output.add(path.read_text(encoding="utf-8-sig"), SourceLocation(line=1))


def parse_markdown(path: Path, output: ContentBuilder) -> None:
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    start = 0
    section = None
    for token in MarkdownIt("commonmark").parse(text):
        if token.type == "heading_open" and token.map:
            heading_line, heading_end = token.map
            output.add(
                "\n".join(lines[start:heading_line]),
                SourceLocation(section=section, line=start + 1),
            )
            section = normalize_text(lines[heading_line].strip().strip("#").strip())
            if "title" not in output.content.metadata:
                output.metadata(title=section)
            start = heading_end
            output.add(section, SourceLocation(section=section, line=heading_line + 1))
    output.add("\n".join(lines[start:]), SourceLocation(section=section, line=start + 1))


def json_leaves(value: object, path: str = "", depth: int = 0) -> Iterator[tuple[str, object]]:
    if depth > 100:
        raise ExtractionError("The JSON document exceeds the supported nesting depth.")
    if isinstance(value, dict) and value:
        for key, child in value.items():
            segment = key.replace("~", "~0").replace("/", "~1")
            yield from json_leaves(child, f"{path}/{segment}", depth + 1)
    elif isinstance(value, list) and value:
        for index, child in enumerate(value):
            yield from json_leaves(child, f"{path}/{index}", depth + 1)
    else:
        yield path, value


def parse_json(path: Path, output: ContentBuilder) -> None:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    for pointer, value in json_leaves(data):
        label = normalize_text(pointer)
        rendered = json.dumps(value, ensure_ascii=True) if not isinstance(value, str) else value
        output.add(f"{label or '(root)'}: {rendered}", SourceLocation(path=label))


def parse_csv(path: Path, output: ContentBuilder) -> None:
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row_index, row in enumerate(csv.reader(source, strict=True), start=1):
            output.add_row(row, SourceLocation(table=1, row=row_index))


def parse_html(path: Path, output: ContentBuilder) -> None:
    soup = BeautifulSoup(path.read_text(encoding="utf-8-sig"), "lxml")
    if soup.title:
        output.metadata(title=soup.title.get_text(" ", strip=True))
    for tag in soup(["head", "script", "style", "template", "noscript"]):
        tag.decompose()
    for comment in soup.find_all(string=lambda value: isinstance(value, Comment)):
        comment.extract()
    for tag in soup(["br", "p", "li", "div", "tr", "h1", "h2", "h3", "h4", "h5", "h6"]):
        tag.append(NavigableString("\n"))
    output.add(soup.get_text(" "), SourceLocation())


def parse_xml(path: Path, output: ContentBuilder) -> None:
    parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    document = etree.parse(str(path), parser)
    if document.docinfo.doctype:
        raise ExtractionError("XML documents containing a DOCTYPE are unsupported.")

    output.metadata(root_element=str(document.getroot().tag))
    for event, element in etree.iterwalk(document, events=("start", "end")):
        if not isinstance(element.tag, str):
            continue
        location = SourceLocation(path=document.getelementpath(element), line=element.sourceline)
        if event == "start":
            attributes = [f"{key}={value}" for key, value in element.attrib.items()]
            output.add("\n".join([*attributes, element.text or ""]), location)
        else:
            output.add(element.tail or "", location)
