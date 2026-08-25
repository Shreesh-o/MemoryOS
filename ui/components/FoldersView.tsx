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
    <div className="flex h-full min-w-0 flex-1 flex-col">
      <header className="border-b border-border px-8 py-5">
        <h1 className="text-2xl font-semibold tracking-tight text-foreground">
          Connected folders
        </h1>
        <p className="mt-1 text-sm text-muted">
          Folders the worker watches and brings into your vault.
        </p>
        <div className="mt-4 flex max-w-lg items-center gap-3">
          <div className="flex flex-1 items-center gap-2 rounded-xl bg-surface p-3 ring-1 ring-inset ring-border">
            <span className="text-[11px] text-muted">total</span>
            <span className="font-mono text-sm font-semibold text-foreground">
              {totalFiles.toLocaleString()}
            </span>
            <span className="text-[11px] text-muted">files</span>
          </div>
          <div className="flex flex-1 items-center gap-2 rounded-xl bg-surface p-3 ring-1 ring-inset ring-border">
            <span className="text-[11px] text-muted">total</span>
            <span className="font-mono text-sm font-semibold text-foreground">
              {totalChunks.toLocaleString()}
            </span>
            <span className="text-[11px] text-muted">chunks</span>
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
          <div className="py-10 text-center text-sm text-muted">
            Loading connected folders…
          </div>
        )}

        {(folders.data ?? []).map((f) => (
          <div
            key={f.id}
            className="rounded-2xl border border-border bg-surface p-4"
          >
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-2 text-foreground ring-1 ring-inset ring-border-strong">
                <FolderIcon className="h-4.5 w-4.5" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="truncate font-mono text-sm font-medium text-foreground">
                    {f.path}
                  </span>
                  <StatusPill status={f.status} />
                </div>
                <div className="mt-0.5 text-[11px] text-muted">
                  {f.fileCount} files · {f.chunkCount.toLocaleString()} chunks ·
                  last indexed {f.lastIndexed}
                </div>
              </div>
              <span className="shrink-0 font-mono text-xs text-muted">
                {f.indexProgress}%
              </span>
            </div>
            <ProgressBar value={f.indexProgress} className="mt-3" />
          </div>
        ))}

        {adding ? (
          <div className="rounded-2xl border border-dashed border-border-strong bg-surface p-4">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-surface-2 text-foreground">
                <PlusIcon className="h-4.5 w-4.5" />
              </div>
              <input
                autoFocus
                value={path}
                onChange={(e) => setPath(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && void connect()}
                placeholder="~/Documents/Projects"
                className="flex-1 rounded-lg border border-border-strong bg-surface px-3 py-2 font-mono text-sm text-foreground placeholder:text-faint focus:border-accent/50 focus:outline-none"
              />
              <button
                onClick={() => void connect()}
                disabled={!path.trim() || connecting}
                className="rounded-lg bg-accent px-3 py-2 text-xs font-semibold text-accent-fg transition-colors hover:bg-accent-strong disabled:bg-surface-2 disabled:text-faint"
              >
                {connecting ? "Connecting…" : "Connect"}
              </button>
              <button
                onClick={() => setAdding(false)}
                className="rounded-lg p-2 text-muted hover:text-foreground"
              >
                <XIcon className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-2 text-[11px] text-faint">
              The worker will scan this path and start ingesting on save.
            </p>
          </div>
        ) : (
          <button
            onClick={() => setAdding(true)}
            className="flex w-full items-center justify-center gap-2 rounded-2xl border border-dashed border-border-strong p-4 text-sm font-medium text-muted transition-colors hover:border-accent/40 hover:text-accent"
          >
            <PlusIcon className="h-4 w-4" />
            Connect another folder
          </button>
        )}
      </div>
    </div>
  );
}