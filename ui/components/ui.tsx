import type { FileType, IndexStatus, Tag } from "@/lib/types";
import { cn } from "@/lib/cn";
import { Badge } from "@/components/ui/badge";
import { CheckIcon, XIcon } from "@/components/icons";

export function resolveTags(ids: string[], all: Tag[]): Tag[] {
  const byId = new Map(all.map((t) => [t.id, t]));
  return ids
    .map((id) => byId.get(id))
    .filter((t): t is Tag => Boolean(t));
}

export function fileTypeLabel(type: FileType): string {
  return type === "code" ? "code" : type === "web" ? "web" : type.toUpperCase();
}

type Hue = "sky" | "rose" | "blue" | "emerald" | "violet" | "amber";

const hueRing: Record<Hue, string> = {
  sky: "bg-sky-500/10 text-sky-700 dark:text-sky-300 ring-sky-500/25",
  rose: "bg-rose-500/10 text-rose-700 dark:text-rose-300 ring-rose-500/25",
  blue: "bg-blue-500/10 text-blue-700 dark:text-blue-300 ring-blue-500/25",
  emerald:
    "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 ring-emerald-500/25",
  violet:
    "bg-accent-soft text-accent ring-accent/25",
  amber:
    "bg-amber-500/10 text-amber-700 dark:text-amber-300 ring-amber-500/25",
};

export function fileTypeHue(type: FileType): Hue {
  switch (type) {
    case "md":
      return "sky";
    case "pdf":
      return "rose";
    case "docx":
      return "blue";
    case "code":
      return "emerald";
    case "web":
      return "violet";
    case "image":
      return "amber";
  }
}

export function statusLabel(status: IndexStatus): string {
  switch (status) {
    case "indexed":
      return "indexed";
    case "indexing":
      return "indexing";
    case "queued":
      return "queued";
    case "failed":
      return "failed";
    case "skipped":
      return "skipped";
    case "stale":
      return "stale";
  }
}

const statusTone: Record<IndexStatus, { glyph: string; cls: string }> = {
  indexed: { glyph: "●", cls: "text-emerald-600 bg-emerald-500/[0.08] dark:text-emerald-300" },
  indexing: { glyph: "◐", cls: "text-amber-600 bg-amber-500/[0.08] dark:text-amber-300" },
  queued: { glyph: "○", cls: "text-faint bg-surface-2" },
  failed: { glyph: "✕", cls: "text-red-600 bg-red-500/[0.08] dark:text-red-300" },
  skipped: { glyph: "◌", cls: "text-orange-600 bg-orange-500/[0.08] dark:text-orange-300" },
  stale: { glyph: "⚑", cls: "text-yellow-600 bg-yellow-500/[0.08] dark:text-yellow-300" },
};

export function StatusPill({ status }: { status: IndexStatus }) {
  const tone = statusTone[status];
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1 rounded px-1.5 py-px font-mono text-[10px]",
        tone.cls,
      )}
    >
      <span className={status === "indexing" ? "animate-pulse" : undefined}>
        {tone.glyph}
      </span>
      {statusLabel(status)}
    </span>
  );
}

export function FileTypeBadge({ type }: { type: FileType }) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center rounded px-1 py-px font-mono text-[9px] font-bold uppercase tracking-wide ring-1 ring-inset",
        hueRing[fileTypeHue(type)],
      )}
    >
      {fileTypeLabel(type)}
    </span>
  );
}

export function TagChip({ tag }: { tag: Tag }) {
  return (
    <Badge className="py-0.5">#{tag.name}</Badge>
  );
}

export function SuggestionChip({
  name,
  title,
  onAccept,
  onDismiss,
}: {
  name: string;
  title?: string;
  onAccept: () => void;
  onDismiss: () => void;
}) {
  return (
    <span
      className="inline-flex items-center gap-1 rounded border border-dashed border-accent/40 bg-accent-soft px-1.5 py-px font-mono text-[10px] text-accent"
      title={title}
    >
      #{name}
      <button
        onClick={onAccept}
        aria-label={`Accept tag ${name}`}
        className="grid h-4 w-4 place-items-center rounded-sm text-accent/80 transition-colors hover:bg-accent/15 hover:text-emerald-600 dark:hover:text-emerald-300"
      >
        <CheckIcon className="h-3 w-3" />
      </button>
      <button
        onClick={onDismiss}
        aria-label={`Dismiss tag ${name}`}
        className="grid h-4 w-4 place-items-center rounded-sm text-accent/80 transition-colors hover:bg-red-500/15 hover:text-red-600 dark:hover:text-red-300"
      >
        <XIcon className="h-3 w-3" />
      </button>
    </span>
  );
}

export function ProgressBar({ value, className = "" }: { value: number; className?: string }) {
  return (
    <div className={cn("h-[3px] w-full overflow-hidden rounded-full bg-border", className)}>
      <div
        className="h-full rounded-full bg-gradient-to-r from-accent to-accent-strong transition-[width] duration-500"
        style={{ width: `${value}%` }}
      />
    </div>
  );
}

export function EmptyState({
  title,
  hint,
  mono = false,
  className = "",
}: {
  title: string;
  hint?: string;
  mono?: boolean;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "rounded-xl border border-dashed border-border px-6 py-8 text-center",
        className,
      )}
    >
      {mono && (
        <div className="mb-1 font-mono text-[11px] text-faint">//</div>
      )}
      <p className={cn("text-muted", mono && "font-mono text-xs")}>{title}</p>
      {hint && <p className="mt-1 text-xs text-faint">{hint}</p>}
    </div>
  );
}
