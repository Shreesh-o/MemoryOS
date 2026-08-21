import os

CHUNK_TARGET_TOKENS = int(os.environ.get("MEMORYOS_CHUNK_TOKENS", "350"))
CHUNK_OVERLAP_TOKENS = int(os.environ.get("MEMORYOS_CHUNK_OVERLAP", "40"))

MAX_FILE_SIZE_BYTES = int(os.environ.get("MEMORYOS_MAX_FILE_SIZE_MB", "50")) * 1024 * 1024
TABLE_ROW_SAMPLE = int(os.environ.get("MEMORYOS_TABLE_ROWS", "20"))