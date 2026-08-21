# Spec: App-locations module

Status: ready-for-agent
Source of truth: docs/adr/0010-app-locations-module.md (do not re-derive or re-litigate scope, interface shape, field list, the bind-default override, or the test surface — this spec implements them)

## Problem Statement

When anyone works on MemoryOS, answering "where does my data live?" means bouncing across five configuration files that read sixteen environment variables at import time, derive filesystem paths from the source-tree location, and declare the Qdrant endpoint twice (one copy already dead). Values freeze into process-lifetime singletons the moment modules are imported, so nothing can be varied for a test without import-order tricks — which is a large part of why the codebase has zero automated tests. It also blocks the planned desktop packaging: a bundle has no stable way to point both processes at an app-owned data directory.

## Solution

One App-locations module owns *where everything lives*. It resolves a single immutable `Locations` value from the environment (same variable names as today), the two process entry points configure it once at startup, and every other part of the system either receives that value or falls back to the configured instance. Tests construct `Locations` against a temporary directory and build the real world through public interfaces — no mocks. The desktop build, when it arrives, reduces to setting the same variables when launching each sidecar.

## User Stories

1. As a developer, I want one module that answers where the data directory, database, settings file, Qdrant endpoint, model cache, and server bind live, so that I stop bouncing across five files to reason about configuration.
2. As a developer, I want `Locations` to be a plain frozen value I can construct in a test, so that building a throwaway vault world requires no mocks or monkey-patching.
3. As a developer, I want all environment reads for locations consolidated behind one resolver, so that no module hides filesystem or network I/O behind its import.
4. As a developer, I want every existing `MEMORYOS_*` variable name to keep working exactly as before, so that pulling this change breaks neither my shell habits, the systemd units, nor the ops docs.
5. As a developer, I want `MEMORYOS_BIND` as a new optional variable, so that tightening the server from LAN-reachable to loopback later is a config edit, not a code change.
6. As a developer, I want `MEMORYOS_MODEL_CACHE` as a new optional variable, so that relocating the embedding-model weights needs no code change either.
7. As a developer, I want the duplicate Qdrant endpoint declaration deleted, so that there is exactly one place where that default exists and no drift trap.
8. As a developer, I want tuning knobs (chunking sizes, top-k, gate threshold, table-row sample, max file size) left out of `Locations`, so that the interface stays small and policy stays near the code that uses it.
9. As a developer, I want CORS origins, provider/model/base-URL policy, and the API key kept out of `Locations`, so that existing governance (ADR-0006, the settings screen) is not disturbed.
10. As a developer, I want the sentence-transformers embedder to receive its cache directory as an explicit constructor argument, so that configuring the model cache does not mutate the process environment behind my back.
11. As a developer, I want `resolve()` precedence (explicit env beats built-in default) covered by exactly one test, so that the resolver's contract is pinned without a test suite explosion.
12. As a developer, I want the first world-building tests — temporary data dir, real schema initialization, real migration assertions — so that the repo gains its first automated safety net through public interfaces rather than mocks.
13. As a developer, I want the accessor-fallback contract tested (before configure, defaults apply; after configure, injected values win), so that the hybrid injection pattern is itself a verified behavior, not folklore.
14. As an AFK agent implementing this change, I want the migration to be a single pass whose intermediate states are safe, so that any call site I miss keeps working through the fallback instead of crashing.
15. As an AFK agent implementing this change, I want an explicit churn list naming every module touched, so that "done" is checkable without judgement calls.
16. As an operator running the dev stack, I want the systemd units and ops documentation to remain valid untouched, so that upgrading is pull-and-restart.
17. As an operator running the dev stack, I want the server to keep binding LAN-reachable by default, so that my other devices keep working today (a deliberate choice, recorded for revisit at desktop packaging).
18. As a future desktop user, I want the app's launch step to set the same environment variables per sidecar, so that there is no second configuration mechanism to maintain or explain.
19. As a future desktop user, I want model weights locatable inside the app-owned data directory, so that uninstalling is clean and nothing re-downloads after first run.
20. As a maintainer, I want exactly one process-level configured instance instead of sixteen import-time reads, so that "what configuration is active?" has one answer at any moment.
21. As a maintainer, I want the Qdrant endpoint modeled as a URL only, so that no speculative variant clutters the interface before an embedded adapter actually exists.
22. As a maintainer, I want this change to leave CONTEXT.md untouched, so that domain vocabulary stays about the domain and architecture plumbing is recorded in ADRs.

## Implementation Decisions

