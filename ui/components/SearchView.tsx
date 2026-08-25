"use client";

import { useEffect, useMemo, useState } from "react";
import type { Citation, FileType, SearchResult } from "@/lib/types";
import { fetchFiles, fetchTags, searchVault } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { FileTypeBadge, resolveTags, TagChip } from "@/components/ui";
import { ChevronRightIcon, SearchIcon } from "@/components/icons";

const typeFilters: { id: FileType | "all"; label: string }[] = [
  { id: "all", label: "All" },
  { id: "md", label: "MD" },
  { id: "pdf", label: "PDF" },
  { id: "code", label: "Code" },
  { id: "web", label: "Web" },
  { id: "image", label: "Image" },
];

function highlight(text: string, query: string) {
  if (!query.trim()) return text;
  const escaped = query.trim().replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const re = new RegExp(`(${escaped})`, "i");
  const parts = text.split(re);
  return parts.map((part, i) =>
    re.test(part) ? (
      <mark key={i} className="rounded-sm bg-accent/25 px-px text-background">
        {part}
      </mark>
    ) : (
      <span key={i}>{part}</span>
    ),
  );
}

function matchBadge(match: SearchResult["match"]) {
  switch (match) {
    case "both":
      return (
        <span className="rounded-full bg-accent-soft px-2 py-0.5 text-[10px] font-semibold text-accent ring-1 ring-inset ring-accent/25">
          semantic + keyword
        </span>
      );
    case "semantic":
      return (
        <span className="rounded-full bg-sky-500/10 px-2 py-0.5 text-[10px] font-semibold text-sky-400 ring-1 ring-inset ring-sky-500/30">
          semantic
        </span>
      );
    case "keyword":
      return (
        <span className="rounded-full bg-zinc-500/10 px-2 py-0.5 text-[10px] font-semibold text-muted ring-1 ring-inset ring-border-strong/40">
          keyword
        </span>
      );
  }
}

export function SearchView({
  onOpenSource,
}: {
  onOpenSource: (citation: Citation) => void;
}) {
  const [query, setQuery] = useState("chunk overlap");
  const [debounced, setDebounced] = useState("chunk overlap");
  const [hybrid, setHybrid] = useState(true);
  const [typeFilter, setTypeFilter] = useState<FileType | "all">("all");

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(query), 300);
    return () => clearTimeout(timer);
  }, [query]);

  const search = useApi(
    () =>
      debounced.trim()
        ? searchVault(debounced)
        : Promise.resolve<SearchResult[]>([]),
    [debounced],
  );
  const files = useApi(fetchFiles);
  const tags = useApi(fetchTags);

  const byId = useMemo(
    () => new Map((files.data ?? []).map((f) => [f.id, f])),
    [files.data],
  );
  const tagById = useMemo(
    () => new Map((tags.data ?? []).map((t) => [t.id, t])),
    [tags.data],
  );

  const results = useMemo(() => {
    let list = search.data ?? [];
    if (!hybrid) list = list.filter((r) => r.match !== "semantic");
    if (typeFilter !== "all") {
      list = list.filter((r) => byId.get(r.fileId)?.type === typeFilter);
    }
    return list;
  }, [search.data, hybrid, typeFilter, byId]);

  return (
    <div className="flex h-full min-w-0 flex-1 flex-col">
      <header className="border-b border-border px-8 py-5">
        <div className="flex items-center gap-2 text-xs font-medium text-accent">
          <SearchIcon className="h-3.5 w-3.5" />
          Hybrid retrieval
        </div>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-foreground">
          Search
        </h1>
      </header>

      <div className="space-y-3 border-b border-border px-8 py-4">
        <div className="flex items-center gap-3 rounded-2xl border border-border-strong bg-surface p-2 pl-4 transition-colors focus-within:border-accent/50">
          <SearchIcon className="h-4 w-4 shrink-0 text-muted" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search your vault…"
            className="flex-1 bg-transparent text-sm text-foreground placeholder:text-muted focus:outline-none"
          />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-1.5">
            {typeFilters.map((f) => (
              <button
                key={f.id}
                onClick={() => setTypeFilter(f.id)}
                className={`rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors ${
                  typeFilter === f.id
                    ? "bg-surface-2 text-foreground ring-1 ring-inset ring-border-strong"
                    : "text-muted hover:text-foreground"
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>
          <button
            onClick={() => setHybrid((h) => !h)}
            className={`flex items-center gap-2 rounded-full px-3 py-1 text-[11px] font-medium ring-1 ring-inset transition-colors ${
              hybrid
                ? "bg-accent-soft text-accent ring-accent/25"
                : "text-muted ring-border-strong hover:text-foreground"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${hybrid ? "bg-accent" : "bg-faint"}`}
            />
            {hybrid ? "Hybrid · semantic + keyword" : "Keyword only"}
          </button>
        </div>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto px-8 py-5">
        <div className="text-xs text-muted">
          {results.length} result{results.length === 1 ? "" : "s"}
          {debounced.trim() && (
            <>
              {" "}
              for <span className="font-medium text-foreground">"{debounced}"</span>
            </>
          )}
        </div>

        {search.error && (
          <div className="rounded-2xl border border-red-500/30 bg-red-500/5 p-4 text-sm text-red-300">
            {search.error}
          </div>
        )}

        {search.loading && !search.data && (
          <div className="py-10 text-center text-sm text-muted">
            Searching your vault…
          </div>
        )}

        {!search.loading && !search.error && results.length === 0 && (
          <div className="rounded-2xl border border-dashed border-border p-10 text-center text-sm text-muted">
            No matches. Try different words or check that the server is running.
          </div>
        )}

        {results.map((r) => {
          const file = byId.get(r.fileId);
          if (!file) return null;
          return (
            <button
              key={r.fileId}
              onClick={() =>
                onOpenSource({
                  fileId: r.fileId,
                  chunkId: r.fileId,
                  file: r.filename || file.name,
                  location: r.location,
                  excerpt: r.snippet.replace(/\*\*/g, ""),
                  folder: r.folder,
                })
              }
              className="group w-full rounded-2xl border border-border bg-surface p-4 text-left transition-colors hover:border-accent/40 hover:bg-surface-2/80"
            >
              <div className="flex items-center gap-2.5">
                <FileTypeBadge type={file.type} />
                <span className="truncate text-sm font-medium text-foreground">
                  {r.filename || file.name}
                </span>
                <span
                  className="hidden max-w-[16rem] truncate text-xs text-muted sm:inline"
                  title={r.folder}
                >
                  {r.folder}
                </span>
                <span className="ml-auto shrink-0 font-mono text-[11px] text-muted">
                  {r.location}
                </span>
              </div>
              <div className="mt-2.5 flex items-center gap-3">
                <div className="flex items-center gap-2">
                  <div className="h-1 w-16 overflow-hidden rounded-full bg-surface-2">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-accent to-accent-strong"
                      style={{ width: `${r.relevance}%` }}
                    />
                  </div>
                  <span className="font-mono text-[11px] text-muted">
                    {r.relevance}%
                  </span>
                </div>
                {matchBadge(r.match)}
                <ChevronRightIcon className="ml-auto h-4 w-4 text-faint transition-colors group-hover:text-accent" />
              </div>
              <p className="mt-2 text-sm leading-relaxed text-muted">
                {highlight(r.snippet, debounced)}
              </p>
              {file.tags.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {resolveTags(file.tags, [...tagById.values()]).map((t) => (
                    <TagChip key={t.id} tag={t} />
                  ))}
                </div>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}