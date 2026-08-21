# Offline retrieval, cloud-only generation, and local API-key storage

This reverses the expectation in ADR-0004 that chat generation would eventually run on a local model. The product split is now permanent:

- **Offline, forever, no internet and no API key:** file reading, OCR, keyword + semantic search, file linking, and categorization/tagging. The MiniLM embedding model stays — it represents meaning for search only and never generates text.
- **Cloud-only, user-supplied key:** generative features — chat answers and file summarization — call a hosted provider (Claude first; the provider interface leaves room for OpenAI/Gemini). No local generative LLM is installed or bundled (explicitly no Ollama chat model): multi-GB installs are rejected for laptop disk/RAM constraints, and the user prefers optional cloud AI over mandatory local AI.

Without a configured key, `/chat` and summarization still run real retrieval and return the retrieved sources, with `needsApiKey: true` (an additive field on the existing response shapes — nothing else about the shapes changes). The UI states plainly that generative answers need a key; no fake or stubbed answer text is produced in that state.

**API key storage (security-reviewable):** the key lives in `data/settings.json` next to the SQLite database — `{"provider": "anthropic", "api_key": "…"}` — written with `0600` permissions. It is never logged, never included in any API response (reads return provider + masked tail only), and leaves the machine only in the `x-api-key` header to the provider's API endpoint. Plaintext-on-disk is the accepted tradeoff for zero extra dependencies; an OS keyring is the upgrade path if ever needed.

_Considered options:_ Ollama/llama.cpp local generation (rejected — multi-GB, against the product decision); storing the key in the SQLite DB (rejected — mixes secrets with indexed content and makes backups leak secrets); environment-variable-only configuration (rejected — the key is a user setting, not a deployment setting).

_Consequences:_ generation features are unusable offline by design; retrieval quality work continues to pay off with no key configured. The `MEMORYOS_LLM` stub backend is removed.