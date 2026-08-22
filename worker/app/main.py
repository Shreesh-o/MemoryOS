import argparse
import logging
import os
import queue
import sys
from pathlib import Path

from memoryos_shared.locations import configure, current, resolve
from memoryos_shared.schema import init_db

from .db import get_db
from .ingest import delete_file, ingest_file
from .watch import (
    full_scan,
    is_ignored,
    mark_missing_files_stale,
    start_observer,
    update_folder_for_path,
    update_folder_status,
)

logger = logging.getLogger("memoryos.worker")


def normalize(path: str) -> str:
    return str(Path(os.path.expanduser(path)).resolve())


def load_folders() -> list[str]:
    with get_db() as conn:
        rows = conn.execute("SELECT path FROM connected_folders").fetchall()
    return [normalize(r["path"]) for r in rows]


def process_event(action: str, path: str) -> None:
    path = normalize(path)
    if action == "delete":
        delete_file(Path(path))
        update_folder_for_path(path)
        return
    if is_ignored(path):
        return
    logger.info("ingesting %s", path)
    result = ingest_file(Path(path))
    logger.info("%s -> %s", path, result)
    update_folder_for_path(path)


def drain(event_queue: queue.Queue) -> None:
    while True:
        try:
            action, path = event_queue.get(timeout=1.0)
        except queue.Empty:
            return
        process_event(action, path)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("qdrant_client").setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description="MemoryOS indexing worker")
    parser.add_argument(
        "--scan-only",
        action="store_true",
        help="ingest all connected folders once and exit (no watching)",
    )
    args = parser.parse_args()

    configure(resolve())
    init_db(current())

    event_queue: queue.Queue = queue.Queue()
    observers: dict[str, object] = {}
    started: set[str] = set()

    def sync(watch: bool) -> None:
        folders = load_folders()
        for folder in folders:
            if folder in started:
                continue
            if not os.path.isdir(folder):
                logger.warning("connected folder missing: %s", folder)
                continue
            full_scan(folder, event_queue)
            mark_missing_files_stale(folder)
            if watch:
                observers[folder] = start_observer(folder, event_queue)
            started.add(folder)
        for folder in list(started):
            if folder not in folders:
                observer = observers.pop(folder, None)
                if observer is not None:
                    observer.stop()
                started.discard(folder)

    sync(watch=not args.scan_only)

    if args.scan_only:
        drain(event_queue)
        for folder in load_folders():
            update_folder_status(folder)
        for observer in observers.values():
            observer.stop()
        for observer in observers.values():
            observer.join()
        sys.exit(0)

    logger.info("worker running — Ctrl+C to stop")
    counter = 0
    try:
        while True:
            try:
                action, path = event_queue.get(timeout=1.0)
            except queue.Empty:
                counter += 1
                if counter % 30 == 0:
                    sync(watch=True)
                continue
            counter = 0
            process_event(action, path)
    except KeyboardInterrupt:
        pass
    finally:
        for observer in observers.values():
            observer.stop()
        for observer in observers.values():
            observer.join()


if __name__ == "__main__":
    main()