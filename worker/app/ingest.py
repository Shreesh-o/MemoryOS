import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path

from memoryos_shared.embed import get_embedder
from memoryos_shared.locations import current
from memoryos_shared.qdrant_store import get_store
from memoryos_shared.vault_layout import FolderRoot, attribute

from .chunking import chunk_sections
from .config import CHUNK_OVERLAP_TOKENS, CHUNK_TARGET_TOKENS, MAX_FILE_SIZE_BYTES, TABLE_ROW_SAMPLE
from .db import get_db
from .parsers import CODE_EXTS, SUPPORTED_EXTS, TEXT_EXTS, extract_wikilinks, parse_file, file_type_for
from .watch import is_temp

logger = logging.getLogger("memoryos.worker")

_TEXT_ASSUMED_EXTS = TEXT_EXTS | CODE_EXTS


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _folder_roots(conn) -> list[FolderRoot]:
    return [
        FolderRoot(id=row["id"], path=row["path"])
        for row in conn.execute("SELECT id, path FROM connected_folders").fetchall()
    ]


def _locate(path: Path) -> tuple[int, str] | None:
    """Attribute an absolute path to (folder_id, relative_path) via Locations."""
    with get_db() as conn:
        roots = _folder_roots(conn)
    return attribute(path, roots)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _is_binary(path: Path) -> bool:
    """Null byte in the first 8KB marks content that only looks like text."""
    with open(path, "rb") as fh:
        return b"\x00" in fh.read(8192)


def _mark_skipped(path: Path, size: int, reason: str) -> int:
    located = _locate(path)
    if located is None:
        logger.warning("skipping %s: outside every connected folder", path)
        return -1
    folder_id, relative_path = located
    with get_db() as conn:
        row = conn.execute(
            "SELECT id FROM files WHERE folder_id = ? AND relative_path = ?",
            (folder_id, relative_path),
        ).fetchone()
        if row:
            file_id = row["id"]
            conn.execute(
                "UPDATE files SET index_status='skipped', status_reason=?, size_bytes=?, indexed_at=NULL WHERE id=?",
                (reason, size, file_id),
            )
            conn.execute("DELETE FROM chunks WHERE file_id = ?", (file_id,))
        else:
            cur = conn.execute(
                "INSERT INTO files (folder_id, relative_path, filename, file_type, hash, size_bytes, created_at, index_status, status_reason) "
                "VALUES (?, ?, ?, ?, NULL, ?, ?, 'skipped', ?)",
                (folder_id, relative_path, path.name, file_type_for(path), size, _now(), reason),
            )
            file_id = cur.lastrowid
    try:
        get_store().delete_by_file(file_id)
    except Exception:
        pass
    return file_id


