# MemoryOS — how the system actually works

End-to-end documentation of the current implementation, cross-checked against
the code (not the PRD). Where behavior evolved from the original plan, the
governing ADR is cited. Last verified: Aug 2026, main @ `0916b48`.

```
Connected folder ──▶ Indexing worker ──▶ parse ──▶ chunk ──▶ embed ──▶ SQLite + Qdrant
     (POST /folders)     (scan + watch)                                    │
                                                                         ▼
Auto-tagging ◀── centroids ◀── chunks ◀── hybrid search ◀── App server ◀── UI
(confidence gate → chat generation via cloud key → citations → related files)
```

## Processes

| Piece | Runs as | Notes |
|---|---|---|
| UI (Next.js, port 3000) | `npm run dev` in `ui/`, manual | single route, client-side views |
| App server (FastAPI, port 8000) | systemd `--user` unit `memoryos-server` | all APIs; embeds queries in-process |
| Indexing worker | systemd `--user` unit `memoryos-worker` | separate process; owns ingestion |
| Qdrant (ports 6333/6334) | Docker container `memoryos-qdrant`, `--restart unless-stopped` | volume `memoryos-qdrant-data` |

Ops detail: `docs/running.md`. The Tauri demo shell (`ui/src-tauri/`,
`scripts/tauri-demo.sh`) exists only on the `feat/tauri-demo-shell` branch —
it wraps the dev server URL and bundles nothing.

## 1. Folder connection

- `POST /folders` stores the path as-given (409 on duplicate) in
  `connected_folders` with status `queued`. This row's `path` is the **only**
  machine-local absolute path in the system (ADR-0011).
- `PATCH /folders/{id}` re-points an existing Connected folder's root
  (relocation, ADR-0011): file identity is `(folder_id, relative_path)`, so
  ids, tags, relations, and citations survive. The row resets to
  `queued / 0%` and the worker handles the change on its next sync.
- The worker discovers folders at startup and re-polls
  `connected_folders` every ~30 idle seconds. A new or re-pointed root is
  not in its "started" set → full scan + watcher start; a vanished root has
  its watcher stopped. Note: a re-scan of an *unchanged* folder root is
  triggered only by real filesystem events or a worker restart — not by the
  periodic sync.

## 2. Scan and watch

- **Startup / new-root sync**: `os.walk` over the root, skipping dotfiles,
  `IGNORED_DIRS` (`.git`, `node_modules`, `.venv`, `__pycache__`, `.next`,
  `data`, …) and temp artifacts (`~$*`, `*.swp/.tmp/.part/.partial/
  .crdownload/.download`, trailing `~`, `Thumbs.db`, `.DS_Store`,
  `desktop.ini`) — temp files are ignored with **zero trace** (ADR-0008).
- **Watching**: watchdog events — created/modified → ingest, deleted → delete,
  moved → ingest destination + delete source. Deletions seen by the watcher
  remove the file outright.
- **Scan-time missing files** are marked `stale` ("missing at folder root"),
  never deleted — this is what makes a mistaken relocation recoverable
  (re-point back and the rows flip to `indexed` on the next scan, ADR-0011).
- Every file the worker sees ends up `indexed`, `failed` (real error in
  `status_reason`), or `skipped` (reason) — never absent (ADR-0008).

## 3. Ingestion guards (in order, ADR-0008)

1. size > `MEMORYOS_MAX_FILE_SIZE_MB` (default **50**) → `skipped`
2. extension not in the supported set → `skipped` ("unsupported file type")
3. text-assumed types: null byte in first 8 KB → `skipped` ("binary content")
4. otherwise parse; parse errors → `failed` with the real error

Skipped rows keep no chunks and no vectors. Re-ingest of a `skipped` file
re-runs the guards; a `stale` file whose hash still matches is restored to
`indexed` without re-embedding.

## 4. Parsing → Sections

Each parser returns flat *sections* (text + optional `page` + optional
`heading`):

| Type | Parser |
|---|---|
| md / markdown / txt | line-based; `#` lines become headings |
| code (py, ts, json, yaml, …) | plain text paragraphs, no heading logic |
| pdf | PyMuPDF per page; pages with <20 chars are OCR'd (200 dpi render + tesseract); paragraphs carry page numbers |
| docx | paragraphs; Word heading styles become headings |
| pptx | one section per slide, slide number as page, first text as heading |
| xlsx | **sheet summaries** (ADR-0009): columns, row count, first `MEMORYOS_TABLE_ROWS` (20) rows — a 5,000-row sheet is ~1 chunk, not hundreds |
| images | tesseract OCR |

## 5. Chunking

Greedy packing of sections to `MEMORYOS_CHUNK_TOKENS` (**350**) with
`MEMORYOS_CHUNK_OVERLAP` (**40**)-token overlap carried across boundaries;
oversized sections are pre-split into windows. Each chunk keeps the page of
its first located section and the first heading seen; the heading is
prefixed to the chunk text. Chunk text is the unit of retrieval and citation.

## 6. Embedding

- Backend selected by `MEMORYOS_EMBEDDER`: `sentence-transformers` (default),
  `ollama`, or `dummy` (deterministic, offline dev).
- Default model `paraphrase-multilingual-MiniLM-L12-v2`, **384-dim**,
  cosine-normalized (ADR-0004). Weights cached at `Locations.model_cache`
  (default `~/.cache/huggingface`).
- The model loads **once per process** — the worker for documents, the App
  server for queries (ADR-0004).

## 7. Storage

