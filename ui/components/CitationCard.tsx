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
      className="group flex w-full items-start gap-3 rounded-xl border border-zinc-800 bg-zinc-900/60 p-3 text-left transition-colors hover:border-violet-500/40 hover:bg-zinc-900"
    >
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-zinc-800 text-zinc-300 ring-1 ring-inset ring-zinc-700/60 group-hover:bg-violet-500/10 group-hover:text-violet-400">
        <FileIcon className="h-4 w-4" />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline gap-2">
          <span className="truncate text-sm font-medium text-zinc-200">
            {citation.file}
          </span>
          {index !== undefined && (
            <span className="rounded bg-violet-500/15 px-1.5 py-px text-[10px] font-semibold text-violet-400">
              [{index}]
            </span>
          )}
        </div>
        <div className="mt-0.5 truncate text-[11px] text-zinc-500">
          {citation.folder ? `${citation.folder} · ` : ""}
          {citation.location}
        </div>
        <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-zinc-400">
          {citation.excerpt}
        </p>
      </div>
    </button>
  );
}