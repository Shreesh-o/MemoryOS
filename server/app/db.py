import sqlite3
from contextlib import contextmanager

from memoryos_shared.schema import connect as shared_connect, ensure_schema

from .config import DATA_DIR, DB_PATH


def connect() -> sqlite3.Connection:
    return shared_connect(DB_PATH, DATA_DIR)


def init_db() -> None:
    conn = connect()
    try:
        ensure_schema(conn)
    finally:
        conn.close()


@contextmanager
def get_db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()