import os
import re
import sqlite3
from typing import Any

from memoryos_shared.embed import get_embedder
from memoryos_shared.qdrant_store import get_store
from memoryos_shared.vault_layout import display_folder

RRF_K = 60
GATE_VECTOR_MIN = float(os.environ.get("MEMORYOS_GATE_VECTOR_MIN", "0.45"))

_FTS_CHARS = re.compile(r"[^\w\s-]")


def _fts_query(q: str, op: str = "AND") -> str:
    tokens = [t for t in re.split(r"\s+", q.strip()) if t]
    parts = []
    for token in tokens:
        safe = _FTS_CHARS.sub("", token)
        if safe:
            parts.append(f'"{safe}"')
    return f" {op} ".join(parts)


def keyword_search(conn, q: str, top_k: int = 8) -> tuple[list[sqlite3.Row], bool]:
    """Rows plus whether the strict AND pass matched (ADR-0003 gate signal)."""
    and_rows = _run_fts(conn, _fts_query(q, "AND"), top_k)
    if and_rows:
        return and_rows, True
    return _run_fts(conn, _fts_query(q, "OR"), top_k), False


def _run_fts(conn, fts: str, top_k: int) -> list[sqlite3.Row]:
    if not fts:
        return []
    return conn.execute(
        """
        SELECT f.id AS file_id,
               f.filename,
               f.relative_path,
               c.id AS chunk_id,
               c.content,
               c.page_number,
               c.section,
               bm25(chunks_fts) AS rank
        FROM chunks_fts
        JOIN chunks c ON c.id = chunks_fts.rowid
        JOIN files f ON f.id = c.file_id
        WHERE chunks_fts MATCH ? AND f.index_status = 'indexed'
        ORDER BY rank
        LIMIT ?
        """,
        (fts, top_k),
    ).fetchall()


def _snippet(content: str, q: str, width: int = 220) -> str:
    text = content.strip()
    if not q:
        return text[:width] + ("…" if len(text) > width else "")
    tokens = [t for t in re.split(r"\s+", q.strip().lower()) if t]
    index = len(text)
    for token in tokens:
        pos = text.lower().find(token)
        if pos != -1:
            index = min(index, pos)
    if index == len(text):
        return text[:width] + ("…" if len(text) > width else "")
    start = max(0, index - 40)
    end = min(len(text), index + width - 40)
    segment = text[start:end]
    return f"{'…' if start > 0 else ''}{segment}{'…' if end < len(text) else ''}"


def _location(page_number: int | None, section: str | None, filename: str) -> str:
    if page_number:
        return f"p. {page_number}"
    if section:
        return section
    return filename


def _vector_arm(q: str, top_k: int) -> list[dict[str, Any]]:
    embedder = get_embedder()
    store = get_store()
    store.ensure(embedder.dim)
    vector = embedder.embed([q])[0]
    return store.search(vector, top_k)


def _fetch_chunks(conn, chunk_ids: list[int]) -> dict[int, sqlite3.Row]:
    if not chunk_ids:
        return {}
    placeholders = ",".join("?" * len(chunk_ids))
    rows = conn.execute(
        f"""
        SELECT c.id AS chunk_id, c.content, c.page_number, c.section,
               f.id AS file_id, f.filename, f.relative_path
        FROM chunks c JOIN files f ON f.id = c.file_id
        WHERE c.id IN ({placeholders})
        """,
        list(chunk_ids),
    ).fetchall()
    return {r["chunk_id"]: r for r in rows}


def _record_cooccurrence(conn, file_ids: list[int]) -> None:
    for i in range(len(file_ids)):
        for j in range(i + 1, len(file_ids)):
            a, b = sorted((file_ids[i], file_ids[j]))
            conn.execute(
                "INSERT INTO relations (source_file_id, target_file_id, relation_type, weight) "
                "VALUES (?, ?, 'co-occur', 1.0) "
                "ON CONFLICT (source_file_id, target_file_id, relation_type) "
                "DO UPDATE SET weight = weight + 1.0",
                (a, b),
            )


def hybrid_search(conn, q: str, top_k: int = 8) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Merged results plus gate signals (ADR-0003).

    Relevance uses an absolute RRF scale: a chunk ranked #1 in both arms
    scores 100, #1 in a single arm ~50 — stable regardless of result count,
    unlike min-max which pinned the weakest result to 0%.
    """
    kw_rows, strong_keyword = keyword_search(conn, q, top_k * 2)
    vec_hits = _vector_arm(q, top_k * 2)

    kw_by_id = {r["chunk_id"]: r for r in kw_rows}
    vec_by_id = _fetch_chunks(conn, [h["chunk_id"] for h in vec_hits])
    vec_score_by_chunk = {h["chunk_id"]: h["score"] for h in vec_hits}

    rrf: dict[int, dict[str, Any]] = {}
    for rank, row in enumerate(kw_rows, start=1):
        rrf[row["chunk_id"]] = {
            "score": 1.0 / (RRF_K + rank),
            "kw_rank": rank,
            "vec_rank": None,
        }
    for rank, hit in enumerate(vec_hits, start=1):
        entry = rrf.setdefault(
            hit["chunk_id"],
            {"score": 0.0, "kw_rank": None, "vec_rank": None},
        )
        entry["score"] += 1.0 / (RRF_K + rank)
        entry["vec_rank"] = rank

    best: dict[int, dict[str, Any]] = {}
    for chunk_id, meta in sorted(rrf.items(), key=lambda kv: -kv[1]["score"])[:top_k]:
        row = kw_by_id.get(chunk_id) or vec_by_id.get(chunk_id)
        if row is None:
            continue
        match = (
            "both"
            if meta["kw_rank"] is not None and meta["vec_rank"] is not None
            else ("keyword" if meta["kw_rank"] is not None else "semantic")
        )
        file_id = row["file_id"]
        entry = best.get(file_id)
        if entry is None or meta["score"] > entry["score"]:
            best[file_id] = {
                "fileId": str(file_id),
                "chunkId": str(chunk_id),
                "filename": row["filename"],
                "folder": display_folder(row["relative_path"]),
                "content": row["content"],
                "page_number": row["page_number"],
                "section": row["section"],
                "match": match,
                "score": meta["score"],
            }

    merged = sorted(best.values(), key=lambda e: -e["score"])[:top_k]
    _record_cooccurrence(conn, [int(e["fileId"]) for e in merged])

    top_cosine: float | None = None
    if merged:
        top_cosine = max(
            vec_score_by_chunk.get(int(e["chunkId"]), 0.0) for e in merged
        )

    rejected = not strong_keyword and (
        top_cosine is None or top_cosine < GATE_VECTOR_MIN
    )

    out = []
    for entry in merged:
        relevance = min(100, round(100 * entry["score"] * (RRF_K + 1) / 2))
        out.append(
            {
                "fileId": entry["fileId"],
                "chunkId": entry["chunkId"],
                "filename": entry["filename"],
                "folder": entry["folder"],
                "content": entry["content"],
                "page_number": entry["page_number"],
                "match": entry["match"],
                "relevance": relevance,
                "snippet": _snippet(entry["content"], q),
                "location": _location(entry["page_number"], entry["section"], entry["filename"]),
            }
        )

    gate = {
        "rejected": rejected,
        "strongKeyword": strong_keyword,
        "topCosine": top_cosine,
        "threshold": GATE_VECTOR_MIN,
    }
    return out, gate