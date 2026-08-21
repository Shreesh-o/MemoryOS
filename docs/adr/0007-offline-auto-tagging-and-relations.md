# Offline auto-categorization and relation sources

**Auto-suggested tags (fully offline, no LLM):** after indexing, each file is represented by the centroid of its chunk embeddings (mean of that file's vectors already stored in Qdrant). Suggestions come from two offline signals:

1. **Cluster labeling** — files are grouped by greedy seed clustering (cosine similarity ≥ 0.55 to an unassigned seed's centroid); each cluster gets a candidate tag from its most distinguishing terms, scored TF-IDF-style (term frequency within the cluster's chunk text, discounted by how many files contain the term), top two terms joined with `-`.
2. **Tag propagation** — a file whose centroid is cosine ≥ 0.50 to a manually-tagged file's centroid inherits a suggestion of that tag. (Lowered from the original 0.60 after measuring real centroids: the strongest non-cluster pair in the seed vault scored 0.49, so 0.60 almost never fired.)

Suggestions are written to a `tag_suggestions` table (file, tag, score) and are **never applied** to `file_tags` without the user accepting them in the UI. Each row carries a `status` (`open` / `dismissed`): dismissing flips the row to `dismissed` instead of deleting it, recompute passes regenerate only `open` rows, and a dismissed row blocks regeneration of that same (file, tag) pair — even if the score or reason later changes. The thresholds (0.55 / 0.50) are tunable constants, not tuned yet — revisit after real-vault usage.

**Label quality (tightened after real-data validation):** candidate label terms must occur ≥ 3 times across the cluster's chunks **and** appear in at least 2 distinct member files — single-file OCR flukes and one-off typos can't win. The stopword list additionally covers generic document vocabulary observed winning labels on real content (unit, page, course, chapter, explain, question, answer, notes, example, figure, table, print, agent, data, file, introduction, …). Cluster suggestion scores now carry the normalized label strength (top term's TF-IDF share, 0–1 across this recompute) instead of a constant 1.0; propagation scores remain the cosine itself.

**Relations** populate the `relations` table from three sources with different lifecycles:

- `link` (weight 1.0) — markdown wikilinks (`[[Target]]`), extracted by the worker at ingest time and resolved to a file id by filename match (case-insensitive, with or without extension). Links to not-yet-indexed files are dropped until the source file is re-ingested.
- `tag` — shared tags between two files, computed live at read time (weight = shared-tag count) rather than stored, so tag edits never leave stale rows.
- `co-occur` — two files retrieved together in one hybrid search; the server increments the pair's weight on each co-occurring search. This is a write inside the search path — accepted for a local single-user app.

_Considered options:_ LLM-generated tags (rejected — must run offline per ADR-0006); k-means over file centroids (rejected — greedy seeding is simpler and adequate at personal-vault scale); storing `tag` relations (rejected — denormalized staleness); a boolean `dismissed` column (rejected — a `status` text column matches the codebase's status-column style and leaves room for future states like `expired`).

_Consequences:_ suggestion quality depends on MiniLM centroids (good for topical grouping, weak for fine distinctions); the related-files list merges all three sources ranked by weight, surfaced in the source viewer. Dismissal memory is per (file, tag) pair and never expires — if a dismissed topic grows into the vault's main theme, it stays suppressed until the tag is attached and the suggestion row is cleaned up (recompute deletes suggestion rows whose tag has since been applied).