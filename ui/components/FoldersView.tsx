"use client";

import { useState } from "react";
import { createFolder, fetchFolders } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { ProgressBar, StatusPill } from "@/components/ui";
import { FolderIcon, PlusIcon, RefreshIcon, XIcon } from "@/components/icons";

export function FoldersView() {
  const folders = useApi(fetchFolders);
  const [path, setPath] = useState("");
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [connecting, setConnecting] = useState(false);

  const totalFiles = (folders.data ?? []).reduce((n, f) => n + f.fileCount, 0);
  const totalChunks = (folders.data ?? []).reduce((n, f) => n + f.chunkCount, 0);
  const busy = (folders.data ?? []).some((f) => f.status === "indexing");

  async function connect() {
    const p = path.trim();
    if (!p || connecting) return;
    setError(null);
    setConnecting(true);
    try {
      const created = await createFolder(p);
      setPath("");
      setAdding(false);
      folders.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect folder");
    } finally {
      setConnecting(false);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <header className="border-b border-zinc-800/80 px-8 py-5">
        <h1 className="text-2xl font-semibold tracking-tight text-zinc-100">
          Connected folders
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          Folders the worker watches and brings into your vault.
        </p>
        <div className="mt-4 flex max-w-lg items-center gap-3">
          <div className="flex flex-1 items-center gap-2 rounded-xl bg-zinc-900/70 p-3 ring-1 ring-inset ring-zinc-800">
            <span className="text-[11px] text-zinc-500">total</span>
            <span className="font-mono text-sm font-semibold text-zinc-100">
              {totalFiles.toLocaleString()}
            </span>
            <span className="text-[11px] text-zinc-500">files</span>
          </div>
          <div className="flex flex-1 items-center gap-2 rounded-xl bg-zinc-900/70 p-3 ring-1 ring-inset ring-zinc-800">
            <span className="text-[11px] text-zinc-500">total</span>
            <span className="font-mono text-sm font-semibold text-zinc-100">
              {totalChunks.toLocaleString()}
            </span>
            <span className="text-[11px] text-zinc-500">chunks</span>
          </div>
          {busy && (
            <div className="flex flex-1 items-center gap-2 rounded-xl bg-amber-500/10 p-3 text-amber-400 ring-1 ring-inset ring-amber-500/30">
              <RefreshIcon className="h-4 w-4 animate-spin" />
              <span className="text-[11px]">indexing…</span>
            </div>
          )}
        </div>
      </header>

      <div className="flex-1 space-y-3 overflow-y-auto px-8 py-5">
        {error && (
          <div className="rounded-2xl border border-red-500/30 bg-red-500/5 p-3 text-sm text-red-300">
            {error}
          </div>
        )}

        {folders.error && (
          <div className="rounded-2xl border border-red-500/30 bg-red-500/5 p-4 text-sm text-red-300">
            {folders.error}
          </div>
        )}

        {folders.loading && !folders.data && (
          <div className="py-10 text-center text-sm text-zinc-500">
            Loading connected folders…
          </div>
        )}

        {(folders.data ?? []).map((f) => (
          <div
            key={f.id}
            className="rounded-2xl border border-zinc-800 bg-zinc-900/50 p-4"
          >
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-zinc-800 text-zinc-300 ring-1 ring-inset ring-zinc-700/60">
                <FolderIcon className="h-4.5 w-4.5" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="truncate font-mono text-sm font-medium text-zinc-100">
                    {f.path}
                  </span>
                  <StatusPill status={f.status} />
                </div>
                <div className="mt-0.5 text-[11px] text-zinc-500">
                  {f.fileCount} files · {f.chunkCount.toLocaleString()} chunks ·
                  last indexed {f.lastIndexed}
                </div>
              </div>
              <span className="shrink-0 font-mono text-xs text-zinc-400">
                {f.indexProgress}%
              </span>
            </div>
            <ProgressBar value={f.indexProgress} className="mt-3" />
          </div>
        ))}

        {adding ? (
          <div className="rounded-2xl border border-dashed border-zinc-700 bg-zinc-900/40 p-4">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-zinc-800 text-zinc-300">
                <PlusIcon className="h-4.5 w-4.5" />
              </div>
              <input
                autoFocus
                value={path}
                onChange={(e) => setPath(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && void connect()}
                placeholder="~/Documents/Projects"
                className="flex-1 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 font-mono text-sm text-zinc-100 placeholder:text-zinc-600 focus:border-violet-500/50 focus:outline-none"
              />
              <button
                onClick={() => void connect()}
                disabled={!path.trim() || connecting}
                className="rounded-lg bg-violet-600 px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-violet-500 disabled:bg-zinc-800 disabled:text-zinc-600"
              >
                {connecting ? "Connecting…" : "Connect"}
              </button>
              <button
                onClick={() => setAdding(false)}
                className="rounded-lg p-2 text-zinc-500 hover:text-zinc-300"
              >
                <XIcon className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-2 text-[11px] text-zinc-600">
              The worker will scan this path and start ingesting on save.
            </p>
          </div>
        ) : (
          <button
            onClick={() => setAdding(true)}
            className="flex w-full items-center justify-center gap-2 rounded-2xl border border-dashed border-zinc-700 p-4 text-sm font-medium text-zinc-400 transition-colors hover:border-violet-500/40 hover:text-violet-300"
          >
            <PlusIcon className="h-4 w-4" />
            Connect another folder
          </button>
        )}
      </div>
    </div>
  );
}