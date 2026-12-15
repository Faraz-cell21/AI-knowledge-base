import csv
import os
import signal
import subprocess
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps

from app.services.ingestion.content import (
    ContentBuilder,
    ExtractionError,
    SourceLocation,
)

MAX_OCR_PIXELS = 30_000_000
MAX_PDF_OCR_PAGES = 100


def run_ocr(program: str, args: list[str], directory: Path, timeout: int) -> str:
    with (directory / "output.txt").open("w+b") as output:
        try:
            process = subprocess.Popen(
                [program, *args],
                cwd=directory,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                env={**os.environ, "OMP_THREAD_LIMIT": "1", "TMPDIR": str(directory)},
            )
        except FileNotFoundError:
            raise ExtractionError(f"{program} is unavailable.", retryable=True) from None

        try:
            if process.wait(timeout=timeout):
                raise ExtractionError(f"{program} could not process the document.", retryable=True)
        except subprocess.TimeoutExpired:
            raise ExtractionError(
                f"{program} exceeded the OCR time limit.", retryable=True
            ) from None
        finally:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()

        output.seek(0)
        return output.read(8_000_001).decode("utf-8", errors="replace")


def ocr_pdf(source: Path, destination: Path, pages: list[int]) -> None:
    if len(pages) > MAX_PDF_OCR_PAGES:
        raise ExtractionError("The PDF exceeds the limit of 100 pages requiring OCR.")

    run_ocr(
        "ocrmypdf",
        [
            "--pages",
            ",".join(map(str, pages)),
            "--force-ocr",
            "--output-type",
            "pdf",
            "--optimize",
            "0",
            "--jobs",
            "1",
            "--skip-big",
            str(MAX_OCR_PIXELS // 1_000_000),
            "--tesseract-timeout",
            "25",
            "--invalidate-digital-signatures",
            str(source.resolve()),
            str(destination),
        ],
        destination.parent,
        timeout=300,
    )


def parse_image(path: Path, output: ContentBuilder) -> None:
    with TemporaryDirectory(prefix="ukb-image-") as temporary_directory:
        directory = Path(temporary_directory)
        converted = directory / "image.png"
        with Image.open(path) as image:
            width, height = image.size
            if width * height > MAX_OCR_PIXELS:
                raise ExtractionError("The image exceeds the allowed OCR dimensions.")
            image = ImageOps.exif_transpose(image).convert("RGBA")
            background = Image.new("RGB", image.size, "white")
            background.paste(image, mask=image.getchannel("A"))
            background.save(converted, dpi=(300, 300))

        raw = run_ocr("tesseract", [str(converted), "stdout", "tsv"], directory, timeout=60)

    if len(raw) >= 8_000_001:
        raise ExtractionError("Image OCR output exceeds the supported size.")
    lines: dict[tuple[str, str, str], list[str]] = {}
    confidence = []
    for row in csv.DictReader(StringIO(raw), delimiter="\t", quoting=csv.QUOTE_NONE):
        word = row.get("text")
        if row.get("level") == "5" and word and word.strip():
            line = (row["block_num"], row["par_num"], row["line_num"])
            lines.setdefault(line, []).append(word)
            score = float(row["conf"])
            if score >= 0:
                confidence.append(score)

    output.content.page_count = 1
    output.metadata(width=str(width), height=str(height))
    output.add(
        "\n".join(" ".join(words) for words in lines.values()),
        SourceLocation(page=1),
        ocr=True,
        ocr_confidence=round(sum(confidence) / len(confidence), 2) if confidence else None,
    )
    if not output.content.units:
        raise ExtractionError("OCR did not find readable text in the image.", retryable=True)
