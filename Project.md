# MemoryOS — Product Requirements & Technical Architecture

**Status:** Planning v1
**Type:** Open-source, local-first, self-hosted personal knowledge OS
**Team:** Solo + small contributor team (2–5)

---

## 1. Product Vision

MemoryOS turns scattered personal files (notes, PDFs, docs, images, code, web clippings) into a searchable, connected, AI-queryable knowledge base — entirely on the user's own machine.

**Core promise:** ask a question, get an answer grounded in *your own files*, with citations back to the exact source — not a generic AI answer.

**Guiding principle for v1:** do one thing extremely well — retrieval-grounded Q&A over a personal file vault — before expanding into graphs, agents, and multi-device sync. An open-source tool earns trust by being reliable at its core loop first.

---

## 2. Target User (v1)

**Primary persona:** a power user — student, researcher, or developer — who has years of notes/PDFs/docs scattered across folders and wants one place to ask "what do I actually know about X," with answers traceable to source.

Broader audiences (general students, teachers, casual users) are the vision for v2+, once the core engine is proven. Building UX/tone for "everyone" in v1 dilutes the product; a power-user-first build naturally generalizes downward (simpler users can use a subset of a powerful tool more easily than power users can tolerate a dumbed-down one).

**Non-goals for v1:** multi-user accounts, cloud sync, mobile app, browser extension, enterprise access control.

---

## 3. Core Decisions (locked)

| Decision | Choice | Rationale |
|---|---|---|
| Hosting model | Local-first, self-hosted | Privacy is the core value prop |
| License/model | Open-source | Community trust + contribution model |
| Architecture | Modular monolith + background worker | Small team, single-user — microservices add cost with no benefit |
| Multi-user | Single-user for v1 | Removes auth/RBAC complexity entirely |
| Default LLM | Local via Ollama | Zero-config privacy-respecting default |
| Optional LLM | Claude / OpenAI / Gemini via user-supplied API key | Power-user upgrade path, explicit opt-in |
| Vector DB | Qdrant (local/embedded mode) | Purpose-built, simple local deploy, easier for contributors than Postgres+pgvector |
| Full-text search | SQLite FTS5 | Zero extra infra, bundled with metadata store |
| Knowledge graph | Deferred to post-MVP, lightweight version first | High complexity/failure risk; sequence after search is solid |
| Deployment | Docker Compose (v1) → Tauri desktop app (v2) | Fastest path to a working, contributable product |
| UI | Local web app (React/Next.js) on localhost | No packaging overhead during core-engine phase |

---

## 4. System Architecture (Overview)

MemoryOS is organized as a modular monolith with two cooperating processes, packaged together in one Docker Compose stack:

- **App server** — serves the web UI and exposes the API for search, chat, file management, and settings.
- **Indexing worker** — watches connected folders in the background, and handles parsing, OCR, chunking, and embedding, so ingestion never blocks the user from querying.

The app server talks to two data stores: a **metadata/full-text store** (SQLite with FTS5) holding file records, extracted text chunks, tags, and lightweight relationships between files; and a **vector store** (Qdrant, running locally) holding embeddings for semantic search. When a user asks a question, the app server retrieves relevant chunks from both stores, assembles them into context, and passes that context to an LLM — either a local model via Ollama by default, or a cloud provider (Claude, OpenAI, Gemini) if the user has explicitly opted in and supplied an API key. The LLM's answer is returned to the UI along with the exact source citations used to generate it.

---

## 5. Database Design (Conceptual)

**Metadata store (SQLite):**
- **Files** — path, filename, type, content hash (for change detection), size, timestamps, and indexing status.
- **Chunks** — the text segments extracted from each file, in order, with page/section metadata where relevant, plus a reference to the corresponding vector in Qdrant.
- **Full-text index** — a search index mirroring chunk content, enabling fast keyword/grep-style search alongside semantic search.
- **Tags** — user-defined and auto-suggested labels, linked to files.
- **Relations** — a lightweight table capturing relationships between files (explicit links, shared tags, or chunks frequently retrieved together), serving as the v1 "knowledge graph" before a dedicated graph database is introduced.
- **Chat history** — past queries, answers, and the specific chunks cited, for session continuity and transparency.

**Vector store (Qdrant):**
A single collection holding chunk embeddings, with enough metadata attached to each vector (file ID, chunk ID, path, position) to trace any semantic search result back to its exact source for citation.

---

## 6. RAG Pipeline (How a Question Gets Answered)

