"use client";

import { useState } from "react";
import type { Citation, FileSummary, RelationKind, View } from "@/lib/types";
import { fetchFiles, fetchRelated, fetchTags, summarizeFile } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { Button } from "@/components/ui/button";
import {
  EmptyState,
  FileTypeBadge,
  resolveTags,
  TagChip,
} from "@/components/ui";
import {
  AlertIcon,
  FileIcon,
  KeyIcon,
  LinkIcon,
  SparklesIcon,
  XIcon,
} from "@/components/icons";

const relationLabel: Record<RelationKind, string> = {
  link: "links here",
  tag: "shared tags",
  "co-occur": "co-occur",
};

export function SourceDrawer({
  citation,
  onClose,
  onOpenSource,
  onNavigate,
}: {
  citation: Citation | null;
  onClose: () => void;
  onOpenSource: (citation: Citation) => void;
  onNavigate: (v: View) => void;
}) {
  const files = useApi(fetchFiles);
  const tags = useApi(fetchTags);
  const [summary, setSummary] = useState<FileSummary | null>(null);
  const [summarizing, setSummarizing] = useState(false);
  const [summaryError, setSummaryError] = useState<string | null>(null);

  const file = citation
    ? (files.data ?? []).find((f) => f.id === citation.fileId) ?? null
    : null;

  const related = useApi(
    () => (file ? fetchRelated(file.id) : Promise.resolve([])),
    [file?.id],
  );

  async function runSummary() {
    if (!file || summarizing) return;
    setSummarizing(true);
    setSummaryError(null);
    setSummary(null);
    try {
      setSummary(await summarizeFile(file.id));
    } catch (err) {
      setSummaryError(err instanceof Error ? err.message : "Summary failed");
    } finally {
      setSummarizing(false);
    }
  }

  function openRelated(relatedId: string) {
    const target = (files.data ?? []).find((f) => f.id === relatedId);
    if (!target) return;
    onOpenSource({
      fileId: target.id,
      chunkId: target.id,
      file: target.name,
      location: target.path,
      excerpt: target.snippet,
    });
  }

  return (
    <aside
      className={`shrink-0 border-l border-border bg-surface transition-[width] duration-300 ${
        citation ? "w-[22rem]" : "w-0 overflow-hidden border-l-0"
      }`}
    >
      {citation && (
        <div className="flex h-full flex-col">
          <div className="flex items-start justify-between border-b border-border px-5 py-4">
            <div>
              <div className="text-xs font-medium uppercase tracking-wide text-muted">
                Source
              </div>
              <h2 className="mt-1 flex items-center gap-2 text-sm font-semibold text-foreground">
                <FileIcon className="h-4 w-4 text-accent" />
                <span className="truncate">{citation.file}</span>
              </h2>
              {citation.folder && (
                <div
                  className="mt-0.5 truncate text-[11px] text-muted"
                  title={citation.folder}
                >
                  {citation.folder}
                </div>
              )}
            </div>
            <button
              onClick={onClose}
              className="rounded-lg p-1.5 text-muted transition-colors hover:bg-surface-2 hover:text-foreground"
            >
              <XIcon className="h-4 w-4" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-5 py-4">
            <div className="flex items-center gap-2">
              {file && <FileTypeBadge type={file.type} />}
              <span className="truncate font-mono text-[11px] text-muted">
                {citation.location}
              </span>
            </div>

            <div className="mt-4">
              <div className="mb-1.5 text-[11px] font-medium uppercase tracking-wide text-muted">
                Cited chunk
              </div>
              <blockquote className="rounded-xl border border-accent/35 bg-accent-soft p-3.5 text-sm leading-relaxed text-foreground">
                {citation.excerpt}
              </blockquote>
            </div>

            {file && (
              <>
                <div className="mt-4">
                  <div className="mb-1.5 text-[11px] font-medium uppercase tracking-wide text-muted">
                    File metadata
                  </div>
                  <dl className="space-y-1.5 text-xs">
                    <div className="flex justify-between gap-4">
                      <dt className="text-muted">Path</dt>
                      <dd className="truncate text-right font-mono text-foreground">
                        {file.path}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-4">
                      <dt className="text-muted">Size</dt>
                      <dd className="font-mono text-foreground">{file.size}</dd>
                    </div>
                    <div className="flex justify-between gap-4">
                      <dt className="text-muted">Modified</dt>
                      <dd className="text-foreground">{file.modified}</dd>
                    </div>
                    <div className="flex justify-between gap-4">
                      <dt className="text-muted">Chunks</dt>
                      <dd className="font-mono text-foreground">{file.chunks}</dd>
                    </div>
                  </dl>
                </div>

                {file.tags.length > 0 && (
                  <div className="mt-4">
                    <div className="mb-1.5 text-[11px] font-medium uppercase tracking-wide text-muted">
                      Tags
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {resolveTags(file.tags, tags.data ?? []).map((t) => (
                        <TagChip key={t.id} tag={t} />
                      ))}
                    </div>
                  </div>
                )}

                <div className="mt-4">
                  <div className="mb-1.5 font-mono text-[10px] uppercase tracking-widest text-faint">
                    summarize
                  </div>
                  <Button
                    variant="accent-outline"
                    size="sm"
                    onClick={runSummary}
                    disabled={summarizing}
                  >
                    <SparklesIcon className="h-3 w-3" />
                    {summarizing ? "Summarizing…" : "Summarize this file"}
                  </Button>
                  {summaryError && (
                    <div className="mt-2 flex items-start gap-1.5 rounded-lg border border-red-500/30 bg-red-500/5 px-2.5 py-1.5 text-xs text-red-300">
                      <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                      {summaryError}
                    </div>
                  )}
                  {summary?.needsApiKey && (
                    <div className="mt-2 rounded-lg border border-sky-500/30 bg-sky-500/5 px-2.5 py-2 text-xs text-sky-300">
                      Summaries are generated in the cloud and need an API key.
                      <button
                        onClick={() => onNavigate("settings")}
                        className="ml-1.5 font-semibold underline underline-offset-2 hover:text-sky-200"
                      >
                        Add one in Settings
                      </button>
                    </div>
                  )}
                  {summary?.summary && (
                    <div className="mt-2 whitespace-pre-wrap rounded-xl border border-border bg-surface p-3 text-xs leading-relaxed text-foreground">
                      {summary.summary}
                    </div>
                  )}
                </div>
              </>
            )}

            <div className="mt-5 border-t border-border pt-4">
              <div className="mb-2 flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-widest text-faint">
                <LinkIcon className="h-3.5 w-3.5" />
                related
              </div>
              {(related.data ?? []).length > 0 ? (
                <div className="overflow-hidden rounded-lg border border-border divide-y divide-border">
                  {(related.data ?? []).map((r) => (
                    <button
                      key={r.fileId}
                      onClick={() => openRelated(r.fileId)}
                      className="flex w-full items-center gap-2 px-2.5 py-1.5 text-left transition-colors hover:bg-surface-2"
                    >
                      <FileTypeBadge type={r.fileType} />
                      <span className="truncate text-xs text-foreground">
                        {r.name}
                      </span>
                      <span className="ml-auto shrink-0 font-mono text-[9px] text-faint">
                        {r.relations.map((rel) => relationLabel[rel]).join(" · ")}
                      </span>
                    </button>
                  ))}
                </div>
              ) : (
                <EmptyState
                  mono
                  title="// no relations yet"
                  hint="Links, shared tags, and co-occurring searches will land here."
                  className="px-2.5 py-3 text-left"
                />
              )}
            </div>
          </div>
        </div>
      )}
    </aside>
  );
}