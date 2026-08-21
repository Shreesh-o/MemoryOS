"""Offline auto-tagging from stored embeddings (docs/adr/0007).

No LLM and no network: per-file centroids come from the vectors already in
Qdrant, cluster labels from TF-IDF-style term scoring over chunk text in
SQLite. Suggestions are written to tag_suggestions and never applied to
file_tags without user confirmation.
"""

import re
import sqlite3
from collections import Counter
from datetime import datetime, timezone

import numpy as np

from memoryos_shared.qdrant_store import get_store

CLUSTER_THRESHOLD = 0.55
PROPAGATION_THRESHOLD = 0.50
MAX_SUGGESTIONS_PER_FILE = 3
MIN_TERM_LEN = 4
MIN_TERM_FREQ = 3
MIN_TERM_FILES = 2

_STOPWORDS = frozenset(
    """a about after all also an and any are as at be because been before being
    between both but by can could did do does doing down during each even few
    for from further had has have having he her here hers him his how i if in
    into is it its itself just like more most my no nor not now of off on once
    only or other our ours out over own same she should so some such than that
    the their theirs them then there these they this those through to too under
    until up very was we were what when where which while who whom why will
    with would you your yours""".split()
)

# Generic document vocabulary that won labels on real content (ADR-0007).
_GENERIC_DOC_TERMS = frozenset(
    """unit page course chapter explain question questions answer answers note
    notes example examples figure table print agent data file files introduction
    problem solution study syllabus topic module lecture assignment semester exam
    university college student students subject subjects using based including
    total number name value values type types system model method methods result
    results different following between which where their there this that with
    from have been will can may each other more most also very when what how why
    content content overview summary introduction definition define describe
    write short long marks marks""".split()
)
_STOPWORDS = _STOPWORDS | _GENERIC_DOC_TERMS

_TERM = re.compile(r"[a-z][a-z0-9-]{2,}")


def _terms(text: str) -> list[str]:
    return [
        t
        for t in _TERM.findall(text.lower())
        if len(t) >= MIN_TERM_LEN and t not in _STOPWORDS
    ]


def file_centroids(conn: sqlite3.Connection) -> dict[int, np.ndarray]:
    """Mean of each file's chunk vectors, read from Qdrant."""
    store = get_store()
    sums: dict[int, np.ndarray] = {}
    counts: dict[int, int] = {}
    offset: object = None
    while True:
        points, offset = store.client.scroll(
            collection_name=store.collection,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=True,
        )
        for point in points:
            fid = point.payload.get("file_id")
            if fid is None or point.vector is None:
                continue
            vec = np.asarray(point.vector, dtype=np.float32)
            existing = sums.get(fid)
            sums[fid] = vec if existing is None else existing + vec
            counts[fid] = counts.get(fid, 0) + 1
        if offset is None:
            break
    centroids: dict[int, np.ndarray] = {}
    for fid, total in sums.items():
        centroid = total / counts[fid]
        norm = float(np.linalg.norm(centroid))
        if norm > 0:
            centroids[fid] = centroid / norm
    return centroids


def _cluster(centroids: dict[int, np.ndarray]) -> list[list[int]]:
    ids = sorted(centroids)
    if not ids:
        return []
    matrix = np.stack([centroids[fid] for fid in ids])
    assigned: set[int] = set()
    clusters: list[list[int]] = []
    for i, fid in enumerate(ids):
        if fid in assigned:
            continue
        sims = matrix @ matrix[i]
        members = [ids[j] for j in np.where(sims >= CLUSTER_THRESHOLD)[0]]
        clusters.append(members)
        assigned.update(members)
    return clusters


def _cluster_label(
    members: list[int], texts: dict[int, str], df: Counter
) -> tuple[str | None, float]:
    """Best distinguishing label plus its raw TF-IDF strength (ADR-0007)."""
    tf: Counter = Counter()
    files_with: Counter = Counter()
    for fid in members:
        terms = _terms(texts.get(fid, ""))
        tf.update(terms)
        files_with.update(set(terms))
    candidates = [
        (count, term)
        for term, count in tf.items()
        if count >= MIN_TERM_FREQ and files_with[term] >= MIN_TERM_FILES
    ]
    if not candidates:
        return None, 0.0
    scored = sorted(
        ((count / (1.0 + df.get(term, 0)), term) for count, term in candidates),
        reverse=True,
    )
    label = "-".join(term for _, term in scored[:2])
    return label, scored[0][0]


