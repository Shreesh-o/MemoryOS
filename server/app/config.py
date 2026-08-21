import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BASE_DIR.parent

DATA_DIR = Path(os.environ.get("MEMORYOS_DATA", REPO_DIR / "data"))
DB_PATH = Path(os.environ.get("MEMORYOS_DB", DATA_DIR / "memoryos.db"))

CORS_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "MEMORYOS_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if o.strip()
]

DEFAULT_TOP_K = int(os.environ.get("MEMORYOS_TOP_K", "8"))

QDRANT_URL = os.environ.get("MEMORYOS_QDRANT_URL", "http://localhost:6333")
QDRANT_COLLECTION = os.environ.get("MEMORYOS_QDRANT_COLLECTION", "memoryos_chunks")