"""Vault-layout: relocatable identity, legacy migration, constraints (ADR-0011)."""

import sqlite3

import pytest

from memoryos_shared.locations import Locations
from memoryos_shared.schema import ensure_schema
from memoryos_shared.vault_layout import (
    FolderRoot,
    attribute,
    display_folder,
    resolve_path,
)

# The pre-ADR-0011 layout, for building legacy fixtures.
LEGACY_FILES_DDL = """
CREATE TABLE files (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    path          TEXT NOT NULL UNIQUE,
    filename      TEXT NOT NULL,
    file_type     TEXT NOT NULL,
    hash          TEXT,
    size_bytes    INTEGER,
    created_at    TEXT NOT NULL,
    modified_at   TEXT,
    indexed_at    TEXT,
    index_status  TEXT NOT NULL DEFAULT 'queued',
    status_reason TEXT
)
"""


def _legacy_db(tmp_path, vault_root):
    """A database in the old absolute-path layout, with real files on disk."""
    vault_root.mkdir()
    (vault_root / "Cloud Computing").mkdir()
    (vault_root / "Cloud Computing" / "unit1.md").write_text("# unit 1\nclouds")
    (vault_root / "notes.txt").write_text("plain notes")
    outside = tmp_path / "outside.md"
    outside.write_text("orphan")

    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE connected_folders (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            path           TEXT NOT NULL UNIQUE,
            created_at     TEXT NOT NULL,
            index_status   TEXT NOT NULL DEFAULT 'queued',
            index_progress REAL NOT NULL DEFAULT 0,
            last_indexed   TEXT
        );
        """
    )
    conn.execute(LEGACY_FILES_DDL)
    conn.execute(
        "CREATE TABLE tags (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, source TEXT DEFAULT 'manual')"
    )
    conn.execute(
        "CREATE TABLE file_tags ("
        "file_id INTEGER REFERENCES files(id) ON DELETE CASCADE, "
        "tag_id INTEGER, PRIMARY KEY (file_id, tag_id))"
    )
    conn.execute(
        "CREATE TABLE chunks ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE, "
        "chunk_index INTEGER NOT NULL, content TEXT NOT NULL)"
    )
    now = "2026-08-22T00:00:00+00:00"
    conn.execute(
        "INSERT INTO connected_folders (path, created_at) VALUES (?, ?)",
        (str(vault_root), now),
    )
    for rel, abs_path in [
        ("Cloud Computing/unit1.md", vault_root / "Cloud Computing" / "unit1.md"),
        ("notes.txt", vault_root / "notes.txt"),
    ]:
        cur = conn.execute(
            "INSERT INTO files (path, filename, file_type, hash, size_bytes, created_at, index_status) "
            "VALUES (?, ?, 'md', 'h', 5, ?, 'indexed')",
            (str(abs_path), abs_path.name, now),
        )
        if rel == "Cloud Computing/unit1.md":
            tagged_id = cur.lastrowid
            conn.execute(
                "INSERT INTO chunks (file_id, chunk_index, content) VALUES (?, 0, 'clouds')",
                (tagged_id,),
            )
    orphan_id = conn.execute(
        "INSERT INTO files (path, filename, file_type, hash, size_bytes, created_at, index_status) "
        "VALUES (?, 'outside.md', 'md', 'h', 5, ?, 'indexed')",
        (str(outside), now),
    ).lastrowid
    conn.execute("INSERT INTO tags (name) VALUES ('cloud')")
    conn.execute(
        "INSERT INTO file_tags (file_id, tag_id) VALUES (?, (SELECT id FROM tags))",
        (tagged_id,),
    )
    conn.commit()
    return db_path, tagged_id, orphan_id


def test_attribute_longest_prefix_and_misses():
    roots = [
        FolderRoot(id=1, path="/vault"),
        FolderRoot(id=2, path="/vault/Cloud Computing"),
    ]
    assert attribute("/vault/Cloud Computing/unit1.md", roots) == (
        2,
        "unit1.md",
    ), "nested root wins by longest prefix"
    assert attribute("/vault/notes.txt", roots) == (1, "notes.txt")
    assert attribute("/elsewhere/notes.txt", roots) is None
    assert attribute("/vault", roots) is None, "a folder root is not a file"


def test_resolve_path_and_display_folder():
    assert resolve_path("/vault", "Cloud Computing/unit1.md") == Path_like(
        "/vault/Cloud Computing/unit1.md"
    )
    assert display_folder("Cloud Computing/unit1.md") == "Cloud Computing"
    assert display_folder("notes.txt") == ""


def Path_like(posix: str):
    from pathlib import Path

    return Path(posix)


def test_legacy_migration_preserves_identity_and_tags(tmp_path):
    db_path, tagged_id, orphan_id = _legacy_db(tmp_path, tmp_path / "vault")
    loc = Locations.with_data_dir(tmp_path / "unused")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    ensure_schema(conn)

    cols = {row[1] for row in conn.execute("PRAGMA table_info(files)")}
    assert "path" not in cols, "legacy absolute path column is gone"
    assert {"folder_id", "relative_path"} <= cols

    rows = {
        row["id"]: row
        for row in conn.execute("SELECT * FROM files").fetchall()
    }
    unit1 = rows[tagged_id]
    assert unit1["relative_path"] == "Cloud Computing/unit1.md"
    assert unit1["folder_id"] == 1
    assert unit1["index_status"] == "indexed"
    notes = next(r for r in rows.values() if r["relative_path"] == "notes.txt")
    assert notes["folder_id"] == 1

    orphan = rows[orphan_id]
    assert orphan["folder_id"] is None
    assert orphan["index_status"] == "stale"
    assert orphan["status_reason"] == "vault folder not connected"
    assert orphan["relative_path"].endswith("outside.md"), "last-known location kept"

    tag_count = conn.execute(
        "SELECT COUNT(*) FROM file_tags WHERE file_id = ?", (tagged_id,)
    ).fetchone()[0]
    assert tag_count == 1, "tags survive migration with file identity"

    chunk_count = conn.execute(
        "SELECT COUNT(*) FROM chunks WHERE file_id = ?", (tagged_id,)
    ).fetchone()[0]
    assert chunk_count == 1, "FK children survive the rebuild (no cascade)"

    # Idempotent: a second pass is a no-op.
    ensure_schema(conn)
    assert conn.execute("SELECT COUNT(*) FROM files").fetchone()[0] == 3
    conn.close()


def test_unique_folder_relative_path(tmp_path):
    from memoryos_shared.schema import init_db

    loc = Locations.with_data_dir(tmp_path)
    init_db(loc)
    conn = sqlite3.connect(loc.db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    now = "2026-08-22T00:00:00+00:00"
    conn.execute(
        "INSERT INTO connected_folders (path, created_at) VALUES ('/vault', ?)", (now,)
    )
    conn.execute(
        "INSERT INTO files (folder_id, relative_path, filename, file_type, created_at) "
        "VALUES (1, 'a.md', 'a.md', 'md', ?)",
        (now,),
    )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO files (folder_id, relative_path, filename, file_type, created_at) "
            "VALUES (1, 'a.md', 'a.md', 'md', ?)",
            (now,),
        )
    conn.close()


def test_relocation_round_trip_at_module_level(tmp_path):
    """Identity is (folder, relative path): re-pointing the root re-resolves
    every file without touching stored rows."""
    old_root = tmp_path / "old"
    new_root = tmp_path / "new"
    for root in (old_root, new_root):
        (root / "sub").mkdir(parents=True)
        (root / "sub" / "a.md").write_text("a")
    roots = [FolderRoot(id=1, path=str(old_root))]
    folder_id, rel = attribute(str(old_root / "sub" / "a.md"), roots)
    assert resolve_path(old_root, rel).exists()

    roots = [FolderRoot(id=1, path=str(new_root))]
    assert resolve_path(new_root, rel).exists(), "same identity, new machine-local root"