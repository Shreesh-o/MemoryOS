"""DEV-ONLY: Seed the database with sample vault content mirroring the UI's mock data.

Superseded by the indexing worker (worker/) for real ingestion. The seed uses
fake ``~/`` paths that no longer correspond to on-disk files; the worker will
not touch or clean them up. Prefer wiping the DB and registering a real folder
so the worker ingests actual files. Kept for UI/API development against a
populated vault without running the worker.
"""

import argparse
import sys
from datetime import datetime, timedelta, timezone

from .db import connect, init_db

TAGS = [
    ("product", "manual"),
    ("planning", "manual"),
    ("rag", "manual"),
    ("research", "manual"),
    ("benchmarking", "suggested"),
    ("graph", "manual"),
    ("v2", "suggested"),
    ("llm", "manual"),
    ("vector", "manual"),
    ("code", "manual"),
    ("reference", "suggested"),
    ("deployment", "suggested"),
    ("indexing", "suggested"),
]

FOLDERS = [
    ("~/Documents/Notes", "indexed", 100.0),
    ("~/Papers", "indexing", 64.0),
    ("~/Web Clippings", "indexed", 100.0),
]

# (path, filename, file_type, size_bytes, index_status, tags, chunks)
FILES = [
    (
        "~/Documents/Notes/MemoryOS/Project.md",
        "Project.md",
        "md",
        10624,
        "indexed",
        ["product", "planning"],
        [
            "MemoryOS turns scattered personal files into a searchable, connected, AI-queryable knowledge base.",
            "Hybrid retrieval: semantic similarity search in Qdrant combined with keyword search via full-text search, merged and ranked together.",
            "If retrieval doesn't surface confident matches, the system says so explicitly rather than answering from general knowledge.",
        ],
    ),
    (
        "~/Documents/Notes/MemoryOS/rag-chunking-notes.md",
        "rag-chunking-notes.md",
        "md",
        6963,
        "indexed",
        ["rag", "research", "indexing"],
        [
            "Settled on 512-token chunks with a 64-token overlap, split on heading and paragraph boundaries so each chunk stays semantically coherent.",
            "The overlap prevents answers from falling through the seam between two adjacent chunks.",
            "Chunk granularity interacts with retrieval quality: too small loses context, too large blows the token budget.",
        ],
    ),
    (
        "~/Documents/Notes/MemoryOS/embedding-benchmark-2026.md",
        "embedding-benchmark-2026.md",
        "md",
        9318,
        "indexed",
        ["rag", "research", "benchmarking"],
        [
            "paraphrase-multilingual-MiniLM-L12-v2 wins on the latency/quality trade-off for consumer hardware — 118M params, about 500MB, CPU-friendly, multilingual.",
            "bge-m3 is better on raw quality but needs roughly 3x the memory. Benchmark once indexing begins.",
            "512-token chunks with 64-token overlap held recall within 2% of smaller sizes while staying well inside the per-query token budget.",
        ],
    ),
    (
        "~/Documents/Notes/MemoryOS/knowledge-graph-v2-notes.md",
        "knowledge-graph-v2-notes.md",
        "md",
        4301,
        "indexed",
        ["graph", "v2", "planning"],
        [
            "v1 relations layer: explicit links, shared tags, co-occurrence.",
            "v2: LLM entity extraction into an embedded graph DB — Kùzu over Neo4j keeps the single-binary, local-first philosophy.",
        ],
    ),
    (
        "~/Documents/Notes/MemoryOS/local-llm-vs-cloud.md",
        "local-llm-vs-cloud.md",
        "md",
        7475,
        "indexed",
        ["llm", "research"],
        [
            "Ollama as the zero-config default; cloud providers only on explicit opt-in with a user-supplied key.",
        ],
    ),
    (
        "~/Documents/Notes/MemoryOS/qdrant-collection-design.md",
        "qdrant-collection-design.md",
        "md",
        5734,
        "indexed",
        ["vector", "rag"],
        [
            "Single collection, payload carries file ID, chunk ID, path and position so every hit can be traced back to its exact source for citation.",
        ],
    ),
    (
        "~/Documents/Notes/Code/httpx-linter-quickref.md",
        "httpx-linter-quickref.md",
        "code",
        2150,
        "indexed",
        ["code", "reference"],
        [
            "Quick reference for the httpx async client — timeout semantics, retries, and linter config flags for missing timeouts.",
        ],
    ),
    (
        "~/Papers/algorithm-notes.pdf",
        "algorithm-notes.pdf",
        "pdf",
        1887436,
        "indexed",
        ["reference", "research"],
        [
            "Lecture notes covering dynamic programming patterns and amortized analysis with worked examples.",
        ],
    ),
    (
        "~/Papers/hybrid-retrieval-rrf.pdf",
        "hybrid-retrieval-rrf.pdf",
        "pdf",
        3565158,
        "indexed",
        ["rag", "research", "reference"],
        [
            "Reciprocal rank fusion merges semantic and keyword rankings without score normalization.",
            "Take top-N from each arm, assign reciprocal ranks, and sum them to produce the merged list. Chunk granularity interacts with fusion quality.",
        ],
    ),
    (
        "~/Web Clippings/scan-camera-receipt.png",
        "scan-camera-receipt.png",
        "image",
        2831155,
        "indexing",
        [],
        [],
    ),
    (
        "~/Documents/Notes/onboarding-doc.docx",
        "onboarding-doc.docx",
        "docx",
        421888,
        "queued",
        [],
        [],
    ),
    (
        "~/Documents/Notes/MemoryOS/kuzu-notes.md",
        "kuzu-notes.md",
        "md",
        3993,
        "stale",
        ["graph", "research"],
        [
            "Kùzu is an embedded graph database — single binary, local-first. Worth evaluating against Neo4j for the v2 graph layer.",
        ],
    ),
]

