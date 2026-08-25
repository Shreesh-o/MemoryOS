"use client";

import { fetchDiagnostics } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui";
import {
  ExternalLinkIcon,
  RefreshIcon,
  VaultIcon,
} from "@/components/icons";

const GITHUB_URL = "https://github.com/Shreesh-o/MemoryOS";

function formatBytes(bytes: number): string {
  if (bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), 3);
  return `${(bytes / 1024 ** i).toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

function InfoCard({
  label,
  rows,
}: {
  label: string;
  rows: [string, React.ReactNode][];
}) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="mb-2.5 font-mono text-[10px] uppercase tracking-widest text-faint">
        {label}
      </div>
      <dl className="space-y-1.5 text-xs">
        {rows.map(([key, value]) => (
          <div key={key} className="flex items-baseline justify-between gap-4">
            <dt className="shrink-0 text-muted">{key}</dt>
            <dd className="min-w-0 truncate text-right font-mono text-foreground">
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export function AboutView() {
  const diagnostics = useApi(fetchDiagnostics);
  const d = diagnostics.data;

  return (
    <div className="flex h-full min-w-0 flex-1 flex-col">
      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-xl px-8 py-10">
          {/* identity */}
          <div className="flex flex-col items-center text-center">
            <div className="grid h-14 w-14 place-items-center rounded-xl bg-gradient-to-br from-accent to-accent-strong text-accent-fg shadow-lg shadow-black/20">
              <VaultIcon className="h-7 w-7" />
            </div>
            <h1 className="mt-4 text-xl font-semibold tracking-tight text-foreground">
              MemoryOS
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-muted">
              Turns scattered local files into a searchable, connected,
              AI-queryable personal knowledge base — hybrid retrieval over your
              own vault, with every answer cited back to the exact source
              chunk. Search runs entirely offline; generated answers opt into
              the cloud with your own key.
            </p>
            {d && (
              <div className="mt-2 font-mono text-[11px] text-faint">
                v{d.appVersion}
              </div>
            )}
          </div>

          {/* actions */}
          <div className="mt-6 flex flex-wrap items-center justify-center gap-2">
            <Button variant="secondary" size="sm">
              <a
                href={`${GITHUB_URL}`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5"
              >
                View on GitHub
                <ExternalLinkIcon className="h-3 w-3" />
              </a>
            </Button>
            <Button variant="secondary" size="sm">
              <a
                href={`${GITHUB_URL}/issues`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5"
              >
                Report an issue
                <ExternalLinkIcon className="h-3 w-3" />
              </a>
            </Button>
            <Button variant="secondary" size="sm">
              <a
                href={`${GITHUB_URL}/blob/main/docs/running.md`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5"
              >
                Documentation
                <ExternalLinkIcon className="h-3 w-3" />
              </a>
            </Button>
          </div>

          <div className="my-8 border-t border-border" />

          {/* diagnostics */}
          <div className="mb-3 flex items-center justify-between">
            <div className="font-mono text-[10px] uppercase tracking-widest text-faint">
              system &amp; index diagnostics
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => diagnostics.refresh()}
              disabled={diagnostics.loading}
            >
              <RefreshIcon
                className={`h-3 w-3 ${diagnostics.loading ? "animate-spin" : ""}`}
              />
              Refresh
            </Button>
          </div>

          {diagnostics.error && (
            <div className="rounded-lg border border-red-500/30 bg-red-500/5 p-3 text-xs text-red-300">
              {diagnostics.error}
            </div>
          )}

          {diagnostics.loading && !d && (
            <div className="py-8 text-center text-sm text-muted">
              Reading diagnostics…
            </div>
          )}

          {d && (
            <div className="grid gap-3 sm:grid-cols-2">
              <InfoCard
                label="vault"
                rows={[
                  ["files", d.vault.files.toLocaleString()],
                  ["indexed", d.vault.indexed.toLocaleString()],
                  ["skipped", d.vault.skipped.toLocaleString()],
                  ["failed", d.vault.failed.toLocaleString()],
                  ["chunks", d.vault.chunks.toLocaleString()],
                ]}
              />
              <InfoCard
                label="vector store"
                rows={[
                  [
                    "status",
                    d.vector.reachable ? (
                      <span className="text-emerald-600 dark:text-emerald-300">
                        reachable
                      </span>
                    ) : (
                      <span className="text-red-600 dark:text-red-300">
                        unreachable
                      </span>
                    ),
                  ],
                  ["collection", d.vector.collection || "—"],
                  ["points", d.vector.points.toLocaleString()],
                ]}
              />
              <InfoCard
                label="embedding"
                rows={[
                  ["backend", d.embedder.backend],
                  ["model", d.embedder.model.split("/").pop() ?? d.embedder.model],
                  ["cache", d.embedder.cacheDir],
                ]}
              />
              <InfoCard
                label="storage & llm"
                rows={[
                  ["sqlite size", formatBytes(d.storage.dbSizeBytes)],
                  ["provider", d.llm.provider],
                  [
                    "api key",
                    d.llm.configured ? (
                      <span className="text-emerald-600 dark:text-emerald-300">
                        configured
                      </span>
                    ) : (
                      <span className="text-faint">not configured</span>
                    ),
                  ],
                ]}
              />
            </div>
          )}

          {!diagnostics.loading && !diagnostics.error && !d && (
            <EmptyState title="Diagnostics unavailable." />
          )}

          <p className="mt-8 text-center text-[11px] leading-relaxed text-faint">
            Retrieval, linking, and tagging run offline on this machine. Only
            chat answers and summaries use the cloud provider configured in
            Settings.
          </p>
        </div>
      </div>
    </div>
  );
}