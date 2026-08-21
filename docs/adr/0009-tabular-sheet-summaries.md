# Tabular files are represented by sheet summaries, not flattened rows

Spreadsheet chunks are built per sheet as a summary — sheet name, column headers, row count, and the first 20 data rows (`MEMORYOS_TABLE_ROWS`) rendered as text — rather than one chunk per table row. A 5,000-row xlsx therefore contributes ~1 chunk per sheet instead of 439.

The tradeoff, deliberately taken: individual rows deep in a large spreadsheet are **not searchable** in exchange for one file not dominating the vault's index, vector space, and tag clustering (validation showed a single xlsx producing 50% of all chunks). Small spreadsheets (≤ sample size) remain fully searchable; the header block keeps column names findable ("which file has a Score column").

_Considered options:_ capping chunks per tabular file but keeping row detail up to the cap (rejected — still floods with near-duplicate row chunks and makes the cap arbitrary); dropping spreadsheets from indexing entirely (rejected — headers and small sheets carry real signal); embedding numeric aggregates per column (deferred — needs real design, no evidence of demand yet).

_Consequences:_ queries about specific late-row values will miss; acceptable until a concrete need appears. Applies to xlsx today; CSV inherits the same treatment if support is added.