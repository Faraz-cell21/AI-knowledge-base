import csv
import hashlib
import json
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from fastapi import HTTPException, UploadFile, status

from app.core.config import PROJECT_ROOT

STORAGE_ROOT = PROJECT_ROOT / "storage" / "documents"

MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024
UPLOAD_CHUNK_SIZE = 1024 * 1024
MAX_ARCHIVE_ENTRIES = 10_000
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 200 * 1024 * 1024
MAX_ARCHIVE_COMPRESSION_RATIO = 100

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".md",
    ".json",
    ".csv",
    ".xlsx",
    ".pptx",
    ".html",
    ".htm",
    ".xml",
    ".png",
    ".jpg",
    ".jpeg",
}

MIME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".json": "application/json",
    ".csv": "text/csv",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".html": "text/html",
    ".htm": "text/html",
    ".xml": "application/xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


@dataclass(frozen=True, slots=True)
class StoredUpload:
    storage_key: str
    original_filename: str
    file_extension: str
    mime_type: str
    file_size_bytes: int
    checksum_sha256: str


def _bad_upload(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=message,
    )


def _safe_original_filename(filename: str | None) -> str:
    if not filename:
        raise _bad_upload("A filename is required.")

    # Treat Windows and POSIX path separators identically.
    normalized = filename.replace("\\", "/")
    basename = PurePosixPath(normalized).name

    # Remove control characters and trim whitespace.
    basename = "".join(character for character in basename if character.isprintable()).strip()

    if not basename or basename in {".", ".."}:
        raise _bad_upload("The supplied filename is invalid.")

    if len(basename) > 255:
        raise _bad_upload("The filename cannot exceed 255 characters.")

    return basename


def _validate_extension(filename: str) -> str:
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise _bad_upload(
            "Unsupported file format. Supported formats: "
            "PDF, DOCX, TXT, MD, JSON, CSV, XLSX, PPTX, HTML, XML, PNG, JPG, JPEG."
        )

    return extension


def _validate_text_content(content: bytes, extension: str) -> None:
    if b"\x00" in content:
        raise _bad_upload("The uploaded file contains invalid binary content.")

    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise _bad_upload("This file must contain valid UTF-8 text.") from None

    if not decoded.strip():
        raise _bad_upload("Empty files are not accepted.")

    if extension == ".json":
        try:
            json.loads(decoded)
        except json.JSONDecodeError:
            raise _bad_upload("The uploaded JSON file is invalid.") from None

    elif extension == ".csv":
        try:
            rows = csv.reader(decoded.splitlines())
            next(rows, None)
        except csv.Error:
            raise _bad_upload("The uploaded CSV file is invalid.") from None


def _validate_office_archive(path: Path, extension: str) -> None:
    required_entries = {
        ".docx": "word/document.xml",
        ".xlsx": "xl/workbook.xml",
        ".pptx": "ppt/presentation.xml",
    }

    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()

            if not entries:
                raise _bad_upload("The uploaded Office document is empty.")

            if len(entries) > MAX_ARCHIVE_ENTRIES:
                raise _bad_upload("The Office document contains too many archive entries.")

            total_uncompressed = sum(entry.file_size for entry in entries)

            if total_uncompressed > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                raise _bad_upload("The Office document expands beyond the allowed size.")

            for entry in entries:
                if entry.file_size > 0:
                    ratio = entry.file_size / max(entry.compress_size, 1)

                    if ratio > MAX_ARCHIVE_COMPRESSION_RATIO:
                        raise _bad_upload("The Office document has a suspicious compression ratio.")

                # Reject paths that attempt to escape an extraction directory.
                # We never extract these files, but still reject unsafe archive structures.
                archive_path = PurePosixPath(entry.filename)

                if archive_path.is_absolute() or ".." in archive_path.parts:
                    raise _bad_upload("The Office document contains an unsafe archive path.")

            names = {entry.filename for entry in entries}

            if required_entries[extension] not in names:
                raise _bad_upload("The uploaded file is not a valid Office document.")

            if "[Content_Types].xml" not in names:
                raise _bad_upload("The uploaded Office document is malformed.")

    except zipfile.BadZipFile:
        raise _bad_upload("The uploaded Office document is not a valid ZIP package.") from None


def _validate_file_content(path: Path, extension: str) -> None:
    with path.open("rb") as file:
        header = file.read(16)

    if not header:
        raise _bad_upload("Empty files are not accepted.")

    if extension == ".pdf":
        if not header.startswith(b"%PDF-"):
            raise _bad_upload("The uploaded file does not contain a valid PDF signature.")

    elif extension in {".png"}:
        if not header.startswith(b"\x89PNG\r\n\x1a\n"):
            raise _bad_upload("The uploaded file does not contain a valid PNG signature.")

    elif extension in {".jpg", ".jpeg"}:
        if not header.startswith(b"\xff\xd8\xff"):
            raise _bad_upload("The uploaded file does not contain a valid JPEG signature.")

    elif extension in {".docx", ".xlsx", ".pptx"}:
        _validate_office_archive(path, extension)

    else:
        content = path.read_bytes()
        _validate_text_content(content, extension)


async def store_upload(upload: UploadFile) -> StoredUpload:
    original_filename = _safe_original_filename(upload.filename)
    extension = _validate_extension(original_filename)

    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)

    storage_id = uuid.uuid4()
    storage_filename = f"{storage_id}{extension}"
    storage_key = storage_filename

    final_path = STORAGE_ROOT / storage_filename
    temporary_path = STORAGE_ROOT / f".{storage_id}.uploading"

    file_size = 0
    checksum = hashlib.sha256()

    try:
        with temporary_path.open("xb") as destination:
            while chunk := await upload.read(UPLOAD_CHUNK_SIZE):
                file_size += len(chunk)

                if file_size > MAX_FILE_SIZE_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="The maximum allowed file size is 50 MB.",
                    )

                checksum.update(chunk)
                destination.write(chunk)

        if file_size == 0:
            raise _bad_upload("Empty files are not accepted.")

        _validate_file_content(temporary_path, extension)

        temporary_path.replace(final_path)

    except Exception:
        temporary_path.unlink(missing_ok=True)
        final_path.unlink(missing_ok=True)
        raise

    finally:
        await upload.close()

    return StoredUpload(
        storage_key=storage_key,
        original_filename=original_filename,
        file_extension=extension,
        mime_type=MIME_TYPES[extension],
        file_size_bytes=file_size,
        checksum_sha256=checksum.hexdigest(),
    )


def resolve_storage_path(storage_key: str) -> Path:
    """
    Resolve a database storage key without allowing path traversal.
    """
    if not storage_key or Path(storage_key).name != storage_key:
        raise ValueError("Invalid storage key.")

    candidate = (STORAGE_ROOT / storage_key).resolve()
    root = STORAGE_ROOT.resolve()

    if candidate.parent != root:
        raise ValueError("Storage key resolves outside the storage directory.")

    return candidate


def delete_stored_file(storage_key: str) -> None:
    path = resolve_storage_path(storage_key)
    path.unlink(missing_ok=True)


def get_stored_file(storage_key: str) -> BinaryIO:
    path = resolve_storage_path(storage_key)

    if not path.is_file():
        raise FileNotFoundError("Stored document file does not exist.")

    return path.open("rb")
