# Embedding model: sentence-transformers multilingual MiniLM

The PRD left the embedding model open pending benchmarking. We resolved it to `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (118M params, 384-dim, CPU-friendly, multilingual), used by both the indexing worker and the app server's query path, behind a pluggable `Embedder` interface (`MEMORYOS_EMBEDDER=sentence-transformers|ollama|dummy`).

_Considered options:_ Ollama `nomic-embed-text` (rejected — Ollama isn't installed on the dev host and it would add a second long-running runtime); `BAAI/bge-m3` (better raw quality, ~3x memory, deferred to a later quality pass); a dummy deterministic embedder (kept as a network-free dev fallback so the pipeline runs end-to-end without a model download).

_Consequences:_ the model loads once in the worker and once in the app server (~1–2GB RAM total); the query path embeds in-process. This is a reversible choice — the `Embedder` interface makes swapping cheap — and the PRD's planned benchmarking (M2) should re-confirm it before lock-in.