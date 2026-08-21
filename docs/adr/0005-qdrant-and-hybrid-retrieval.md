# Qdrant deployment and reciprocal-rank-fusion hybrid search

Qdrant runs as a local Docker container (ports 6333/6334, named volume for persistence), holding one collection `memoryos_chunks` sized to the embedder's dimension with cosine distance. Vector points are keyed by the SQLite `chunks.id`; payload carries only metadata — `file_id`, `chunk_id`, `path`, `filename`, `position` (chunk index), `page_number`, `section` — with chunk text fetched from SQLite, not duplicated in Qdrant.

Hybrid retrieval merges the FTS5 and Qdrant arms with reciprocal rank fusion (k=60) over chunk-level ranks, then groups to one result per file. This replaces ADR-0002's keyword-only stance as the real basis for both `/search` and `/chat`.

_Considered options:_ Qdrant in-memory (`:memory:`) or embedded local mode (rejected — not durable / separate deploy path from the Docker-based PRD); storing chunk content in the vector payload (rejected — duplicates the single source of truth in SQLite).

_Consequences:_ ADR-0002's AND/OR fallback now governs only the keyword arm; the merged RRF ranking must be validated once real embeddings land. The server and worker share the Qdrant config via `shared.qdrant_store`.