def ingest_file(path: Path) -> str:
    path = path.resolve()
    if not path.is_file():
        return "missing"
    if is_temp(str(path)):
        return "ignored (temp file)"

    stat = path.stat()
    ext = path.suffix.lower()

    located = _locate(path)
    if located is None:
        return "ignored (outside connected folders)"
    folder_id, relative_path = located

    skip_reason = None
    if stat.st_size > MAX_FILE_SIZE_BYTES:
        skip_reason = f"file exceeds the {MAX_FILE_SIZE_BYTES // (1024 * 1024)}MB ingestion limit"
    elif ext not in SUPPORTED_EXTS:
        skip_reason = f"unsupported file type ('{ext or 'no extension'}')"
    elif ext in _TEXT_ASSUMED_EXTS and _is_binary(path):
        skip_reason = "binary content, not readable text"
    if skip_reason:
        _mark_skipped(path, stat.st_size, skip_reason)
        return f"skipped: {skip_reason}"

    file_hash = sha256_file(path)

    with get_db() as conn:
        row = conn.execute(
            "SELECT id, hash, index_status FROM files WHERE folder_id = ? AND relative_path = ?",
            (folder_id, relative_path),
        ).fetchone()
        if row and row["hash"] == file_hash:
            if row["index_status"] == "indexed":
                return "unchanged"
            if row["index_status"] == "stale":
                # Reappeared under a re-pointed folder root — restore in place.
                conn.execute(
                    "UPDATE files SET index_status='indexed', status_reason=NULL WHERE id=?",
                    (row["id"],),
                )
                return "restored"
        if row:
            file_id = row["id"]
            conn.execute(
                "UPDATE files SET hash=?, size_bytes=?, modified_at=?, index_status='indexing' WHERE id=?",
                (file_hash, stat.st_size, _now(), file_id),
            )
        else:
            cur = conn.execute(
                "INSERT INTO files (folder_id, relative_path, filename, file_type, hash, size_bytes, created_at, modified_at, index_status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'indexing')",
                (folder_id, relative_path, path.name, file_type_for(path), file_hash, stat.st_size, _now(), _now()),
            )
            file_id = cur.lastrowid
        conn.execute("DELETE FROM chunks WHERE file_id = ?", (file_id,))

    try:
        sections = parse_file(path, table_rows=TABLE_ROW_SAMPLE)
        chunks = chunk_sections(sections, CHUNK_TARGET_TOKENS, CHUNK_OVERLAP_TOKENS)
        if not chunks:
            raise ValueError("no text extracted")

        embedder = get_embedder()
        store = get_store()
        store.ensure(embedder.dim)
        store.delete_by_file(file_id)
        vectors = embedder.embed([c.text for c in chunks])

        points = []
        with get_db() as conn:
            for i, (chunk, vec) in enumerate(zip(chunks, vectors)):
                cur = conn.execute(
                    "INSERT INTO chunks (file_id, chunk_index, content, page_number, section, vector_id) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (file_id, i, chunk.text, chunk.page, chunk.section, None),
                )
                chunk_id = cur.lastrowid
                points.append(
                    {
                        "id": chunk_id,
                        "vector": vec,
                        "payload": {
                            "file_id": file_id,
                            "chunk_id": chunk_id,
                            "filename": path.name,
                            "position": i,
                            "page_number": chunk.page,
                            "section": chunk.section,
                        },
                    }
                )

        store.upsert(points)
        with get_db() as conn:
            conn.execute(
                "DELETE FROM relations WHERE source_file_id = ? AND relation_type = 'link'",
                (file_id,),
            )
            if path.suffix.lower() in TEXT_EXTS:
                for target in extract_wikilinks(path):
                    linked = conn.execute(
                        "SELECT id FROM files WHERE LOWER(filename) = LOWER(?) "
                        "OR LOWER(filename) = LOWER(? || '.md')",
                        (target, target),
                    ).fetchone()
                    if linked and linked["id"] != file_id:
                        conn.execute(
                            "INSERT OR IGNORE INTO relations "
                            "(source_file_id, target_file_id, relation_type, weight) "
                            "VALUES (?, ?, 'link', 1.0)",
                            (file_id, linked["id"]),
                        )
            conn.execute(
                "UPDATE files SET index_status='indexed', indexed_at=?, status_reason=NULL WHERE id=?",
                (_now(), file_id),
            )
        return f"indexed ({len(chunks)} chunks)"
    except Exception as exc:
        logger.exception("ingest failed for %s", path)
        with get_db() as conn:
            conn.execute("DELETE FROM chunks WHERE file_id = ?", (file_id,))
        try:
            get_store().delete_by_file(file_id)
        except Exception:
            pass
        with get_db() as conn:
            conn.execute(
                "UPDATE files SET index_status='failed', status_reason=? WHERE id=?",
                (str(exc)[:300], file_id),
            )
        return f"failed: {exc}"


def delete_file(path: Path) -> None:
    path = path.resolve()
    located = _locate(path)
    if located is None:
        return
    folder_id, relative_path = located
    with get_db() as conn:
        row = conn.execute(
            "SELECT id FROM files WHERE folder_id = ? AND relative_path = ?",
            (folder_id, relative_path),
        ).fetchone()
        if row is None:
            return
        file_id = row["id"]
        conn.execute("DELETE FROM files WHERE id = ?", (file_id,))
    try:
        get_store().delete_by_file(file_id)
    except Exception:
        logger.exception("qdrant delete failed for %s", path)