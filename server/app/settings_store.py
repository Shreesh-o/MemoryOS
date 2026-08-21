"""Local settings storage for MemoryOS.

The cloud API key lives in ``<data dir>/settings.json`` with 0600 permissions
(docs/adr/0006-offline-retrieval-cloud-generation.md). The file's location
comes from the configured Locations (docs/adr/0010); it is never logged and
never returned in full by any API response — reads expose the provider name
and a masked tail only.
"""

import json
import os
import stat

from memoryos_shared.locations import Locations, current

DEFAULT_PROVIDER = "anthropic"

PROVIDERS: dict[str, dict[str, str]] = {
    "anthropic": {
        "label": "Claude",
        "model": os.environ.get("MEMORYOS_LLM_MODEL", "claude-sonnet-4-5"),
        "base_url": os.environ.get("MEMORYOS_ANTHROPIC_BASE_URL", "https://api.anthropic.com"),
    },
    "openai": {"label": "OpenAI", "model": "", "base_url": "https://api.openai.com"},
    "gemini": {
        "label": "Gemini",
        "model": "",
        "base_url": "https://generativelanguage.googleapis.com",
    },
}


def _settings_path(locations: Locations | None = None):
    return (locations or current()).settings_path


def load_settings() -> dict:
    try:
        return json.loads(_settings_path().read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def save_settings(settings: dict) -> None:
    path = _settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)


def get_api_key() -> tuple[str, str] | None:
    """Return (provider, api_key) when configured, else None."""
    settings = load_settings()
    key = settings.get("api_key")
    if not key:
        return None
    return settings.get("provider", DEFAULT_PROVIDER), key


def masked_key() -> str | None:
    key = load_settings().get("api_key")
    if not key:
        return None
    return f"…{key[-4:]}" if len(key) > 4 else "…"


def clear_api_key() -> None:
    settings = load_settings()
    settings.pop("api_key", None)
    if settings:
        save_settings(settings)
        return
    _settings_path().unlink(missing_ok=True)