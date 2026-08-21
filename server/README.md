# MemoryOS Server

FastAPI app server for MemoryOS — the API surface for the web UI, backed by
SQLite. Implements the metadata store, FTS5 hybrid search (keyword arm), and
the chat endpoint with a stubbed LLM. The indexing worker, embeddings, and
Qdrant integration are intentionally not built yet.

## Run locally

```bash
cd server
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed            # optional: load sample vault data
uvicorn app.main:app --reload --port 8000
```

Open the interactive docs at <http://localhost:8000/docs>.

## Environment variables

| Var | Default | Meaning |
|---|---|---|
| `MEMORYOS_DB` | `server/data/memoryos.db` | SQLite database path |
| `MEMORYOS_CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | comma-separated CORS origins |
| `MEMORYOS_LLM` | `stub` | LLM backend (`stub` for now) |
| `MEMORYOS_TOP_K` | `8` | default retrieval depth for search |

## Endpoints

- `GET /files` — list vault files (+ status/type/q filters)
- `GET /tags` — list tags
- `POST /files/{id}/tags` — attach a manual tag to a file
- `GET /folders` — list connected folders with per-folder stats
- `POST /folders` — register a folder to watch (`{"path": "..."}`)
- `GET /search?q=` — hybrid search (FTS5 keyword arm; vector arm stubbed)
- `POST /chat` — `{"query": "..."}` → answer + citations (LLM stubbed)
- `GET /health` — liveness

## Database

Schema is created idempotently at startup (`app.db.init_db`). Tables: `files`,
`chunks`, `chunks_fts` (FTS5 external-content table with sync triggers), `tags`,
`file_tags`, `relations`, `chat_history`, and `connected_folders`. Reset with:

```bash
python -m app.seed --reset
```