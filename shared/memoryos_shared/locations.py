"""App-locations: one owner for where everything lives (docs/adr/0010).

`Locations` is a frozen value describing the data directory, database,
settings file, Qdrant endpoint, model cache, and server bind. It is resolved
once per process from the environment (the only production source) and
configured via :func:`configure`; everything else either receives it or falls
back to :func:`current`. Tests construct `Locations` directly — that fixture
is the seam's second adapter.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


def _repo_root() -> Path:
    # locations.py lives at <repo>/shared/memoryos_shared/locations.py
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Locations:
    data_dir: Path
    db_path: Path
    settings_path: Path
    qdrant_url: str
    model_cache: Path
    bind_host: str
    bind_port: int

    @classmethod
    def with_data_dir(cls, data_dir: str | Path) -> "Locations":
        """Hermetic instance for tests: everything under one directory."""
        data_dir = Path(data_dir)
        return cls(
            data_dir=data_dir,
            db_path=data_dir / "memoryos.db",
            settings_path=data_dir / "settings.json",
            qdrant_url="http://localhost:6333",
            model_cache=data_dir / "model-cache",
            bind_host="127.0.0.1",
            bind_port=8000,
        )


def resolve(environ: Mapping[str, str] | None = None) -> Locations:
    """Build Locations from the environment (existing MEMORYOS_* names)."""
    env = environ if environ is not None else os.environ
    data_dir = Path(env.get("MEMORYOS_DATA", _repo_root() / "data"))
    bind = env.get("MEMORYOS_BIND", "0.0.0.0:8000")
    host, _, port = bind.rpartition(":")
    if not host:
        host, port = "0.0.0.0", "8000"
    return Locations(
        data_dir=data_dir,
        db_path=Path(env.get("MEMORYOS_DB", data_dir / "memoryos.db")),
        settings_path=Path(env.get("MEMORYOS_SETTINGS", data_dir / "settings.json")),
        qdrant_url=env.get("MEMORYOS_QDRANT_URL", "http://localhost:6333"),
        model_cache=Path(
            env.get("MEMORYOS_MODEL_CACHE", Path.home() / ".cache" / "huggingface")
        ),
        bind_host=host,
        bind_port=int(port),
    )


_current: Locations | None = None


def configure(locations: Locations) -> Locations:
    """Set the process-wide instance. Entry points call this once at startup."""
    global _current
    _current = locations
    return _current


def current() -> Locations:
    """The configured instance; lazily resolved from the environment."""
    global _current
    if _current is None:
        _current = resolve()
    return _current