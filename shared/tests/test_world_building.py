"""World-building: construct Locations in a temp dir and build the real
thing through public interfaces — schema, vector store, embedder."""

import inspect
import sqlite3
import uuid

import pytest

from memoryos_shared.locations import Locations
from memoryos_shared.qdrant_store import QdrantStore

EXPECTED_TABLES = {
    "files",
    "chunks",
    "chunks_fts",
    "tags",
    "file_tags",
    "tag_suggestions",
    "relations",
    "chat_history",
    "connected_folders",
}


def test_init_db_builds_schema_and_is_idempotent(tmp_path):
    from memoryos_shared.schema import init_db

    loc = Locations.with_data_dir(tmp_path)
    init_db(loc)

    conn = sqlite3.connect(loc.db_path)
    try:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert EXPECTED_TABLES <= tables

        suggestion_cols = {row[1] for row in conn.execute("PRAGMA table_info(tag_suggestions)")}
        assert "status" in suggestion_cols
        files_cols = {row[1] for row in conn.execute("PRAGMA table_info(files)")}
        assert "status_reason" in files_cols
        chunks_cols = {row[1] for row in conn.execute("PRAGMA table_info(chunks)")}
        assert {"section", "vector_id"} <= chunks_cols
    finally:
        conn.close()

    init_db(loc)


def test_qdrant_round_trip_at_throwaway_collection(tmp_path):
    loc = Locations.with_data_dir(tmp_path)
    store = QdrantStore(url=loc.qdrant_url, collection=f"memtest_{uuid.uuid4().hex[:8]}")
    try:
        try:
            store.ensure(dim=4)
        except Exception:
            pytest.skip("Qdrant not reachable — world-building round-trip needs it")

        store.upsert(
            [
                {
                    "id": 1,
                    "vector": [1.0, 0.0, 0.0, 0.0],
                    "payload": {"file_id": 7, "chunk_id": 1, "position": 0},
                }
            ]
        )
        hits = store.search([1.0, 0.0, 0.0, 0.0], top_k=5)
        assert len(hits) == 1
        assert hits[0]["file_id"] == 7
        assert hits[0]["chunk_id"] == 1

        store.delete_by_file(7)
        assert store.search([1.0, 0.0, 0.0, 0.0], top_k=5) == []
    finally:
        store.client.delete_collection(store.collection)


def test_dummy_embedder_end_to_end(monkeypatch):
    from memoryos_shared.embed import DummyEmbedder, get_embedder

    monkeypatch.setenv("MEMORYOS_EMBEDDER", "dummy")
    embedder = get_embedder()
    assert isinstance(embedder, DummyEmbedder)
    vectors = embedder.embed(["alpha", "alpha", "beta"])
    assert len(vectors) == 3
    assert all(len(v) == embedder.dim for v in vectors)
    assert vectors[0] == vectors[1], "dummy embedder must be deterministic"
    assert abs(sum(v * v for v in vectors[0]) - 1.0) < 1e-6, "vectors are normalized"


def test_sentence_transformers_interface_takes_cache_folder():
    from memoryos_shared.embed import SentenceTransformersEmbedder

    params = inspect.signature(SentenceTransformersEmbedder.__init__).parameters
    assert "cache_folder" in params