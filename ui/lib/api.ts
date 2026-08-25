import type {
  Citation,
  ConnectedFolder,
  FileRecord,
  FileSummary,
  RelatedFile,
  SearchResult,
  SettingsInfo,
  Tag,
  TagSuggestion,
  DiagnosticsInfo,
} from "@/lib/types";
import { formatModified } from "@/lib/format";

const API_BASE = process.env.NEXT_PUBLIC_MEMORYOS_API ?? "http://localhost:8000";

interface WireFile {
  id: string;
  name: string;
  path: string;
  type: FileRecord["type"];
  size: string;
  modified: string;
  status: FileRecord["status"];
  chunks: number;
  tags: string[];
  folderId: string;
  snippet: string;
  statusReason?: string | null;
}

export interface ChatResponse {
  answer: string;
  citations: Citation[];
  gateRejected: boolean;
  suggestedQueries: string[];
  needsApiKey: boolean;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...init,
    });
  } catch {
    throw new Error(
      `Cannot reach the MemoryOS API at ${API_BASE}. Is the server running?`,
    );
  }
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${detail || "request failed"}`);
  }
  return res.json() as Promise<T>;
}

function toFileRecord(raw: WireFile): FileRecord {
  return {
    ...raw,
    modified: formatModified(raw.modified),
  };
}

export async function fetchFiles(): Promise<FileRecord[]> {
  const files = await request<WireFile[]>("/files");
  return files.map(toFileRecord);
}

export async function fetchTags(): Promise<Tag[]> {
  return request<Tag[]>("/tags");
}

export async function fetchFolders(): Promise<ConnectedFolder[]> {
  return request<ConnectedFolder[]>("/folders");
}

export async function createFolder(path: string): Promise<ConnectedFolder> {
  return request<ConnectedFolder>("/folders", {
    method: "POST",
    body: JSON.stringify({ path }),
  });
}

export async function searchVault(
  q: string,
  topK = 8,
): Promise<SearchResult[]> {
  const params = new URLSearchParams({ q, top_k: String(topK) });
  return request<SearchResult[]>(`/search?${params}`);
}

export async function sendChat(query: string): Promise<ChatResponse> {
  return request<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify({ query }),
  });
}

export async function attachTag(fileId: string, tag: string): Promise<Tag> {
  return request<Tag>(`/files/${fileId}/tags`, {
    method: "POST",
    body: JSON.stringify({ tag }),
  });
}

export async function getSettings(): Promise<SettingsInfo> {
  return request<SettingsInfo>("/settings");
}

export async function saveSettings(
  provider: string,
  apiKey: string,
): Promise<SettingsInfo> {
  return request<SettingsInfo>("/settings", {
    method: "POST",
    body: JSON.stringify({ provider, apiKey }),
  });
}

export async function clearApiKey(): Promise<SettingsInfo> {
  return request<SettingsInfo>("/settings", { method: "DELETE" });
}

export async function summarizeFile(fileId: string): Promise<FileSummary> {
  return request<FileSummary>(`/files/${fileId}/summary`, { method: "POST" });
}

export async function fetchRelated(fileId: string): Promise<RelatedFile[]> {
  return request<RelatedFile[]>(`/files/${fileId}/related`);
}

export async function suggestTags(): Promise<{ suggested: number }> {
  return request<{ suggested: number }>("/tags/suggest", { method: "POST" });
}

export async function fetchSuggestions(): Promise<TagSuggestion[]> {
  return request<TagSuggestion[]>("/tags/suggestions");
}

export async function acceptSuggestion(
  fileId: string,
  tagId: string,
): Promise<Tag> {
  return request<Tag>(`/tags/suggestions/${fileId}/${tagId}/accept`, {
    method: "POST",
  });
}

export async function dismissSuggestion(
  fileId: string,
  tagId: string,
): Promise<void> {
  await request<{ status: string }>(
    `/tags/suggestions/${fileId}/${tagId}`,
    { method: "DELETE" },
  );
}
export async function fetchDiagnostics(): Promise<DiagnosticsInfo> {
  return request<DiagnosticsInfo>("/diagnostics");
}
