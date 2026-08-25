import json
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from memoryos_shared.locations import configure, current, resolve

from .categorize import suggest_tags
from .config import APP_VERSION, CORS_ORIGINS, DEFAULT_TOP_K
from .db import get_db, init_db
from .llm import LLMError, generate_answer, generation_ready, summarize_file
from .relations import related_files
from .schemas import (
    ChatRequest,
    ChatResponse,
    CitationOut,
    ConnectedFolderOut,
    FileOut,
    FolderCreate,
    DiagnosticsOut,
    EmbedderInfoOut,
    LlmStatusOut,
    StorageOut,
    VaultStatsOut,
    VectorStatsOut,
    RelatedFileOut,
    SearchResultOut,
    SettingsOut,
    SettingsUpdate,
    SuggestTagsOut,
    SummaryOut,
    TagAttachRequest,
    TagOut,
    TagSuggestionOut,
)
from .search import hybrid_search
from .settings_store import (
    PROVIDERS,
    DEFAULT_PROVIDER,
    clear_api_key,
    get_api_key,
    load_settings,
    masked_key,
    save_settings,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure(resolve())
    init_db()
    yield


app = FastAPI(title="MemoryOS API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def db():
    with get_db() as conn:
        yield conn


def human_size(size_bytes) -> str:
    if size_bytes is None:
        return "—"
    value = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{int(value)} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return "—"


def file_tags(conn: sqlite3.Connection, file_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT t.id FROM file_tags ft JOIN tags t ON t.id = ft.tag_id "
        "WHERE ft.file_id = ? ORDER BY t.name",
        (file_id,),
    ).fetchall()
    return [str(r["id"]) for r in rows]


def file_snippet(conn: sqlite3.Connection, file_id: int) -> str:
    row = conn.execute(
        "SELECT content FROM chunks WHERE file_id = ? ORDER BY chunk_index LIMIT 1",
        (file_id,),
    ).fetchone()
    if row is None:
        return "No chunks yet — queued for ingestion."
    text = row["content"].strip()
    return text[:240] + ("…" if len(text) > 240 else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/files", response_model=list[FileOut])
def list_files(
    status: str | None = Query(default=None),
    type: str | None = Query(default=None, alias="type"),
    q: str | None = Query(default=None),
    conn: sqlite3.Connection = Depends(db),
):
    rows = conn.execute(
        "SELECT * FROM files ORDER BY modified_at DESC, filename"
    ).fetchall()
    if status:
        rows = [r for r in rows if r["index_status"] == status]
    if type:
        rows = [r for r in rows if r["file_type"] == type]
    if q:
        needle = q.lower()
        rows = [
            r
            for r in rows
            if needle in r["filename"].lower()
            or needle in r["path"].lower()
            or needle in file_tags(conn, r["id"])
        ]
    out = []
    for row in rows:
        chunks = conn.execute(
            "SELECT COUNT(*) AS n FROM chunks WHERE file_id = ?", (row["id"],)
        ).fetchone()["n"]
        out.append(
            FileOut(
                id=str(row["id"]),
                name=row["filename"],
                path=row["relative_path"],
                type=row["file_type"],
                size=human_size(row["size_bytes"]),
                modified=row["modified_at"] or row["created_at"],
                status=row["index_status"],
                chunks=chunks,
                tags=file_tags(conn, row["id"]),
                folderId=str(row["folder_id"]) if row["folder_id"] is not None else "",
                snippet=file_snippet(conn, row["id"]),
                statusReason=row["status_reason"],
            )
        )
    return out


@app.get("/tags", response_model=list[TagOut])
def list_tags(conn: sqlite3.Connection = Depends(db)):
    rows = conn.execute("SELECT * FROM tags ORDER BY name").fetchall()
    return [TagOut(id=str(r["id"]), name=r["name"], source=r["source"]) for r in rows]


@app.post("/files/{file_id}/tags", response_model=TagOut)
def attach_tag(
    file_id: int,
    body: TagAttachRequest,
    conn: sqlite3.Connection = Depends(db),
):
    tag_name = body.tag.strip()
    if not tag_name:
        raise HTTPException(422, "tag must not be empty")
    exists = conn.execute("SELECT id FROM files WHERE id = ?", (file_id,)).fetchone()
    if not exists:
        raise HTTPException(404, f"file {file_id} not found")
    row = conn.execute("SELECT * FROM tags WHERE name = ?", (tag_name,)).fetchone()
    if row is None:
        cur = conn.execute(
            "INSERT INTO tags (name, source) VALUES (?, 'manual')", (tag_name,)
        )
        tag_id = cur.lastrowid
        source = "manual"
    else:
        tag_id = row["id"]
        source = row["source"]
    conn.execute(
        "INSERT INTO file_tags (file_id, tag_id) VALUES (?, ?) ON CONFLICT DO NOTHING",
        (file_id, tag_id),
    )
    return TagOut(id=str(tag_id), name=tag_name, source=source)


@app.get("/folders", response_model=list[ConnectedFolderOut])
def list_folders(conn: sqlite3.Connection = Depends(db)):
    rows = conn.execute("SELECT * FROM connected_folders ORDER BY path").fetchall()
    out = []
    for row in rows:
        stats = conn.execute(
            """
            SELECT COUNT(*) AS file_count,
                   COALESCE(SUM((SELECT COUNT(*) FROM chunks WHERE file_id = f.id)), 0) AS chunk_count
            FROM files f WHERE f.folder_id = ?
            """,
            (int(row["id"]),),
        ).fetchone()
        out.append(
            ConnectedFolderOut(
                id=str(row["id"]),
                path=row["path"],
                fileCount=stats["file_count"],
                chunkCount=stats["chunk_count"],
                indexProgress=row["index_progress"],
                status=row["index_status"],
                lastIndexed=row["last_indexed"] or "not yet",
            )
        )
    return out


@app.post("/folders", response_model=ConnectedFolderOut)
def create_folder(
    body: FolderCreate,
    conn: sqlite3.Connection = Depends(db),
):
    path = body.path.strip().rstrip("/")
    if not path:
        raise HTTPException(422, "path must not be empty")
    exists = conn.execute(
        "SELECT id FROM connected_folders WHERE path = ?", (path,)
    ).fetchone()
    if exists:
        raise HTTPException(409, f"folder already connected: {path}")
    cur = conn.execute(
        "INSERT INTO connected_folders (path, created_at, index_status, index_progress, last_indexed) "
        "VALUES (?, ?, 'queued', 0, NULL)",
        (path, datetime.now(timezone.utc).isoformat()),
    )
    return ConnectedFolderOut(
        id=str(cur.lastrowid),
        path=path,
        fileCount=0,
        chunkCount=0,
        indexProgress=0.0,
        status="queued",
        lastIndexed="not yet",
    )


@app.patch("/folders/{folder_id}", response_model=ConnectedFolderOut)
def relocate_folder(
    folder_id: int,
    body: FolderCreate,
    conn: sqlite3.Connection = Depends(db),
):
    """Re-point a Connected folder's root (ADR-0011).

    Identity is (folder, relative path), so every file id — and with it tags,
    relations, and citations — survives. The Indexing worker notices the new
    root on its next sync, swaps its watcher, and rescans; unchanged files
    are not re-ingested, files missing at the new root become stale.
    """
    new_root = body.path.strip().rstrip("/")
    if not new_root:
        raise HTTPException(422, "path must not be empty")
    row = conn.execute(
        "SELECT * FROM connected_folders WHERE id = ?", (folder_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"folder {folder_id} not found")
    clash = conn.execute(
        "SELECT id FROM connected_folders WHERE path = ? AND id != ?",
        (new_root, folder_id),
    ).fetchone()
    if clash:
        raise HTTPException(409, f"folder already connected: {new_root}")
    conn.execute(
        "UPDATE connected_folders SET path = ?, index_status = 'queued', "
        "index_progress = 0 WHERE id = ?",
        (new_root, folder_id),
    )
    stats = conn.execute(
        """
        SELECT COUNT(*) AS file_count,
               COALESCE(SUM((SELECT COUNT(*) FROM chunks WHERE file_id = f.id)), 0) AS chunk_count
        FROM files f WHERE f.folder_id = ?
        """,
        (folder_id,),
    ).fetchone()
    return ConnectedFolderOut(
        id=str(folder_id),
        path=new_root,
        fileCount=stats["file_count"],
        chunkCount=stats["chunk_count"],
        indexProgress=0.0,
        status="queued",
        lastIndexed=row["last_indexed"] or "not yet",
    )


@app.get("/settings", response_model=SettingsOut)
def get_settings():
    key = get_api_key()
    provider = key[0] if key else DEFAULT_PROVIDER
    return SettingsOut(
        provider=provider,
        hasApiKey=key is not None,
        maskedKey=masked_key(),
        model=PROVIDERS[provider]["model"],
        generationReady=generation_ready(),
    )


@app.post("/settings", response_model=SettingsOut)
def update_settings(body: SettingsUpdate):
    if body.provider not in PROVIDERS:
        raise HTTPException(422, f"unsupported provider: {body.provider}")
    key = body.apiKey.strip()
    if not key:
        raise HTTPException(422, "apiKey must not be empty")
    save_settings({"provider": body.provider, "api_key": key})
    return get_settings()


@app.delete("/settings", response_model=SettingsOut)
def remove_key():
    clear_api_key()
    return get_settings()


@app.post("/files/{file_id}/summary", response_model=SummaryOut)
def summarize(
    file_id: int,
    conn: sqlite3.Connection = Depends(db),
):
    file_row = conn.execute("SELECT id, filename FROM files WHERE id = ?", (file_id,)).fetchone()
    if file_row is None:
        raise HTTPException(404, f"file {file_id} not found")
    chunks = conn.execute(
        "SELECT content FROM chunks WHERE file_id = ? ORDER BY chunk_index LIMIT 10",
        (file_id,),
    ).fetchall()
    if not chunks:
        raise HTTPException(409, "file has no indexed chunks to summarize yet")
    if get_api_key() is None:
        return SummaryOut(summary=None, needsApiKey=True)
    try:
        summary = summarize_file(file_row["filename"], [c["content"] for c in chunks])
    except LLMError as exc:
        raise HTTPException(502, str(exc)) from exc
    return SummaryOut(summary=summary, needsApiKey=False)


@app.get("/files/{file_id}/related", response_model=list[RelatedFileOut])
def get_related(
    file_id: int,
    conn: sqlite3.Connection = Depends(db),
):
    if conn.execute("SELECT id FROM files WHERE id = ?", (file_id,)).fetchone() is None:
        raise HTTPException(404, f"file {file_id} not found")
    return [RelatedFileOut(**r) for r in related_files(conn, file_id)]


@app.get("/diagnostics", response_model=DiagnosticsOut)
def get_diagnostics(conn: sqlite3.Connection = Depends(db)):
    """Read-only system and index diagnostics for the About page."""
    from memoryos_shared.embed import DEFAULT_MODEL
    from memoryos_shared.qdrant_store import get_store

    status_counts = {
        row["index_status"]: row["n"]
        for row in conn.execute(
            "SELECT index_status, COUNT(*) AS n FROM files GROUP BY index_status"
        ).fetchall()
    }
    chunks = conn.execute("SELECT COUNT(*) AS n FROM chunks").fetchone()["n"]

    vector = {"reachable": False, "collection": "", "points": 0}
    try:
        store = get_store()
        info = store.client.get_collection(store.collection)
        vector = {
            "reachable": True,
            "collection": store.collection,
            "points": info.points_count or 0,
        }
    except Exception:
        pass

    db_path = current().db_path
    settings = load_settings()

    return DiagnosticsOut(
        appVersion=APP_VERSION,
        vault=VaultStatsOut(
            files=sum(status_counts.values()),
            indexed=status_counts.get("indexed", 0),
            skipped=status_counts.get("skipped", 0),
            failed=status_counts.get("failed", 0),
            chunks=chunks,
        ),
        vector=VectorStatsOut(**vector),
        embedder=EmbedderInfoOut(
            backend=os.environ.get("MEMORYOS_EMBEDDER", "sentence-transformers"),
            model=DEFAULT_MODEL,
            cacheDir=str(current().model_cache),
        ),
        storage=StorageOut(
            dbSizeBytes=db_path.stat().st_size if db_path.exists() else 0
        ),
        llm=LlmStatusOut(
            provider=settings.get("provider", DEFAULT_PROVIDER),
            configured=get_api_key() is not None,
        ),
    )


@app.post("/tags/suggest", response_model=SuggestTagsOut)
def run_suggest_tags(conn: sqlite3.Connection = Depends(db)):
    return SuggestTagsOut(suggested=suggest_tags(conn))


@app.get("/tags/suggestions", response_model=list[TagSuggestionOut])
def list_tag_suggestions(conn: sqlite3.Connection = Depends(db)):
    rows = conn.execute(
        "SELECT s.file_id AS file_id, s.tag_id AS tag_id, t.name AS name, "
        "s.score AS score, s.reason AS reason "
        "FROM tag_suggestions s JOIN tags t ON t.id = s.tag_id "
        "WHERE s.status = 'open' ORDER BY s.file_id, s.score DESC"
    ).fetchall()
    return [
        TagSuggestionOut(
            fileId=str(r["file_id"]),
            tagId=str(r["tag_id"]),
            name=r["name"],
            score=r["score"],
            reason=r["reason"],
        )
        for r in rows
    ]


@app.post("/tags/suggestions/{file_id}/{tag_id}/accept", response_model=TagOut)
def accept_suggestion(file_id: int, tag_id: int, conn: sqlite3.Connection = Depends(db)):
    res = conn.execute(
        "SELECT s.tag_id, t.name, t.source FROM tag_suggestions s JOIN tags t ON t.id = s.tag_id "
        "WHERE s.file_id = ? AND s.tag_id = ?",
        (file_id, tag_id),
    ).fetchone()
    if res is None:
        raise HTTPException(404, "suggestion not found")
    conn.execute(
        "INSERT INTO file_tags (file_id, tag_id) VALUES (?, ?) ON CONFLICT DO NOTHING",
        (file_id, tag_id),
    )
    conn.execute(
        "DELETE FROM tag_suggestions WHERE file_id = ? AND tag_id = ?",
        (file_id, tag_id),
    )
    return TagOut(id=str(tag_id), name=res["name"], source=res["source"])


@app.delete("/tags/suggestions/{file_id}/{tag_id}")
def dismiss_suggestion(file_id: int, tag_id: int, conn: sqlite3.Connection = Depends(db)):
    conn.execute(
        "UPDATE tag_suggestions SET status = 'dismissed' WHERE file_id = ? AND tag_id = ?",
        (file_id, tag_id),
    )
    return {"status": "dismissed"}


@app.get("/search", response_model=list[SearchResultOut])
def search(
    q: str = Query(min_length=1),
    top_k: int = Query(default=DEFAULT_TOP_K, ge=1, le=50),
    conn: sqlite3.Connection = Depends(db),
):
    results, gate = hybrid_search(conn, q, top_k)
    return [
        SearchResultOut(
            fileId=r["fileId"],
            relevance=r["relevance"],
            match=r["match"],
            snippet=r["snippet"],
            location=r["location"],
            filename=r["filename"],
            folder=r["folder"],
        )
        for r in results
    ]


@app.post("/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    conn: sqlite3.Connection = Depends(db),
):
    query = body.query.strip()
    if not query:
        raise HTTPException(422, "query must not be empty")

    results, gate = hybrid_search(conn, query, top_k=4)

    citations = []
    for r in results:
        citations.append(
            CitationOut(
                fileId=r["fileId"],
                chunkId=r["chunkId"],
                file=r["filename"],
                location=r["location"],
                excerpt=r["snippet"],
                folder=r["folder"],
            )
        )

    gate_rejected = gate["rejected"]
    needs_api_key = get_api_key() is None
    suggested = []
    if gate_rejected:
        rows = conn.execute(
            "SELECT name FROM tags WHERE source = 'manual' ORDER BY name LIMIT 3"
        ).fetchall()
        suggested = [r["name"] for r in rows]

    answer = ""
    if gate_rejected:
        answer = (
            "I couldn't find a confident match for that in your vault. "
            "The confidence gate declined rather than guess."
        )
    elif not needs_api_key:
        try:
            answer = generate_answer(query, [c.model_dump() for c in citations])
        except LLMError as exc:
            raise HTTPException(502, str(exc)) from exc

    conn.execute(
        "INSERT INTO chat_history (query, answer, cited_chunk_ids, created_at) "
        "VALUES (?, ?, ?, ?)",
        (
            query,
            answer,
            json.dumps([c.chunkId for c in citations]),
            datetime.now(timezone.utc).isoformat(),
        ),
    )

    return ChatResponse(
        answer=answer,
        citations=citations,
        gateRejected=gate_rejected,
        suggestedQueries=suggested,
        needsApiKey=needs_api_key and not gate_rejected,
    )