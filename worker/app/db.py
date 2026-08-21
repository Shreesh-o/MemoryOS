import sqlite3
from contextlib import contextmanager

from memoryos_shared.locations import Locations, current
from memoryos_shared.schema import connect as shared_connect


def connect(locations: Locations | None = None) -> sqlite3.Connection:
    loc = locations or current()
    return shared_connect(loc.db_path, loc.data_dir)


@contextmanager
def get_db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()