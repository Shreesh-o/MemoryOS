import logging
import os
import queue
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

logger = logging.getLogger("memoryos.worker")

IGNORED_DIRS = {".git", "node_modules", ".venv", "__pycache__", ".next", "data", ".trash", ".mypy_cache", ".pytest_cache"}

# OS/Office temp artifacts that are never user content — ignored with zero trace.
TEMP_NAMES = {"thumbs.db", ".ds_store", "desktop.ini"}
TEMP_SUFFIXES = (".swp", ".tmp", ".part", ".partial", ".crdownload", ".download")


def is_temp(path: str) -> bool:
    name = Path(path).name
    lower = name.lower()
    return (
        name.startswith("~$")
        or name.endswith("~")
        or lower in TEMP_NAMES
        or lower.endswith(TEMP_SUFFIXES)
    )


def is_ignored(path: str) -> bool:
    name = Path(path).name
    if name.startswith(".") or is_temp(path):
        return True
    for part in Path(path).parts:
        if part in IGNORED_DIRS:
            return True
    return False


class VaultHandler(FileSystemEventHandler):
    def __init__(self, event_queue: queue.Queue):
        self.event_queue = event_queue

    def on_created(self, event):
        if not event.is_directory:
            self.event_queue.put(("ingest", event.src_path))

    def on_modified(self, event):
        if not event.is_directory:
            self.event_queue.put(("ingest", event.src_path))

    def on_deleted(self, event):
        if not event.is_directory:
            self.event_queue.put(("delete", event.src_path))

    def on_moved(self, event):
        if not event.is_directory:
            self.event_queue.put(("ingest", event.dest_path))
            self.event_queue.put(("delete", event.src_path))


def full_scan(root: str, event_queue: queue.Queue) -> None:
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS and not d.startswith(".")]
        for name in filenames:
            path = os.path.join(dirpath, name)
            if is_ignored(path):
                continue
            event_queue.put(("ingest", path))


def prune_deleted(root: str, event_queue: queue.Queue) -> None:
    from .db import get_db

    root = str(Path(root).resolve())
    with get_db() as conn:
        rows = conn.execute(
            "SELECT path FROM files WHERE path LIKE ? || '%'", (root,)
        ).fetchall()
    for row in rows:
        if not os.path.exists(row["path"]):
            event_queue.put(("delete", row["path"]))


def start_observer(folder: str, event_queue: queue.Queue) -> Observer:
    handler = VaultHandler(event_queue)
    observer = Observer()
    observer.schedule(handler, folder, recursive=True)
    observer.daemon = True
    observer.start()
    logger.info("watching %s", folder)
    return observer


def update_folder_status(folder: str) -> None:
    from datetime import datetime, timezone

    from .db import get_db

    root = str(Path(folder).resolve())
    with get_db() as conn:
        row = conn.execute(
            "SELECT id FROM connected_folders WHERE path = ?", (folder,)
        ).fetchone()
        if row is None:
            return
        folder_id = row["id"]
        stats = conn.execute(
            "SELECT index_status, COUNT(*) AS n FROM files WHERE path LIKE ? || '%' "
            "GROUP BY index_status",
            (root,),
        ).fetchall()
    total = sum(s["n"] for s in stats)
    if total == 0:
        return
    indexed = next((s["n"] for s in stats if s["index_status"] == "indexed"), 0)
    failed = next((s["n"] for s in stats if s["index_status"] == "failed"), 0)
    in_progress = total - indexed - failed
    status = "failed" if failed else ("indexing" if in_progress else "indexed")
    progress = round(100 * indexed / total, 1)
    last_indexed = datetime.now(timezone.utc).isoformat() if status == "indexed" else None
    with get_db() as conn:
        conn.execute(
            "UPDATE connected_folders SET index_status=?, index_progress=?, last_indexed=? WHERE id=?",
            (status, progress, last_indexed, folder_id),
        )


def update_folder_for_path(path: str) -> None:
    from .db import get_db

    root = str(Path(path).resolve())
    with get_db() as conn:
        rows = conn.execute("SELECT path FROM connected_folders").fetchall()
    folders = [r["path"] for r in rows]
    best = max(
        (f for f in folders if root.startswith(f)),
        key=len,
        default=None,
    )
    if best is not None:
        update_folder_status(best)