- **New module**: `memoryos_shared.locations`, exporting a frozen `Locations` dataclass with fields `data_dir`, `db_path`, `settings_path`, `qdrant_url`, `model_cache`, and `server_bind` (host plus port). This field list is closed; adding variants later (e.g. a Qdrant path) is a deliberate future interface change, not anticipated now.
- **Resolution**: one production source — environment variables. All current `MEMORYOS_*` names keep their meaning; `MEMORYOS_BIND` and `MEMORYOS_MODEL_CACHE` are added. Defaults: data directory derived from the repo layout exactly as today (the derivation logic moves into this module and is deleted everywhere else); database and settings paths derive from the data directory unless individually overridden; Qdrant defaults to the local development endpoint; model cache defaults to the HuggingFace home directory; server bind defaults to `0.0.0.0:8000`.
- **Scope boundary**: chunk/token sizes, top-k, gate threshold, max-file-size, table-row sample, CORS origins, LLM provider/model/base-URL, and the API key are NOT locations and stay governed where they are today (ADR-0006 for anything secret).
- **Hybrid injection**: the App-server lifespan and the Indexing-worker entry point each call `resolve()` then `configure()`. The shared accessors `get_embedder(...)` and `get_store(...)` gain an optional `Locations` parameter and fall back to the configured instance when omitted. Constructors that take values naturally (e.g. the vector store's URL) fall back to the configured instance's field when the argument is `None`.
- **Model cache mechanics**: the sentence-transformers backend receives its cache directory as an explicit `cache_folder` argument sourced from `Locations`; the process environment (`HF_HOME`) is not mutated. The `dummy` and `ollama` backends are otherwise unaffected.
- **Settings path**: the settings store derives its file location from `Locations.settings_path` (falling back to the configured instance), preserving the 0600-permission behavior and everything else ADR-0006 fixed.
- **Slim-downs**: both app-level config modules lose their data-directory/database declarations (keeping policy knobs); the App server's redundant Qdrant endpoint/collection declarations are deleted outright. Both database wrapper modules accept an optional `Locations` and pass through to the shared connection/schema functions; schema initialization consumes `Locations` directly at the entry points.
- **Migration**: single pass over the agreed churn list — the new module, both entry points, both database wrappers, the two shared constructors, the settings store, and the two config slim-downs. Safety comes from the fallbacks: unmigrated call sites keep current behavior, so there is no broken intermediate state.
- **Compatibility**: no environment-variable renames or deprecations; systemd units, ops docs, and startup commands remain valid untouched. Bind default intentionally remains LAN-reachable per ADR-0010 (override available via `MEMORYOS_BIND`).

## Testing Decisions

- **What makes a good test here**: exercise external behavior through public interfaces against a real temporary directory; no mocks, no patching, no import tricks. The seam is `Locations` itself — construct it, build the world, assert on what comes back.
- **World-building tests** (the bulk): construct `Locations` with a temp data dir → run schema initialization → assert tables, triggers, and the status-reason/tag-suggestions/status migrations exist and re-run idempotently. Point the vector store at a throwaway target and assert upsert/search/delete round-trips through its public methods. Construct the embedder via the `dummy` backend and assert the configured-instance wiring end to end.
- **Fallback-contract tests**: before `configure()`, accessors yield env-derived defaults; after `configure()` with an explicit `Locations`, the configured values win for both accessors and the settings-store path derivation.
- **Resolver test (exactly one)**: defaults hold with a clean environment; explicit overrides beat defaults; derived paths (database, settings) follow an overridden data directory.
- **Prior art**: none — this spec introduces the repo's first automated tests. Use pytest, with tests living beside the packages they cover; no CI assumptions beyond "pytest runs".

## Out of Scope

- Any Tauri/desktop implementation work — this spec only makes the stack *pointable*; the launcher itself is a later effort.
- An embedded-Qdrant adapter or a `Url | Path` union on the Qdrant field (candidate 6; requires revisiting ADR-0005 separately).
- Flipping the bind default to loopback (rejected for now in ADR-0010; `MEMORYOS_BIND` covers the future tightening).
- Pluggable resolution sources (config files, argv) — one production source, deliberately.
- Moving tuning knobs, CORS origins, provider policy, or secret storage; changing any default except where a variable already existed.
- Renaming or deprecating any environment variable; touching systemd units or ops docs.
- Big-bang dependency injection beyond the hybrid pattern; updating CONTEXT.md (architecture vocabulary lives in ADRs, not the domain glossary).
- Readiness probing, retry fabric, or static-export UI work (architecture-review candidates 4 and 5).

## Further Notes

- ADR-0010 is the arbiter: if this spec and the ADR appear to conflict, the ADR wins and the spec should be corrected.
- After this lands, desktop packaging reduces to: set the same variables when launching each sidecar, with `Locations` fields pointed inside the app data dir.
- The LAN-reachable bind is a conscious security posture for the current single-user-dev era; it is recorded in ADR-0010 so a future reviewer tightens it deliberately rather than "fixing" it silently.
- Expected side effect worth celebrating: this is the first change in the repo that ships with tests protecting it.
