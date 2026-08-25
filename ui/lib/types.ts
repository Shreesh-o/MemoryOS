export type FileType = "md" | "pdf" | "docx" | "code" | "web" | "image";

export type IndexStatus = "indexed" | "indexing" | "queued" | "failed" | "skipped" | "stale";

export type View =
  | "ask"
  | "search"
  | "vault"
  | "folders"
  | "settings"
  | "about";

export interface Tag {
  id: string;
  name: string;
  source: "manual" | "suggested";
}

export interface ConnectedFolder {
  id: string;
  path: string;
  fileCount: number;
  chunkCount: number;
  indexProgress: number;
  status: IndexStatus;
  lastIndexed: string;
}

export interface FileRecord {
  id: string;
  name: string;
  path: string;
  type: FileType;
  size: string;
  modified: string;
  status: IndexStatus;
  chunks: number;
  tags: string[];
  folderId: string;
  snippet: string;
  statusReason?: string | null;
}

export interface Citation {
  fileId: string;
  chunkId: string;
  file: string;
  location: string;
  excerpt: string;
  folder?: string;
}

export interface ChatTurn {
  role: "user" | "assistant";
  text: string;
  citations?: Citation[];
  gateRejected?: boolean;
  suggestedQueries?: string[];
  needsApiKey?: boolean;
}

export interface SettingsInfo {
  provider: string;
  hasApiKey: boolean;
  maskedKey: string | null;
  model: string;
  generationReady: boolean;
}

export interface FileSummary {
  summary: string | null;
  needsApiKey: boolean;
}

export type RelationKind = "link" | "tag" | "co-occur";

export interface RelatedFile {
  fileId: string;
  name: string;
  fileType: FileType;
  relations: RelationKind[];
  weight: number;
}

export interface TagSuggestion {
  fileId: string;
  tagId: string;
  name: string;
  score: number;
  reason: "cluster" | "similar";
}

export interface SearchResult {
  fileId: string;
  relevance: number;
  match: "semantic" | "keyword" | "both";
  snippet: string;
  location: string;
  filename: string;
  folder: string;
}

export interface SourceContext {
  file: FileRecord;
  location: string;
  excerpt: string;
  related: FileRecord[];
}
export interface DiagnosticsInfo {
  appVersion: string;
  vault: { files: number; indexed: number; skipped: number; failed: number; chunks: number };
  vector: { reachable: boolean; collection: string; points: number };
  embedder: { backend: string; model: string; cacheDir: string };
  storage: { dbSizeBytes: number };
  llm: { provider: string; configured: boolean };
}
