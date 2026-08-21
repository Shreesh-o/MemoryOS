# Ingestion guards and per-file visibility

Every file the worker sees must end up in exactly one of three terminal states — `indexed`, `failed` (with the real error in `files.status_reason`), or `skipped` (with a reason) — never absent without a trace. Guards, applied before any parse/chunk/embed work:

- **OS/Office temp files are ignored entirely** (no DB row, no log): names starting with `~$`, editor/backup patterns (`.swp`, `.tmp`, `.part`, `.crdownload`, trailing `~`), and OS metadata (`Thumbs.db`, `.DS_Store`, `desktop.ini`). These are not user content.
- **Size cap: 50 MB** (`MEMORYOS_MAX_FILE_SIZE`). Files above it are recorded as `skipped` with reason. 50MB covers real notes/papers/slides many times over (the largest legitimate file in validation was 26MB) while excluding the pathological case that wedged ingestion for 13+ minutes.
- **Binary sniff**: for text-assumed types, the first 8KB is read; a null byte marks binary content (an image renamed `.py`) → `skipped` with reason, before chunking/embedding can produce thousands of garbage chunks.
- **Unsupported extensions** (`.twb`, `.ipynb`, …) are recorded as `skipped` with reason instead of being silently invisible.

_Considered options:_ silently ignoring oversize/binary files like temp files (rejected — the user must be able to see why their file isn't searchable); content-type detection via magic numbers for all files (rejected — extension + null-byte sniff covers the observed failure mode without new dependencies); a 10MB cap (too tight for scanned PDFs) or 200MB (lets a bad file eat the queue again).

_Consequences:_ `skipped` joins the index-status vocabulary end to end (schema literal, API, UI); `files.status_reason` carries the human-readable why for both skipped and failed rows. Legitimately large scanned PDFs over 50MB will need the cap raised or OCR-first handling later.