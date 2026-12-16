# Universal AI Knowledge Base

A production-style, multi-user document intelligence platform powered by
Retrieval-Augmented Generation (RAG).

## Planned capabilities

- Upload and manage documents across multiple knowledge bases.
- Extract content from common document formats, including scanned PDFs.
- Search documents using semantic and keyword retrieval.
- Ask questions and receive evidence-grounded answers with citations.
- Compare and reason across multiple documents.
- Manage document ingestion, indexing, and processing status.

## Technology stack

- Frontend: React, TypeScript, Vite, Bun
- Backend: Python 3.13, FastAPI
- Database: PostgreSQL
- Vector database: Qdrant
- Queue and cache: Redis
- Embeddings: Local Sentence Transformers
- LLM: Groq API

## Development status

Uploaded documents are extracted, split into chunks, and stored with source
locations and OCR metadata. Each document reports its `chunk_count`. Owners can
inspect the chunks through
`GET /api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}/chunks`
using the `page` and `page_size` query parameters.

Chunks are capped at 1,200 characters, with up to 150 characters of overlap for
prose. Chunk indexes and source unit indexes are zero-based. Source offsets are
character offsets into the corresponding normalized unit returned by the
document's `/content` endpoint, with exclusive end offsets.

The chunk migration queues documents with saved extractions. Keep the ingestion
worker running after `make migrate` so those documents are chunked from the
saved text.

## Requirements

- Python 3.13
- Bun
- Docker Engine
- Docker Compose
- Tesseract OCR
- OCRmyPDF

## Getting started

Common tasks are wrapped in the root `Makefile`. Run `make` to list them all.

```bash
make setup   # create .env files, backend venv, and install all dependencies
make dev     # start Postgres, apply migrations, run backend, worker and frontend
```

Edit `.env` (and `frontend/.env.local`) after `make setup` creates them.

| Command                       | What it does                                   |
| ----------------------------- | ---------------------------------------------- |
| `make backend`                | Run the FastAPI server with auto-reload        |
| `make frontend`               | Run the Vite dev server                        |
| `make worker`                 | Run the Celery ingestion worker and scheduler  |
| `make db`                     | Start Postgres and wait until it is healthy    |
| `make db-shell`               | Open `psql` inside the Postgres container      |
| `make db-logs`                | Follow Postgres logs                           |
| `make db-stop` / `make down`  | Stop Postgres / remove containers (data kept)  |
| `make db-reset`               | Delete all local data, recreate, and migrate   |
| `make migrate`                | Apply pending migrations                       |
| `make migration m="message"`  | Autogenerate a new migration                   |
| `make test` / `make lint`     | Run backend tests / lint backend and frontend  |
| `make format`                 | Auto-fix and format backend code               |

The API listens on `127.0.0.1:8000` by default; override with
`make backend API_HOST=0.0.0.0 API_PORT=9000`.
