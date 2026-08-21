"""Shared fixtures for the App-locations test suite.

Run with either project venv (both install memoryos_shared editable):
    server/.venv/bin/python -m pytest shared/tests -v

The suite imports the App server's settings/db modules by putting
<repo>/server on sys.path; it never imports the worker's `app` package,
whose top-level name would collide.
"""

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared"))
sys.path.insert(0, str(REPO_ROOT / "server"))

_MEMORYOS_VARS = [
    "MEMORYOS_DATA",
    "MEMORYOS_DB",
    "MEMORYOS_SETTINGS",
    "MEMORYOS_QDRANT_URL",
    "MEMORYOS_QDRANT_COLLECTION",
    "MEMORYOS_MODEL_CACHE",
    "MEMORYOS_BIND",
    "MEMORYOS_EMBEDDER",
    "MEMORYOS_EMBED_MODEL",
    "MEMORYOS_EMBED_DIM",
    "MEMORYOS_TOP_K",
    "MEMORYOS_LLM_MODEL",
    "MEMORYOS_ANTHROPIC_BASE_URL",
]


@pytest.fixture(autouse=True)
def clean_runtime(monkeypatch):
    """Clean environment and fresh singletons for every test."""
    import memoryos_shared.embed as embed
    import memoryos_shared.locations as locations
    import memoryos_shared.qdrant_store as qdrant_store

    for var in _MEMORYOS_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(locations, "_current", None)
    monkeypatch.setattr(qdrant_store, "_store", None)
    monkeypatch.setattr(embed, "_embedder", None)
    yield