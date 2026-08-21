"""Local settings storage for MemoryOS.

The cloud API key lives in ``data/settings.json`` with 0600 permissions
(docs/adr/0006-offline-retrieval-cloud-generation.md). It is never logged
and never returned in full by any API response — reads expose the provider
name and a masked tail only.
"""

import json
import os
import stat
from pathlib import Path

from .config import DATA_DIR

SETTINGS_PATH = Path(os.environ.get("MEMORYOS_SETTINGS", DATA_DIR / "settings.json"))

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


def load_settings() -> dict:
    try:
        return json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def save_settings(settings: dict) -> None:
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    os.chmod(SETTINGS_PATH, stat.S_IRUSR | stat.S_IWUSR)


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
    SETTINGS_PATH.unlink(missing_ok=True)