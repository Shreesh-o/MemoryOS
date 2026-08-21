import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BASE_DIR.parent

DATA_DIR = Path(os.environ.get("MEMORYOS_DATA", REPO_DIR / "data"))
DB_PATH = Path(os.environ.get("MEMORYOS_DB", DATA_DIR / "memoryos.db"))

CHUNK_TARGET_TOKENS = int(os.environ.get("MEMORYOS_CHUNK_TOKENS", "350"))
CHUNK_OVERLAP_TOKENS = int(os.environ.get("MEMORYOS_CHUNK_OVERLAP", "40"))

MAX_FILE_SIZE_BYTES = int(os.environ.get("MEMORYOS_MAX_FILE_SIZE_MB", "50")) * 1024 * 1024
TABLE_ROW_SAMPLE = int(os.environ.get("MEMORYOS_TABLE_ROWS", "20"))