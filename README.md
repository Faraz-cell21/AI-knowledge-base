# Universal AI Knowledge Base

A production-style, multi-user document intelligence platform powered by
Retrieval-Augmented Generation (RAG).

## Capabilities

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

Uploaded documents are extracted and split into chunks. The ingestion worker
stores each chunk with a local embedding, its source locations, and OCR metadata.
Each document reports its `chunk_count`. Owners can
inspect the chunks through
`GET /api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}/chunks`
using the `page` and `page_size` query parameters.

Chunks are capped at 1,200 characters, with up to 150 characters of overlap for
prose. Chunk indexes and source unit indexes are zero-based. Source offsets are
character offsets into the corresponding normalized unit returned by the
document's `/content` endpoint, with exclusive end offsets.

### Local embeddings

The worker embeds chunks locally through Sentence Transformers. The model,
pinned revision, vector dimension and device come from `EMBEDDING_MODEL_NAME`,
`EMBEDDING_MODEL_REVISION`, `EMBEDDING_DIMENSION` and `EMBEDDING_DEVICE` in
`.env`. The example config uses `BAAI/bge-small-en-v1.5` on CPU (384 dimensions,
up to 512 tokens per chunk). Each chunk stores its normalized vector and the
`name@revision` that produced it. Document text stays on the local
machine during inference. [BGE model card](https://huggingface.co/BAAI/bge-small-en-v1.5)

Run `make embedding-model` to cache the model before starting the worker, or
let the first ingestion job download it. The cache defaults to `storage/models`.
Use `EMBEDDING_CACHE_DIR` and `EMBEDDING_BATCH_SIZE` in `.env` to change the cache
location or batch size. Set `HF_HUB_OFFLINE=1` in the worker environment to use
only cached model files.

### Qdrant indexing and retrieval

The ingestion worker marks a document complete after saving the chunk data to
PostgreSQL and indexing the chunks in Qdrant. The migration queues previously
completed documents with saved extractions so the worker can backfill the
index. An indexing failure follows the ingestion retry policy. Document
replacement and deletion enqueue cleanup in PostgreSQL, so the worker can retry
Qdrant cleanup after an outage.

`POST /api/v1/search` accepts `query`, `knowledge_base_ids`, and optionally
`document_ids` and `limit`. It combines dense semantic search and sparse keyword
search in Qdrant, then reranks results for term coverage and source diversity.
PostgreSQL checks ownership and current document status before returning
excerpts and source locations. The development Qdrant service is available on
`127.0.0.1:6333` and stores its index in a Docker volume.

### Grounded chat and conversations

Set `GROQ_API_KEY` in the root `.env` to enable generated answers.
`GROQ_BASE_URL` and `GROQ_MODEL` select the endpoint and model; the example
config uses `openai/gpt-oss-20b`. The model must support JSON responses. When evidence is available, the backend sends
the question, recent user questions, and selected excerpts to Groq. It maps
the returned citation IDs to saved chunk text and source locations. Answers
abstain when the selected knowledge bases provide insufficient evidence.
[Groq model documentation](https://console.groq.com/docs/model/openai/gpt-oss-20b)

Sign in to the workspace, then use **AI chat** to select knowledge bases, ask
follow-up questions, and open cited passages. Conversations are saved to your account. You can rename,
reopen, or delete them from the chat screen.

| API | Behavior |
| --- | --- |
| `POST /api/v1/conversations` | Create with `knowledge_base_ids` and optional `title` |
| `GET /api/v1/conversations` | List your conversations with `page` and `page_size` |
| `GET /api/v1/conversations/{id}` | Fetch a conversation and its knowledge bases |
| `PATCH /api/v1/conversations/{id}` | Rename using `title` |
| `DELETE /api/v1/conversations/{id}` | Delete the conversation and its history |
| `GET /api/v1/conversations/{id}/messages` | Fetch history using `limit` and `before_sequence` |
| `POST /api/v1/conversations/{id}/messages` | Send `content` with an optional UUID `request_id` for safe retries |

### Dashboard and document workspace

- **Dashboard** shows account totals, recent uploads, ingestion status, and backend health.
- **Knowledge bases** lets you search, create, edit, and delete collections.
- **Documents** lets you select a collection, upload files, and track ingestion.
  Open a document to download or replace the original, retry failed ingestion,
  delete the file, or inspect extracted text and indexed chunks with source locations.

The dashboard and document screens refresh while ingestion is active. The workspace
shares a sign-in across pages. Reloading the app requires signing in again.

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
make dev     # start Postgres, Redis and Qdrant, migrate, run the app and worker
```

Edit `.env` (and `frontend/.env.local`) after `make setup` creates them.

| Command                       | What it does                                   |
| ----------------------------- | ---------------------------------------------- |
| `make backend`                | Run the FastAPI server with auto-reload        |
| `make frontend`               | Run the Vite dev server                        |
| `make worker`                 | Run the Celery ingestion worker and scheduler  |
| `make embedding-model`        | Download and cache the local embedding model   |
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
