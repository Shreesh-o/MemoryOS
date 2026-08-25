"use client";

import { useMemo, useState } from "react";
import type { Citation, IndexStatus } from "@/lib/types";
import {
  acceptSuggestion,
  attachTag,
  dismissSuggestion,
  fetchFiles,
  fetchSuggestions,
  fetchTags,
  suggestTags,
} from "@/lib/api";
import { useApi } from "@/lib/hooks";
import {
  EmptyState,
  FileTypeBadge,
  resolveTags,
  StatusPill,
  SuggestionChip,
  TagChip,
} from "@/components/ui";
import {
  ChevronRightIcon,
  PlusIcon,
  SearchIcon,
  SparklesIcon,
} from "@/components/icons";

const statusFilters: (IndexStatus | "all")[] = [
  "all",
  "indexed",
  "indexing",
  "queued",
  "failed",
  "stale",
];

export function VaultView({
  onOpenSource,
}: {
  onOpenSource: (citation: Citation) => void;
}) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<IndexStatus | "all">("all");
  const [taggingFor, setTaggingFor] = useState<string | null>(null);
  const [tagDraft, setTagDraft] = useState("");
  const [tagError, setTagError] = useState<string | null>(null);
  const [suggesting, setSuggesting] = useState(false);

  const files = useApi(fetchFiles);
  const tags = useApi(fetchTags);
  const suggestions = useApi(fetchSuggestions);

  const suggestionsByFile = useMemo(() => {
    const map = new Map<string, typeof suggestions.data>();
    for (const s of suggestions.data ?? []) {
      map.set(s.fileId, [...(map.get(s.fileId) ?? []), s]);
    }
    return map;
  }, [suggestions.data]);

  const visible = useMemo(() => {
    const list = files.data ?? [];
    return list.filter((f) => {
      if (status !== "all" && f.status !== status) return false;
      if (query.trim()) {
        const q = query.toLowerCase();
        if (
          !f.name.toLowerCase().includes(q) &&
          !f.path.toLowerCase().includes(q) &&
          !f.tags.some((t) => t.toLowerCase().includes(q))
        ) {
          return false;
        }
      }
      return true;
    });
  }, [files.data, query, status]);

  const indexedCount =
    files.data?.filter((f) => f.status === "indexed").length ?? 0;
  const chunkTotal =
    files.data?.reduce((n, f) => n + f.chunks, 0) ?? 0;

  async function addTag(fileId: string) {
    const name = tagDraft.trim();
    if (!name) return;
    setTagError(null);
    try {
      await attachTag(fileId, name);
      setTagDraft("");
      setTaggingFor(null);
      files.refresh();
      tags.refresh();
    } catch (err) {
      setTagError(err instanceof Error ? err.message : "Tag failed");
    }
  }

  async function runSuggest() {
    if (suggesting) return;
    setSuggesting(true);
    setTagError(null);
    try {
      await suggestTags();
      suggestions.refresh();
      tags.refresh();
    } catch (err) {
      setTagError(err instanceof Error ? err.message : "Suggesting tags failed");
    } finally {
      setSuggesting(false);
    }
  }

  async function accept(fileId: string, tagId: string) {
    try {
      await acceptSuggestion(fileId, tagId);
      await Promise.all([files.refresh(), tags.refresh(), suggestions.refresh()]);
    } catch (err) {
      setTagError(err instanceof Error ? err.message : "Accept failed");
    }
  }

  async function dismiss(fileId: string, tagId: string) {
    try {
      await dismissSuggestion(fileId, tagId);
      suggestions.refresh();
    } catch (err) {
      setTagError(err instanceof Error ? err.message : "Dismiss failed");
    }
  }

  return (
    <div className="flex h-full min-w-0 flex-1 flex-col">
      <header className="border-b border-border px-8 py-5">
        <h1 className="text-2xl font-semibold tracking-tight text-foreground">
          Vault
        </h1>
        <p className="mt-1 text-sm text-muted">
          Every chunk your questions can draw on.
        </p>
        <div className="mt-4 grid max-w-lg grid-cols-3 gap-3">
          <div className="rounded-xl bg-surface p-3 ring-1 ring-inset ring-border">
            <div className="text-lg font-semibold text-foreground">
              {files.data?.length ?? "…"}
            </div>
            <div className="text-[11px] text-muted">files</div>
          </div>
          <div className="rounded-xl bg-surface p-3 ring-1 ring-inset ring-border">
            <div className="text-lg font-semibold text-foreground">{indexedCount}</div>
            <div className="text-[11px] text-muted">indexed</div>
          </div>
          <div className="rounded-xl bg-surface p-3 ring-1 ring-inset ring-border">
            <div className="text-lg font-semibold text-foreground">
              {chunkTotal.toLocaleString()}
            </div>
            <div className="text-[11px] text-muted">chunks</div>
          </div>
        </div>
      </header>

      <div className="space-y-3 border-b border-border px-8 py-4">
        <div className="flex items-center gap-3 rounded-2xl border border-border-strong bg-surface p-2 pl-4 transition-colors focus-within:border-accent/50">
          <SearchIcon className="h-4 w-4 shrink-0 text-muted" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter by name, path or tag…"
            className="flex-1 bg-transparent text-sm text-foreground placeholder:text-muted focus:outline-none"
          />
        </div>
        <div className="flex items-center gap-1.5">
          {statusFilters.map((s) => (
            <button
              key={s}
              onClick={() => setStatus(s)}
              className={`rounded-full px-2.5 py-1 text-[11px] font-medium capitalize transition-colors ${
                status === s
                  ? "bg-surface-2 text-foreground ring-1 ring-inset ring-border-strong"
                  : "text-muted hover:text-foreground"
              }`}
            >
              {s === "all" ? "All" : s}
            </button>
          ))}
          <button
            onClick={runSuggest}
            disabled={suggesting}
            className="ml-auto inline-flex items-center gap-1.5 rounded-full border border-accent/40 bg-accent-soft px-3 py-1 text-[11px] font-medium text-accent transition-colors hover:bg-accent-strong/20 disabled:opacity-50"
            title="Offline: clusters your file embeddings and proposes tags for review"
          >
            <SparklesIcon className="h-3 w-3" />
            {suggesting ? "Suggesting…" : "Suggest tags"}
          </button>
        </div>
        {tagError && (
          <div className="rounded-lg border border-red-500/30 bg-red-500/5 px-3 py-1.5 text-xs text-red-300">
            {tagError}
          </div>
        )}
      </div>

      <div className="flex-1 overflow-y-auto px-8 py-5">
        {files.error && (
          <div className="rounded-2xl border border-red-500/30 bg-red-500/5 p-4 text-sm text-red-300">
            {files.error}
          </div>
        )}

        {files.loading && !files.data && (
          <div className="py-10 text-center text-sm text-muted">
            Loading your vault…
          </div>
        )}

        {!files.loading && !files.error && visible.length === 0 && (
          <EmptyState
            title="Nothing matches that filter."
            className="border-0 shadow-none"
          />
        )}

        <div className="space-y-2">
          {visible.map((f) => {
            const fileTags = resolveTags(f.tags, tags.data ?? []);
            return (
              <div
                key={f.id}
                className="group w-full rounded-xl border border-border bg-surface p-3.5 transition-colors hover:border-accent/40 hover:bg-surface-2/80"
              >
                <button
                  onClick={() =>
                    onOpenSource({
                      fileId: f.id,
                      chunkId: f.id,
                      file: f.name,
                      location: f.path,
                      excerpt: f.snippet.replace(/\*\*/g, ""),
                    })
                  }
                  className="flex w-full items-start gap-3 text-left"
                >
                  <FileTypeBadge type={f.type} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="truncate text-sm font-medium text-foreground">
                        {f.name}
                      </span>
                      <StatusPill status={f.status} />
                    </div>
                    <div className="mt-0.5 truncate text-xs text-muted">
                      {f.path}
                      <span className="text-faint"> · </span>
                      {f.modified}
                      <span className="text-faint"> · </span>
                      {f.size}
                    </div>
                    {f.statusReason && f.status !== "indexed" && (
                      <div className="mt-1 truncate text-[11px] text-orange-300/80">
                        {f.statusReason}
                      </div>
                    )}
                  </div>
                  <div className="flex shrink-0 items-center gap-3 self-center">
                    <span className="font-mono text-[11px] text-muted">
                      {f.chunks} chunks
                    </span>
                    <ChevronRightIcon className="h-4 w-4 text-faint transition-colors group-hover:text-accent" />
                  </div>
                </button>

                <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                  {fileTags.map((t) => (
                    <TagChip key={t.id} tag={t} />
                  ))}
                  {(suggestionsByFile.get(f.id) ?? []).map((s) => (
                    <SuggestionChip
                      key={s.tagId}
                      name={s.name}
                      title={
                        s.reason === "cluster"
                          ? "Suggested: similar files cluster around this topic"
                          : "Suggested: similar to a file you tagged yourself"
                      }
                      onAccept={() => void accept(f.id, s.tagId)}
                      onDismiss={() => void dismiss(f.id, s.tagId)}
                    />
                  ))}
                  {taggingFor === f.id ? (
                    <span className="flex items-center gap-1.5">
                      <input
                        autoFocus
                        value={tagDraft}
                        onChange={(e) => setTagDraft(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") void addTag(f.id);
                          if (e.key === "Escape") {
                            setTaggingFor(null);
                            setTagDraft("");
                          }
                        }}
                        placeholder="tag name"
                        className="w-28 rounded-full border border-border-strong bg-surface px-2.5 py-0.5 text-[11px] text-foreground placeholder:text-faint focus:border-accent/50 focus:outline-none"
                      />
                      <button
                        onClick={() => void addTag(f.id)}
                        className="rounded-full bg-accent px-2 py-0.5 text-[10px] font-semibold text-accent-fg transition-colors hover:bg-accent-strong"
                      >
                        Save
                      </button>
                    </span>
                  ) : (
                    <button
                      onClick={() => {
                        setTaggingFor(f.id);
                        setTagDraft("");
                      }}
                      className="inline-flex items-center gap-1 rounded-full border border-dashed border-border-strong px-2 py-0.5 text-[11px] text-muted transition-colors hover:border-accent/40 hover:text-accent"
                    >
                      <PlusIcon className="h-2.5 w-2.5" />
                      tag
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}