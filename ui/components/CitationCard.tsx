"use client";

import type { Citation } from "@/lib/types";
import { FileIcon } from "@/components/icons";

export function CitationCard({
  citation,
  index,
  onOpen,
}: {
  citation: Citation;
  index?: number;
  onOpen: (citation: Citation) => void;
}) {
  return (
    <button
      onClick={() => onOpen(citation)}
      className="group flex w-full items-start gap-3 rounded-xl border border-border bg-surface p-3 text-left transition-colors hover:border-accent/40 hover:bg-surface-2"
    >
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-surface-2 text-foreground ring-1 ring-inset ring-border-strong group-hover:bg-accent-strong/10 group-hover:text-accent">
        <FileIcon className="h-4 w-4" />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline gap-2">
          <span className="truncate text-sm font-medium text-foreground">
            {citation.file}
          </span>
          {index !== undefined && (
            <span className="rounded bg-accent-soft px-1.5 py-px text-[10px] font-semibold text-accent">
              [{index}]
            </span>
          )}
        </div>
        <div className="mt-0.5 truncate text-[11px] text-muted">
          {citation.folder ? `${citation.folder} · ` : ""}
          {citation.location}
        </div>
        <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-muted">
          {citation.excerpt}
        </p>
      </div>
    </button>
  );
}