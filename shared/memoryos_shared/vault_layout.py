"""Vault layout: relocatable file identity for the Vault (ADR-0011).

A file's stored identity is ``(folder_id, relative_path)`` — relative to its
Connected folder's root, which is the only machine-local absolute path kept.
This module owns that format: attribution (longest-prefix match over folder
roots), root+relative resolution, and the one-time migration from legacy
absolute-path rows.
"""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath


@dataclass(frozen=True)
class FolderRoot:
    id: int
    path: str  # absolute, machine-local


def attribute(
    path: str | Path, roots: list[FolderRoot]
) -> tuple[int, str] | None:
    """Longest-prefix match of an absolute path against folder roots.

    Returns (folder_id, relative POSIX path), or None when the path lies
    under no connected root.
    """
    candidate = str(path)
    best: tuple[int, str, int] | None = None  # (id, rel, root_len)
    for root in roots:
        base = str(root.path).rstrip("/") or "/"
        if not candidate.startswith(base + "/"):
            continue
        rel = candidate[len(base) + 1 :]
        if not rel:
            continue
        if best is None or len(base) > best[2]:
            best = (root.id, PurePosixPath(rel).as_posix(), len(base))
    return None if best is None else (best[0], best[1])


def resolve_path(folder_root: str | Path, relative_path: str) -> Path:
    """The machine-local location of a stored (root, relative path) pair."""
    return Path(folder_root) / relative_path


def display_folder(relative_path: str) -> str:
    """The folder portion of a relative path for UI display ('' at top level)."""
    parent = str(PurePosixPath(relative_path).parent)
    return "" if parent == "." else parent


def migrate_legacy_paths(conn) -> int:
    """One-time rewrite of legacy absolute-path rows (ADR-0011).

    Detects the old ``files.path`` column; rebuilds the table with
    ``(folder_id, relative_path)`` identity. Rows under no connected root
    keep their last-known location with NULL folder_id — callers should
    treat NULL as stale. Returns the number of orphaned rows.

    Idempotent: a no-op on tables already in the new layout.
    """
    cols = {row[1] for row in conn.execute("PRAGMA table_info(files)")}
    if "path" not in cols:
        return 0

    # The rebuild DROPs the parent table; with foreign keys ON that would
    # cascade-delete chunks, tag links, suggestions, and relations. The
    # standard SQLite table-rebuild procedure suspends FKs for the swap.
    fk_was_on = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    conn.execute("PRAGMA foreign_keys = OFF")

    roots = [
        FolderRoot(id=row[0], path=row[1])
        for row in conn.execute("SELECT id, path FROM connected_folders").fetchall()
    ]
    has_reason = "status_reason" in cols
    reason_expr = "status_reason" if has_reason else "NULL AS status_reason"
    legacy = conn.execute(
        "SELECT id, path, filename, file_type, hash, size_bytes, created_at, "
        f"modified_at, indexed_at, index_status, {reason_expr} FROM files"
    ).fetchall()

    conn.execute("DROP TABLE IF EXISTS files_new")
    conn.execute(
        """
        CREATE TABLE files_new (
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
        )
        """
    )
    orphans = 0
    for row in legacy:
        attr = attribute(row["path"], roots)
        if attr is None:
            folder_id, relative_path = None, row["path"]
            index_status, status_reason = "stale", "vault folder not connected"
            orphans += 1
        else:
            folder_id, relative_path = attr
            index_status, status_reason = row["index_status"], row["status_reason"]
        conn.execute(
            "INSERT INTO files_new (id, folder_id, relative_path, filename, "
            "file_type, hash, size_bytes, created_at, modified_at, indexed_at, "
            "index_status, status_reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                row["id"],
                folder_id,
                relative_path,
                row["filename"],
                row["file_type"],
                row["hash"],
                row["size_bytes"],
                row["created_at"],
                row["modified_at"],
                row["indexed_at"],
                index_status,
                status_reason,
            ),
        )
    conn.execute("DROP TABLE files")
    conn.execute("ALTER TABLE files_new RENAME TO files")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_files_folder ON files(folder_id)")
    conn.commit()
    # Restore outside any transaction: the pragma is a no-op mid-transaction.
    if fk_was_on:
        conn.execute("PRAGMA foreign_keys = ON")
    return orphans