RELATIONS = [
    ("rag-chunking-notes.md", "embedding-benchmark-2026.md", "tag", 2.0),
    ("rag-chunking-notes.md", "hybrid-retrieval-rrf.pdf", "tag", 2.0),
    ("embedding-benchmark-2026.md", "hybrid-retrieval-rrf.pdf", "tag", 2.0),
    ("knowledge-graph-v2-notes.md", "kuzu-notes.md", "tag", 2.0),
    ("Project.md", "knowledge-graph-v2-notes.md", "tag", 1.0),
]


def seed(reset: bool = False) -> None:
    print(
        "WARNING: seed.py is DEV-ONLY. Use the indexing worker (worker/) for "
        "real ingestion from a connected folder."
    )
    init_db()
    conn = connect()
    try:
        if reset:
            conn.execute("DELETE FROM relations")
            conn.execute("DELETE FROM file_tags")
            conn.execute("DELETE FROM tags")
            conn.execute("DELETE FROM chunks")
            conn.execute("DELETE FROM files")
            conn.execute("DELETE FROM chat_history")
            conn.execute("DELETE FROM connected_folders")
        existing = conn.execute("SELECT COUNT(*) AS n FROM files").fetchone()["n"]
        if existing:
            print("Vault already seeded. Use --reset to reseed.")
            return

        now = datetime.now(timezone.utc)
        tag_ids = {}
        for name, source in TAGS:
            cur = conn.execute(
                "INSERT INTO tags (name, source) VALUES (?, ?)", (name, source)
            )
            tag_ids[name] = cur.lastrowid

        folder_ids = {}
        for path, status, progress in FOLDERS:
            cur = conn.execute(
                "INSERT INTO connected_folders "
                "(path, created_at, index_status, index_progress, last_indexed) "
                "VALUES (?, ?, ?, ?, ?)",
                (path, now.isoformat(), status, progress, "just now" if status == "indexing" else "2 min ago"),
            )
            folder_ids[path] = cur.lastrowid

        file_ids = {}
        for i, (path, filename, ftype, size, status, tag_names, chunks) in enumerate(FILES):
            created = now - timedelta(days=i, hours=i)
            cur = conn.execute(
                "INSERT INTO files "
                "(path, filename, file_type, hash, size_bytes, created_at, "
                " modified_at, indexed_at, index_status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    path,
                    filename,
                    ftype,
                    f"seed-hash-{filename}",
                    size,
                    created.isoformat(),
                    created.isoformat(),
                    now.isoformat() if status == "indexed" else None,
                    status,
                ),
            )
            file_id = cur.lastrowid
            file_ids[filename] = file_id

            for tag_name in tag_names:
                conn.execute(
                    "INSERT INTO file_tags (file_id, tag_id) VALUES (?, ?) "
                    "ON CONFLICT DO NOTHING",
                    (file_id, tag_ids[tag_name]),
                )

            for chunk_index, content in enumerate(chunks):
                conn.execute(
                    "INSERT INTO chunks (file_id, chunk_index, content, page_number, vector_id) "
                    "VALUES (?, ?, ?, ?, NULL)",
                    (file_id, chunk_index, content, 1 + chunk_index // 2),
                )

        for src, tgt, rtype, weight in RELATIONS:
            conn.execute(
                "INSERT INTO relations "
                "(source_file_id, target_file_id, relation_type, weight) "
                "VALUES (?, ?, ?, ?)",
                (file_ids[src], file_ids[tgt], rtype, weight),
            )

        print(f"Seeded {len(FILES)} files, {len(TAGS)} tags, {len(FOLDERS)} folders.")
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed the MemoryOS vault")
    parser.add_argument("--reset", action="store_true", help="wipe and reseed")
    args = parser.parse_args()
    seed(reset=args.reset)
    sys.exit(0)