def suggest_tags(conn: sqlite3.Connection) -> int:
    """Recompute suggestions for all indexed files. Returns rows written."""
    centroids = file_centroids(conn)

    texts: dict[int, str] = {}
    for row in conn.execute("SELECT file_id, content FROM chunks"):
        texts[row["file_id"]] = texts.get(row["file_id"], "") + "\n" + row["content"]
    texts = {fid: t for fid, t in texts.items() if fid in centroids}

    df: Counter = Counter()
    for fid, text in texts.items():
        df.update(set(_terms(text)))

    manual_tags: dict[int, set[str]] = {}
    for row in conn.execute(
        "SELECT ft.file_id, t.name FROM file_tags ft JOIN tags t ON t.id = ft.tag_id "
        "WHERE t.source = 'manual'"
    ):
        manual_tags.setdefault(row["file_id"], set()).add(row["name"])

    attached: dict[int, set[str]] = {}
    for row in conn.execute(
        "SELECT ft.file_id, t.name FROM file_tags ft JOIN tags t ON t.id = ft.tag_id"
    ):
        attached.setdefault(row["file_id"], set()).add(row["name"])

    candidates: dict[tuple[int, str], tuple[float, str]] = {}

    label_strengths: dict[str, float] = {}
    for members in _cluster(centroids):
        if len(members) < 2:
            continue
        label, strength = _cluster_label(members, texts, df)
        if not label:
            continue
        label_strengths[label] = max(label_strengths.get(label, 0.0), strength)
    max_strength = max(label_strengths.values(), default=0.0)
    for members in _cluster(centroids):
        if len(members) < 2:
            continue
        label, _ = _cluster_label(members, texts, df)
        if not label:
            continue
        score = (
            round(label_strengths[label] / max_strength, 2) if max_strength else 1.0
        )
        for fid in members:
            candidates.setdefault((fid, label), (score, "cluster"))

    ids = sorted(centroids)
    for fid in ids:
        for other in ids:
            if other == fid:
                continue
            sim = float(centroids[fid] @ centroids[other])
            if sim < PROPAGATION_THRESHOLD:
                continue
            for name in manual_tags.get(other, ()):
                key = (fid, name)
                if key not in candidates or candidates[key][0] < sim:
                    candidates[key] = (round(sim, 3), "similar")

    now = datetime.now(timezone.utc).isoformat()
    per_file: dict[int, list[tuple[str, float, str]]] = {}
    for (fid, name), (score, reason) in candidates.items():
        if name in attached.get(fid, set()):
            continue
        per_file.setdefault(fid, []).append((name, score, reason))

    # Dismissed suggestions persist (status='dismissed') and must survive
    # recompute; only open rows are regenerated. A dismissed row also blocks
    # regeneration of the same (file, tag) pair via INSERT OR IGNORE below.
    conn.execute("DELETE FROM tag_suggestions WHERE status = 'open'")
    conn.execute(
        "DELETE FROM tag_suggestions WHERE EXISTS ("
        "SELECT 1 FROM file_tags ft WHERE ft.file_id = tag_suggestions.file_id "
        "AND ft.tag_id = tag_suggestions.tag_id)"
    )
    written = 0
    for fid, entries in per_file.items():
        entries.sort(key=lambda e: -e[1])
        for name, score, reason in entries[:MAX_SUGGESTIONS_PER_FILE]:
            row = conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()
            if row is None:
                cur = conn.execute(
                    "INSERT INTO tags (name, source) VALUES (?, 'suggested')", (name,)
                )
                tag_id = cur.lastrowid
            else:
                tag_id = row["id"]
            cur = conn.execute(
                "INSERT OR IGNORE INTO tag_suggestions "
                "(file_id, tag_id, score, reason, status, created_at) "
                "VALUES (?, ?, ?, ?, 'open', ?)",
                (fid, tag_id, score, reason, now),
            )
            written += cur.rowcount
    return written