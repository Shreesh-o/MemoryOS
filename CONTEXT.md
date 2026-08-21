# MemoryOS

MemoryOS turns a user's scattered local files into a searchable, connected, AI-queryable personal knowledge base. Retrieval-grounded Q&A over a personal file vault is the core loop of the product.

## Language

**Vault**:
The user's connected set of files, unified for search and question-answering.
_Avoid_: Library, collection, knowledge base

**Connected folder**:
A user-linked directory that the worker watches for changes and brings into the vault.
_Avoid_: Watched folder, source folder

**Ingestion**:
The pipeline that moves a file into the vault: detect, parse, extract, chunk, embed.
_Avoid_: Indexing (when referring to the whole pipeline)

**Indexing worker**:
The background process that performs ingestion while the app server stays responsive.

**Chunk**:
A text segment extracted from a file; the unit of retrieval and citation.
_Avoid_: Passage, segment

**Embedding**:
The vector representation of a chunk, produced by the embedding model and stored in the vector store.

**Hybrid search**:
Retrieval combining semantic similarity (vector store) and keyword matching (full-text store), merged and ranked.
_Avoid_: Search, semantic search (when both arms are meant)

**Citation**:
A specific chunk, file, and page/section reference attached to an answer, tracing it back to its source.
_Avoid_: Source reference

**Confidence gate**:
The threshold check that declines to answer when retrieval returns nothing confident enough.
_Avoid_: Fallback, no-answer

**Auto-suggested tag**:
A tag proposed for a file by rules or the LLM, never applied without user confirmation.
_Avoid_: Auto-tag

**Cloud generation**:
The only online AI capability: producing chat answers and summaries via a user-configured cloud provider key. Retrieval never requires it.
_Avoid_: Local LLM, offline generation

**Related files**:
Files linked to a file by explicit links, shared tags, or co-occurrence in search results.
_Avoid_: Similar files, recommendations

**Retrieval**:
The act of pulling relevant chunks from the stores at query time, before generation.

**Source viewer**:
The UI surface showing a retrieved file or chunk with its citation details.

**App server**:
The process serving the web UI and the search, chat, file, and settings APIs.