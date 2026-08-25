import os

APP_VERSION = "0.1.0"

CORS_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "MEMORYOS_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if o.strip()
]

DEFAULT_TOP_K = int(os.environ.get("MEMORYOS_TOP_K", "8"))