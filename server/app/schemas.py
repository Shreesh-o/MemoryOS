from typing import Literal, Optional

from pydantic import BaseModel

FileType = Literal["md", "pdf", "docx", "code", "web", "image"]
IndexStatus = Literal["indexed", "indexing", "queued", "failed", "skipped", "stale"]
MatchKind = Literal["semantic", "keyword", "both"]


class TagOut(BaseModel):
    id: str
    name: str
    source: Literal["manual", "suggested"]


class FileOut(BaseModel):
    id: str
    name: str
    path: str
    type: FileType
    size: str
    modified: str
    status: IndexStatus
    chunks: int
    tags: list[str]
    folderId: str
    snippet: str
    statusReason: str | None = None


class ConnectedFolderOut(BaseModel):
    id: str
    path: str
    fileCount: int
    chunkCount: int
    indexProgress: float
    status: IndexStatus
    lastIndexed: str


class SearchResultOut(BaseModel):
    fileId: str
    relevance: int
    match: MatchKind
    snippet: str
    location: str
    filename: str
    folder: str


class CitationOut(BaseModel):
    fileId: str
    chunkId: str
    file: str
    location: str
    excerpt: str
    folder: str = ""


class ChatRequest(BaseModel):
    query: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[CitationOut]
    gateRejected: bool = False
    suggestedQueries: list[str] = []
    needsApiKey: bool = False


class SettingsOut(BaseModel):
    provider: str
    hasApiKey: bool
    maskedKey: str | None = None
    model: str
    generationReady: bool


class SettingsUpdate(BaseModel):
    provider: str = "anthropic"
    apiKey: str


class SummaryOut(BaseModel):
    summary: str | None
    needsApiKey: bool


RelationKind = Literal["link", "tag", "co-occur"]


class RelatedFileOut(BaseModel):
    fileId: str
    name: str
    fileType: FileType
    relations: list[RelationKind]
    weight: float


class TagSuggestionOut(BaseModel):
    fileId: str
    tagId: str
    name: str
    score: float
    reason: Literal["cluster", "similar"]


class SuggestTagsOut(BaseModel):
    suggested: int


class SuggestionAccept(BaseModel):
    pass


class FolderCreate(BaseModel):
    path: str


class TagAttachRequest(BaseModel):
    tag: str

class VaultStatsOut(BaseModel):
    files: int
    indexed: int
    skipped: int
    failed: int
    chunks: int


class VectorStatsOut(BaseModel):
    reachable: bool
    collection: str
    points: int


class EmbedderInfoOut(BaseModel):
    backend: str
    model: str
    cacheDir: str


class StorageOut(BaseModel):
    dbSizeBytes: int


class LlmStatusOut(BaseModel):
    provider: str
    configured: bool


class DiagnosticsOut(BaseModel):
    appVersion: str
    vault: VaultStatsOut
    vector: VectorStatsOut
    embedder: EmbedderInfoOut
    storage: StorageOut
    llm: LlmStatusOut
