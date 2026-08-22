import sqlite3
from pathlib import Path

from .vault_layout import migrate_legacy_paths

SCHEMA = """
CREATE TABLE IF NOT EXISTS connected_folders (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    path           TEXT NOT NULL UNIQUE,
    created_at     TEXT NOT NULL,
    index_status   TEXT NOT NULL DEFAULT 'queued',
    index_progress REAL NOT NULL DEFAULT 0,
    last_indexed   TEXT
);

CREATE TABLE IF NOT EXISTS files (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    folder_id     INTEGER REFERENCES connected_folders(id),
    relative_path TEXT NOT NULL,
    filename      TEXT NOT NULL,
    file_type     TEXT NOT NULL,
    hash          TEXT,
    size_bytes    INTEGER,
    created_at    TEXT NOT NULL,
    modified_at   TEXT,
    indexed_at    TEXT,
    index_status  TEXT NOT NULL DEFAULT 'queued',
    status_reason TEXT,
    UNIQUE (folder_id, relative_path)
);

CREATE TABLE IF NOT EXISTS chunks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id      INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    chunk_index  INTEGER NOT NULL,
    content      TEXT NOT NULL,
    page_number  INTEGER,
    section      TEXT,
    vector_id    TEXT,
    UNIQUE (file_id, chunk_index)
);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    content,
    content='chunks',
    content_rowid='id',
    tokenize='unicode61'
);

CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts(rowid, content) VALUES (new.id, new.content);
END;

CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, content)
    VALUES ('delete', old.id, old.content);
END;

CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE OF content ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, content)
    VALUES ('delete', old.id, old.content);
    INSERT INTO chunks_fts(rowid, content) VALUES (new.id, new.content);
END;

CREATE TABLE IF NOT EXISTS tags (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL UNIQUE,
    source  TEXT NOT NULL DEFAULT 'manual'
);

CREATE TABLE IF NOT EXISTS file_tags (
    file_id  INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    tag_id   INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (file_id, tag_id)
);

CREATE TABLE IF NOT EXISTS tag_suggestions (
    file_id     INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    tag_id      INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    score       REAL NOT NULL DEFAULT 0.0,
    reason      TEXT NOT NULL DEFAULT 'cluster',
    status      TEXT NOT NULL DEFAULT 'open',
    created_at  TEXT NOT NULL,
    PRIMARY KEY (file_id, tag_id)
);

CREATE TABLE IF NOT EXISTS relations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source_file_id  INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    target_file_id  INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    relation_type   TEXT NOT NULL,
    weight          REAL NOT NULL DEFAULT 1.0,
    UNIQUE (source_file_id, target_file_id, relation_type)
);

CREATE TABLE IF NOT EXISTS chat_history (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    query            TEXT NOT NULL,
    answer           TEXT NOT NULL,
    cited_chunk_ids  TEXT,
    created_at       TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_files_status ON files(index_status);
CREATE INDEX IF NOT EXISTS idx_chunks_file ON chunks(file_id);
CREATE INDEX IF NOT EXISTS idx_file_tags_tag ON file_tags(tag_id);
CREATE INDEX IF NOT EXISTS idx_relations_source ON relations(source_file_id);
"""


def connect(db_path: str | Path, data_dir: str | Path | None = None) -> sqlite3.Connection:
    if data_dir is not None:
        Path(data_dir).mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    orphans = migrate_legacy_paths(conn)
    if orphans:
        import logging

        logging.getLogger(__name__).warning(
            "vault-path migration: %d file row(s) under no connected folder marked stale",
            orphans,
        )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_files_folder ON files(folder_id)")
    columns = {row[1] for row in conn.execute("PRAGMA table_info(chunks)")}
    if "section" not in columns:
        conn.execute("ALTER TABLE chunks ADD COLUMN section TEXT")
    columns = {row[1] for row in conn.execute("PRAGMA table_info(tag_suggestions)")}
    if "status" not in columns:
        conn.execute(
            "ALTER TABLE tag_suggestions ADD COLUMN status TEXT NOT NULL DEFAULT 'open'"
        )
    columns = {row[1] for row in conn.execute("PRAGMA table_info(files)")}
    if "status_reason" not in columns:
        conn.execute("ALTER TABLE files ADD COLUMN status_reason TEXT")
    conn.commit()


def init_db(locations=None) -> None:
    if locations is None:
        from .locations import current

        locations = current()
    conn = connect(locations.db_path, locations.data_dir)
    try:
        ensure_schema(conn)
    finally:
        conn.close()