- **SQLite** (`Locations.db_path`, default `<repo>/data/memoryos.db`):
  `files` — identity is `(folder_id, relative_path)`, UNIQUE, plus filename,
  type, hash, size, timestamps, `index_status`, `status_reason`
  (ADR-0011; `folder_id` NULL marks migration orphans, always stale);
  `chunks` — file_id, index, content, page, section, vector_id;
  `chunks_fts` — FTS5 external-content index kept in sync by triggers;
  `tags` / `file_tags`; `tag_suggestions` (open/dismissed); `relations`;
  `chat_history`; `connected_folders`.
- **Qdrant** collection `memoryos_chunks` (cosine): one point per chunk,
  point id = SQLite chunk id; payload is metadata only — file_id, chunk_id,
  filename, position, page_number, section — **no path** and no content
  (ADR-0005 as amended by ADR-0011); text is always joined from SQLite.
- Re-ingestion deletes the file's chunks and Qdrant points before writing
  new ones; failure compensates both and marks `failed`.

## 8. Hybrid search (`GET /search`)

1. **Keyword arm**: FTS5 query, terms ANDed; on zero hits, retried ORed.
   Whether the AND pass matched is recorded as the "strong keyword" signal.
2. **Vector arm**: query embedded in-process, Qdrant top-N with cosine
   scores.
3. **Merge**: reciprocal rank fusion (k=60) over chunk ranks; best chunk per
   file wins; top `MEMORYOS_TOP_K` (8) files returned.
4. **Relevance** is an absolute RRF scale — rank #1 in both arms ≈ 100,
   #1 in one arm ≈ 50 — not min-max normalized.
5. `match` is `both` / `keyword` / `semantic`; every co-occurring file pair
   in the results increments a stored `co-occur` relation (+1.0).

## 9. Confidence gate (chat only)

`/chat` declines unless retrieval shows at least one strong signal
(ADR-0003): an exact-keyword (AND-pass) hit **or** top merged cosine
≥ `MEMORYOS_GATE_VECTOR_MIN` (**0.45**, measured: off-topic ≤ 0.29,
on-topic ≥ 0.60 on the validation vault). Rejection returns the gate
message plus up to 3 manual tag names as suggested follow-ups. `GET /search`
is deliberately permissive — weak results are still listed.

## 10. Chat generation (offline / cloud split, ADR-0006)

- Gate rejected → gate message, no LLM call.
- No API key configured → retrieval runs, citations return,
  `needsApiKey: true`, `answer` is empty. Nothing is faked.
- Key configured (stored in `data/settings.json`, 0600, never logged,
  masked in reads) → the top chunks go to Claude
  (`MEMORYOS_LLM_MODEL`, default `claude-sonnet-4-5`) with a grounded
  system prompt ("answer only from the excerpts, cite [n]"); provider
  errors surface as clean 502s.
- Summarization (`POST /files/{id}/summary`, first 10 chunks) uses the same
  key and gating. Everything else in the product runs offline, permanently.

## 11. Citations

Every chat answer and search result carries: file id, chunk id, filename,
folder (the relative parent directory — display is folder-relative
everywhere, ADR-0011), location (`p. N` for paginated sources, else the
chunk's section heading, else the filename), and an excerpt centered on the
query match. The Source viewer opens from any citation, search hit, or vault
row and shows the cited chunk, metadata, tags, summary action, and related
files.

## 12. Relations (links, shared tags, co-occurrence)

Three sources, three lifecycles (ADR-0007):

- **`link`** — markdown `[[wikilinks]]`, extracted at ingest, resolved by
  filename (case-insensitive, with/without `.md`); stored, weight 1.0,
  rebuilt on each re-ingest. Links to not-yet-indexed files are dropped
  until the source is re-ingested.
- **`tag`** — shared tags between two files, computed live at read time
  (weight = shared count); never stored, so tag edits never go stale.
- **`co-occur`** — two files retrieved in the same search; stored, +1.0 per
  co-occurring search.

`GET /files/{id}/related` merges all three (out-link ×3, in-link ×2, tag
+shared, co-occur +weight) into the Source viewer's related list.
`GET /graph` (branch `feat/relations-graph-view`, unmerged) returns the same
three sources as a full node/edge shape for the graph visualization.

## 13. Auto-suggested tags (offline, reviewable)

`POST /tags/suggest` (ADR-0007) — no LLM, no network:

1. Per-file **centroid** = mean of the file's chunk vectors (from Qdrant).
2. **Clustering**: greedy seeding, files join a cluster at cosine ≥ 0.55;
   clusters of ≥2 files get a label from their most distinguishing terms
   (TF-IDF-style; term must occur ≥3 times and appear in ≥2 member files;
   generic/stopword terms filtered).
3. **Propagation**: a file within cosine ≥ 0.50 of a manually-tagged file
   inherits a suggestion of that tag.
4. Suggestions land in `tag_suggestions` with `status='open'` and are never
   applied silently. Accept → becomes a real tag; dismiss → `dismissed`,
   which persists and blocks that (file, tag) pair from regenerating.

## 14. Configuration surface

All `MEMORYOS_*`, all optional. Locations (ADR-0010): `DATA`, `DB`,
`SETTINGS`, `QDRANT_URL`, `MODEL_CACHE`, `BIND` (default `0.0.0.0:8000` —
deliberate, see ADR-0010). Retrieval: `QDRANT_COLLECTION`, `TOP_K`,
`GATE_VECTOR_MIN`. Embedding: `EMBEDDER`, `EMBED_MODEL`, `EMBED_DIM`,
`OLLAMA_URL`. Generation: `LLM_MODEL`, `ANTHROPIC_BASE_URL`,
`CORS_ORIGINS`. Ingestion: `CHUNK_TOKENS`, `CHUNK_OVERLAP`,
`MAX_FILE_SIZE_MB`, `TABLE_ROWS`. Ops reference: `docs/running.md`.
