"use client";

import type { View } from "@/lib/types";
import { fetchFiles, fetchFolders, getSettings } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import {
  FolderIcon,
  GearIcon,
  InfoIcon,
  SearchIcon,
  SparklesIcon,
  VaultIcon,
} from "@/components/icons";
import { cn } from "@/lib/cn";

const navItems: { id: View; label: string; icon: typeof SearchIcon }[] = [
  { id: "ask", label: "Ask your vault", icon: SparklesIcon },
  { id: "search", label: "Search", icon: SearchIcon },
  { id: "vault", label: "Vault", icon: VaultIcon },
  { id: "folders", label: "Folders", icon: FolderIcon },
  { id: "settings", label: "Settings", icon: GearIcon },
  { id: "about", label: "About", icon: InfoIcon },
];

export function Sidebar({
  view,
  onNavigate,
}: {
  view: View;
  onNavigate: (v: View) => void;
}) {
  const files = useApi(fetchFiles);
  const folders = useApi(fetchFolders);
  const settings = useApi(getSettings);

  const chunkTotal = files.data?.reduce((n, f) => n + f.chunks, 0) ?? 0;

  return (
    <aside className="flex w-56 shrink-0 flex-col border-r border-border bg-surface">
      <div className="flex items-center gap-2.5 px-4 pb-6 pt-6">
        <div className="grid h-7 w-7 place-items-center rounded-lg bg-gradient-to-br from-accent to-accent-strong text-[11px] font-black text-accent-fg shadow-sm">
          M
        </div>
        <div className="leading-tight">
          <div className="text-[13px] font-semibold tracking-wide text-foreground">
            MEMORYOS
          </div>
        </div>
      </div>

      <nav className="flex-1 space-y-0.5 px-2.5">
        {navItems.map((item) => {
          const active = item.id === view;
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              onClick={() => onNavigate(item.id)}
              className={cn(
                "flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors",
                active
                  ? "bg-surface-2 text-accent ring-1 ring-inset ring-border-strong"
                  : "text-muted hover:bg-surface-2/60 hover:text-foreground",
              )}
            >
              <Icon className="h-3.5 w-3.5" />
              {item.label}
            </button>
          );
        })}
      </nav>

      <div className="border-t border-border px-4 py-4">
        <div className="flex items-center gap-2 font-mono text-[10px] text-faint">
          <span className="relative flex h-1.5 w-1.5">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60" />
            <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-400" />
          </span>
          local search · offline
        </div>
        <div className="mt-1 flex items-center gap-2 font-mono text-[10px] text-faint">
          <span
            className={cn(
              "h-1.5 w-1.5 rounded-full",
              settings.data === null
                ? "bg-faint"
                : settings.data.generationReady
                  ? "bg-accent"
                  : "bg-faint",
            )}
          />
          {settings.data === null
            ? "generation …"
            : settings.data.generationReady
              ? `generation · ${settings.data.provider}`
              : "generation · no key"}
        </div>
        <div className="mt-3 grid grid-cols-3 gap-1.5 text-center font-mono">
          <div className="rounded-lg bg-surface-2 px-1 py-1.5 ring-1 ring-inset ring-border">
            <div className="text-xs font-semibold text-foreground">
              {files.data?.length ?? "…"}
            </div>
            <div className="text-[9px] uppercase tracking-wide text-faint">files</div>
          </div>
          <div className="rounded-lg bg-surface-2 px-1 py-1.5 ring-1 ring-inset ring-border">
            <div className="text-xs font-semibold text-foreground">
              {chunkTotal.toLocaleString()}
            </div>
            <div className="text-[9px] uppercase tracking-wide text-faint">chunks</div>
          </div>
          <div className="rounded-lg bg-surface-2 px-1 py-1.5 ring-1 ring-inset ring-border">
            <div className="text-xs font-semibold text-foreground">
              {folders.data?.length ?? "…"}
            </div>
            <div className="text-[9px] uppercase tracking-wide text-faint">folders</div>
          </div>
        </div>
      </div>
    </aside>
  );
}