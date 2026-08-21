# FTS5 query strategy with AND-to-OR fallback

Plain AND-every-token FTS5 matching was too strict for conversational queries: "chunk overlap strategy" returned nothing because the source notes lacked the word "strategy". Keyword retrieval now runs an AND query first and, only when it returns zero rows, falls back to an OR of the same tokens, letting bm25 ranking prefer documents that match more terms.

This is a keyword-search-only decision; it does not govern vector retrieval. It should be revisited once the Qdrant arm is live and hybrid ranking exists: the fallback may become unnecessary, or the merged relevance scores may need reweighting so OR-fallback hits don't dominate semantic results.