import sqlite3
from contextlib import contextmanager

from memoryos_shared.schema import connect as shared_connect

from .config import DATA_DIR, DB_PATH


def connect() -> sqlite3.Connection:
    return shared_connect(DB_PATH, DATA_DIR)


@contextmanager
def get_db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()