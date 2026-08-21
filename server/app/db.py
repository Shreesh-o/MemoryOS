import sqlite3
from contextlib import contextmanager

from memoryos_shared.locations import Locations, current
from memoryos_shared.schema import connect as shared_connect, ensure_schema


def connect(locations: Locations | None = None) -> sqlite3.Connection:
    loc = locations or current()
    return shared_connect(loc.db_path, loc.data_dir)


def init_db(locations: Locations | None = None) -> None:
    conn = connect(locations)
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