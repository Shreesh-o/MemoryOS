"use client";

import type { View } from "@/lib/types";
import { fetchFiles, fetchFolders, getSettings } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import {
  FolderIcon,
  GearIcon,
  SearchIcon,
  SparklesIcon,
  VaultIcon,
} from "@/components/icons";

const navItems: { id: View; label: string; icon: typeof SearchIcon }[] = [
  { id: "ask", label: "Ask your vault", icon: SparklesIcon },
  { id: "search", label: "Search", icon: SearchIcon },
  { id: "vault", label: "Vault", icon: VaultIcon },
  { id: "folders", label: "Folders", icon: FolderIcon },
  { id: "settings", label: "Settings", icon: GearIcon },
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

  const chunkTotal =
    files.data?.reduce((n, f) => n + f.chunks, 0) ?? 0;

  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-zinc-800/80 bg-zinc-900/40">
      <div className="flex items-center gap-2.5 px-5 pb-6 pt-6">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-violet-500 to-indigo-600 text-white shadow-lg shadow-indigo-900/40">
          <VaultIcon className="h-4.5 w-4.5" />
        </div>
        <div className="leading-tight">
          <div className="text-sm font-semibold tracking-tight text-zinc-100">
            MemoryOS
          </div>
          <div className="text-[11px] text-zinc-500">local knowledge os</div>
        </div>
      </div>

      <nav className="flex-1 space-y-1 px-3">
        {navItems.map((item) => {
          const active = item.id === view;
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              onClick={() => onNavigate(item.id)}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                active
                  ? "bg-zinc-800/80 text-zinc-50 shadow-sm"
                  : "text-zinc-400 hover:bg-zinc-800/40 hover:text-zinc-200"
              }`}
            >
              <Icon
                className={`h-4 w-4 ${active ? "text-violet-400" : "text-zinc-500"}`}
              />
              {item.label}
            </button>
          );
        })}
      </nav>

      <div className="border-t border-zinc-800/80 px-5 py-4">
        <div className="flex items-center gap-2 text-[11px] text-zinc-500">
          <span className="relative flex h-2 w-2">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-400" />
          </span>
          Search &amp; tagging · offline
        </div>
        <div className="mt-1.5 flex items-center gap-2 text-[11px] text-zinc-500">
          <span
            className={`h-2 w-2 rounded-full ${
              settings.data?.generationReady ? "bg-violet-400" : "bg-zinc-600"
            }`}
          />
          {settings.data === null
            ? "generation…"
            : settings.data.generationReady
              ? `Generation · ${settings.data.provider}`
              : "Generation · no API key"}
        </div>
        <div className="mt-3 grid grid-cols-3 gap-2 text-center">
          <div className="rounded-lg bg-zinc-800/50 px-1 py-1.5">
            <div className="text-sm font-semibold text-zinc-200">
              {files.data?.length ?? "…"}
            </div>
            <div className="text-[10px] text-zinc-500">files</div>
          </div>
          <div className="rounded-lg bg-zinc-800/50 px-1 py-1.5">
            <div className="text-sm font-semibold text-zinc-200">
              {chunkTotal.toLocaleString()}
            </div>
            <div className="text-[10px] text-zinc-500">chunks</div>
          </div>
          <div className="rounded-lg bg-zinc-800/50 px-1 py-1.5">
            <div className="text-sm font-semibold text-zinc-200">
              {folders.data?.length ?? "…"}
            </div>
            <div className="text-[10px] text-zinc-500">folders</div>
          </div>
        </div>
      </div>
    </aside>
  );
}