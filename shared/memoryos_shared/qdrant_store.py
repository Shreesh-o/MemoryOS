"""Qdrant integration shared by the indexing worker and the app server.

A single collection holds one point per SQLite chunk. Point ids equal the
SQLite ``chunks.id``; payload carries metadata only (file_id, chunk_id, path,
filename, position, page_number, section) with the chunk text fetched from
SQLite — see docs/adr/0005-qdrant-and-hybrid-retrieval.md. The endpoint comes
from the configured Locations (ADR-0010); the collection name remains a plain
env-backed constant.
"""

import os
from typing import Any

import qdrant_client
from qdrant_client.http import models as qm

from .locations import Locations, current

QDRANT_COLLECTION = os.environ.get("MEMORYOS_QDRANT_COLLECTION", "memoryos_chunks")


class QdrantStore:
    def __init__(self, url: str | None = None, collection: str | None = None):
        self.client = qdrant_client.QdrantClient(
            url=url or current().qdrant_url, timeout=30
        )
        self.collection = collection or QDRANT_COLLECTION

    def ensure(self, dim: int) -> None:
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=qm.VectorParams(size=dim, distance=qm.Distance.COSINE),
            )

    def upsert(self, points: list[dict[str, Any]]) -> None:
        structs = [
            qm.PointStruct(id=int(p["id"]), vector=p["vector"], payload=p.get("payload", {}))
            for p in points
        ]
        self.client.upsert(collection_name=self.collection, points=structs)

    def delete_by_file(self, file_id: int) -> None:
        self.client.delete(
            collection_name=self.collection,
            points_selector=qm.FilterSelector(
                filter=qm.Filter(
                    must=[qm.FieldCondition(key="file_id", match=qm.MatchValue(value=int(file_id)))]
                )
            ),
        )

    def search(self, vector: list[float], top_k: int) -> list[dict[str, Any]]:
        response = self.client.query_points(
            collection_name=self.collection,
            query=vector,
            limit=top_k,
            with_payload=True,
        )
        return [
            {
                "chunk_id": int(h.payload["chunk_id"]),
                "file_id": int(h.payload["file_id"]),
                "score": h.score,
                "payload": h.payload,
            }
            for h in response.points
        ]


_store: QdrantStore | None = None


def get_store(locations: Locations | None = None) -> QdrantStore:
    global _store
    if _store is None:
        url = locations.qdrant_url if locations is not None else None
        _store = QdrantStore(url=url)
    return _store