1. **Ingestion** — the file watcher detects a new or changed file, checks it against the stored hash, and routes it to the appropriate parser if it's new or modified.
2. **Parsing** — raw text is extracted using format-appropriate tools: native parsing for Markdown/text/code, PDF text extraction for PDFs, Office-format parsers for DOCX/PPTX/XLSX, and OCR for images and scanned documents.
3. **Chunking** — extracted text is split into overlapping, semantically coherent chunks (by heading/paragraph boundaries), preserving page or section metadata for precise citation later.
4. **Embedding** — each chunk is converted into a vector using a local embedding model and stored in Qdrant, with a corresponding row in the metadata store.
5. **Query time** — a user's question triggers hybrid retrieval: semantic similarity search in Qdrant combined with keyword search via full-text search, merged and ranked together. The top results are assembled into context and passed to the LLM, which is instructed to answer only from the provided context and cite its sources.
6. **Anti-hallucination guardrail** — if retrieval doesn't surface confident matches, the system says so explicitly rather than letting the model answer from general knowledge. This honesty mechanism is the core trust proposition of the product.

The final response includes: a summary answer, the specific documents/chunks cited (with file and page/section), and — once the relations layer exists — related files worth exploring next.

---

## 7. Knowledge Graph Model (v1 → v2)

**v1 (post-MVP, not in the initial release):** only cheap, high-confidence relationships —
- Explicit links between notes (e.g., wikilinks or markdown links)
- Shared tags between files
- Co-occurrence: files whose chunks are frequently retrieved together for the same queries

This is rendered as a simple graph of files connected by weighted relationships — "related documents," not a full concept/entity graph.

**v2 (post-validation):** LLM-based entity and relationship extraction (people, concepts, projects) into a dedicated graph database. An embedded, local graph database (such as Kùzu) is worth evaluating over a full Neo4j deployment, since it keeps the same local-first, single-binary philosophy as the rest of the system. This unlocks GraphRAG-style multi-hop reasoning — genuinely connecting ideas across documents rather than just listing related files.

---

## 8. Technology Stack Summary

| Layer | Choice |
|---|---|
| Frontend | Next.js + React, Tailwind |
| Backend API | Python, FastAPI |
| Indexing worker | Python, background file-watching |
| Metadata/full-text | SQLite + FTS5 |
| Vector DB | Qdrant (local mode) |
| Parsing | Format-specific libraries for PDF, DOCX, PPTX, XLSX + OCR for images/scans |
| Embeddings | Local embedding model via Ollama or sentence-transformers |
| LLM | Ollama (default) + pluggable Claude/OpenAI/Gemini |
| Deployment | Docker Compose → Tauri desktop app (v2) |
| Graph (v2) | Kùzu (embedded) or Neo4j |

---

## 9. MVP Scope

**In:**
- Connect one or more local folders
- Real-time incremental indexing (Markdown, text, PDF, DOCX, PPTX, XLSX, images with OCR)
- Hybrid search (semantic + keyword) with a real search UI
- AI chat grounded in retrieved chunks, with inline citations to the exact file and page
- "No confident answer found" fallback instead of hallucinating
- Local LLM working out of the box, optional cloud provider key in settings
- Basic tagging (manual + auto-suggested)

**Explicitly out of MVP (v2+):**
- Full knowledge graph, entity extraction, and graph visualization
- Flashcard generation, timeline view, duplicate detection
- Multi-device sync, browser extension, mobile app
- Agent workflows / multi-step research assistant

---

## 10. Development Milestones

| Milestone | Deliverable |
|---|---|
| M1 | File ingestion and parsing pipeline for Markdown/text/PDF; metadata schema live |
| M2 | Embedding pipeline and vector indexing; incremental re-indexing on file change |
| M3 | Hybrid search returning ranked, relevant chunks |
| M4 | RAG-based chat with citation-grounded answers and a confidence fallback |
| M5 | Web UI: search, chat, source viewer, folder connection settings |
| M6 | DOCX/PPTX/XLSX/OCR parsing added; Docker Compose packaging |
| M7 | Public alpha release (open-source repo, README, contribution guide) |
| M8 | Lightweight relations layer (links/tags/co-occurrence) and basic graph view |
| M9+ | v2 planning: full knowledge graph, agent workflows, Tauri desktop app |

---

## 11. Scaling & Deployment Notes

- Single-machine, single-user assumption holds through v1 and v2. Comfortably handles tens of thousands of files on consumer hardware.
- Local LLM quality and speed depend on the user's hardware — recommended minimum specs should be documented, with a cloud provider offered as the escape hatch for slower machines.
- If enterprise or multi-user demand emerges later, that's a genuinely separate product surface (authentication, access control, multi-tenant data isolation) best treated as a distinct edition rather than a feature bolted onto v1.

---

## Open Questions for Next Discussion
- Exact embedding model choice (tradeoff between quality and speed on consumer hardware) — needs benchmarking once indexing work begins.
- Contribution and governance model for the open-source project (issue templates, proposal process for v2 graph work).
- Repository structure: single repository vs. split by component — leaning toward a single repository for a small team.
