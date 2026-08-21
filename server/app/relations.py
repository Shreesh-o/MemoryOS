"""Related-files computation (docs/adr/0007-offline-auto-tagging-and-relations.md).

Merges three sources: stored wikilinks (worker-maintained, both directions),
shared tags (computed live so tag edits never go stale), and stored
co-occurrence weights incremented by hybrid search.
"""

import sqlite3

LINK_OUT_WEIGHT = 3.0
LINK_IN_WEIGHT = 2.0

_RELATION_LABELS = ("link", "tag", "co-occur")


def related_files(conn: sqlite3.Connection, file_id: int, limit: int = 8) -> list[dict]:
    scores: dict[int, dict] = {}

    def add(other: int, relation: str, weight: float) -> None:
        entry = scores.setdefault(other, {"weight": 0.0, "relations": []})
        entry["weight"] += weight
        if relation not in entry["relations"]:
            entry["relations"].append(relation)

    for row in conn.execute(
        "SELECT target_file_id, weight FROM relations "
        "WHERE source_file_id = ? AND relation_type = 'link'",
        (file_id,),
    ):
        add(row["target_file_id"], "link", LINK_OUT_WEIGHT * row["weight"])
    for row in conn.execute(
        "SELECT source_file_id, weight FROM relations "
        "WHERE target_file_id = ? AND relation_type = 'link'",
        (file_id,),
    ):
        add(row["source_file_id"], "link", LINK_IN_WEIGHT * row["weight"])

    for row in conn.execute(
        "SELECT b.file_id AS other, COUNT(*) AS shared "
        "FROM file_tags a JOIN file_tags b ON a.tag_id = b.tag_id AND b.file_id != a.file_id "
        "WHERE a.file_id = ? GROUP BY b.file_id",
        (file_id,),
    ):
        add(row["other"], "tag", float(row["shared"]))

    for row in conn.execute(
        "SELECT target_file_id AS other, weight FROM relations "
        "WHERE source_file_id = ? AND relation_type = 'co-occur'",
        (file_id,),
    ):
        add(row["other"], "co-occur", float(row["weight"]))
    for row in conn.execute(
        "SELECT source_file_id AS other, weight FROM relations "
        "WHERE target_file_id = ? AND relation_type = 'co-occur'",
        (file_id,),
    ):
        add(row["other"], "co-occur", float(row["weight"]))

    out = []
    for other, entry in sorted(scores.items(), key=lambda kv: -kv[1]["weight"])[:limit]:
        row = conn.execute(
            "SELECT id, filename, file_type, index_status FROM files WHERE id = ?",
            (other,),
        ).fetchone()
        if row is None or row["index_status"] != "indexed":
            continue
        out.append(
            {
                "fileId": str(other),
                "name": row["filename"],
                "fileType": row["file_type"],
                "relations": sorted(
                    entry["relations"], key=_RELATION_LABELS.index
                ),
                "weight": round(entry["weight"], 2),
            }
        )
    return out