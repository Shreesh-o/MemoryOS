# Confidence gate scope: zero-result only

The confidence gate currently declines to answer only when retrieval returns zero results; it does not fire on low-relevance-but-nonzero results. The product promise ("no confident answer found" instead of hallucinating) implies a relevance threshold, not just an empty retrieval set.

This is a known gap versus the PRD. Score-thresholding — firing the gate when the top hit's relevance falls below a threshold — is the follow-up, scoped to milestone **M4** (RAG-based chat with citation-grounded answers and a confidence fallback) so it isn't lost when the vector arm and real LLM arrive. Until then, nonzero-but-weak retrieval produces an answer with citations, which is the pragmatic stub behavior.

## Resolution (M4 pulled forward after real-data validation)

Validation on a real college vault showed the gate could never fire: the FTS AND→OR fallback matches *something* for every query and the vector arm always returns nearest neighbors — "explain photosynthesis" returned four citations. The gate now rejects unless retrieval shows at least one **strong signal**:

- an exact-keyword hit (the FTS **AND** pass produced results), **or**
- a vector hit with cosine similarity ≥ **0.45** (`MEMORYOS_GATE_VECTOR_MIN`) for the top merged chunk.

0.45 was chosen from measured distributions on the validation corpus — off-topic queries ("explain photosynthesis" 0.29, "dinner recipes" 0.20) vs genuinely relevant ones ("linear regression formula" 0.74, "cloud service models IaaS PaaS SaaS" 0.68, "naive bayes classifier" 0.61) leave a wide gap with the threshold sitting near its middle. The known hard case ("cloud service models", where the legitimately relevant Unit PDF ranked below the syllabus) also passes on keyword strength alone. The threshold is a tunable constant expected to move once tested against more vaults.

Scope note: the gate applies to `/chat` (where the product promise lives). `/search` stays permissive — weak results are still listed for the user to judge.