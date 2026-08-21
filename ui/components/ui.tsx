import type { FileType, IndexStatus, Tag } from "@/lib/types";

export function resolveTags(ids: string[], all: Tag[]): Tag[] {
  const byId = new Map(all.map((t) => [t.id, t]));
  return ids
    .map((id) => byId.get(id))
    .filter((t): t is Tag => Boolean(t));
}

export function fileTypeLabel(type: FileType): string {
  return type === "code" ? "code" : type === "web" ? "web" : type.toUpperCase();
}

export function fileTypeColor(type: FileType): string {
  switch (type) {
    case "md":
      return "bg-sky-500/10 text-sky-400 ring-sky-500/30";
    case "pdf":
      return "bg-rose-500/10 text-rose-400 ring-rose-500/30";
    case "docx":
      return "bg-blue-500/10 text-blue-400 ring-blue-500/30";
    case "code":
      return "bg-emerald-500/10 text-emerald-400 ring-emerald-500/30";
    case "web":
      return "bg-violet-500/10 text-violet-400 ring-violet-500/30";
    case "image":
      return "bg-amber-500/10 text-amber-400 ring-amber-500/30";
  }
}

export function statusLabel(status: IndexStatus): string {
  switch (status) {
    case "indexed":
      return "Indexed";
    case "indexing":
      return "Indexing";
    case "queued":
      return "Queued";
    case "failed":
      return "Failed";
    case "skipped":
      return "Skipped";
    case "stale":
      return "Stale";
  }
}

export function statusStyle(status: IndexStatus): string {
  switch (status) {
    case "indexed":
      return "bg-emerald-500/10 text-emerald-400 ring-emerald-500/30";
    case "indexing":
      return "bg-amber-500/10 text-amber-400 ring-amber-500/30";
    case "queued":
      return "bg-zinc-500/10 text-zinc-400 ring-zinc-500/30";
    case "failed":
      return "bg-red-500/10 text-red-400 ring-red-500/30";
    case "skipped":
      return "bg-orange-500/10 text-orange-400 ring-orange-500/30";
    case "stale":
      return "bg-yellow-500/10 text-yellow-400 ring-yellow-500/30";
  }
}

export function StatusPill({ status }: { status: IndexStatus }) {
  const dot =
    status === "indexed"
      ? "bg-emerald-400"
      : status === "indexing"
        ? "bg-amber-400 animate-pulse"
        : status === "queued"
          ? "bg-zinc-400"
          : status === "failed"
            ? "bg-red-400"
            : status === "skipped"
              ? "bg-orange-400"
              : "bg-yellow-400";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${statusStyle(status)}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      {statusLabel(status)}
    </span>
  );
}

export function FileTypeBadge({ type }: { type: FileType }) {
  return (
    <span
      className={`inline-flex items-center rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold ring-1 ring-inset ${fileTypeColor(type)}`}
    >
      {fileTypeLabel(type)}
    </span>
  );
}

export function TagChip({ tag }: { tag: Tag }) {
  const suggested = tag.source === "suggested";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] ring-1 ring-inset ${
        suggested
          ? "bg-violet-500/10 text-violet-400 ring-violet-500/30"
          : "bg-zinc-500/10 text-zinc-400 ring-zinc-600/40"
      }`}
    >
      #{tag.name}
      {suggested && (
        <span className="text-[9px] uppercase tracking-wide text-violet-500/80">sugg</span>
      )}
    </span>
  );
}

export function ProgressBar({ value, className = "" }: { value: number; className?: string }) {
  return (
    <div className={`h-1 w-full overflow-hidden rounded-full bg-zinc-800 ${className}`}>
      <div
        className="h-full rounded-full bg-gradient-to-r from-violet-500 to-indigo-400 transition-[width] duration-500"
        style={{ width: `${value}%` }}
      />
    </div>
  );
}