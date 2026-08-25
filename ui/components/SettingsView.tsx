"use client";

import { useState } from "react";
import type { SettingsInfo } from "@/lib/types";
import { clearApiKey, getSettings, saveSettings } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { AlertIcon, CheckIcon, KeyIcon } from "@/components/icons";

const providers = [
  { id: "anthropic", label: "Claude (Anthropic)", available: true },
  { id: "openai", label: "OpenAI", available: false },
  { id: "gemini", label: "Gemini", available: false },
];

export function SettingsView() {
  const settings = useApi(getSettings);
  const [provider, setProvider] = useState("anthropic");
  const [keyDraft, setKeyDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const info: SettingsInfo | null = settings.data ?? null;

  async function submit() {
    const key = keyDraft.trim();
    if (!key || busy) return;
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      await saveSettings(provider, key);
      setKeyDraft("");
      setSaved(true);
      settings.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Saving the key failed");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (busy) return;
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      await clearApiKey();
      settings.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Removing the key failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex h-full min-w-0 flex-1 flex-col">
      <header className="border-b border-border px-8 py-5">
        <h1 className="text-2xl font-semibold tracking-tight text-foreground">
          Settings
        </h1>
        <p className="mt-1 text-sm text-muted">
          Search, linking, and tagging run entirely on this machine. Only
          generated answers and summaries use the cloud.
        </p>
      </header>

      <div className="flex-1 overflow-y-auto px-8 py-6">
        <div className="max-w-xl space-y-5">
          <div
            className={`flex items-center gap-2.5 rounded-xl border px-4 py-3 text-sm ${
              info?.generationReady
                ? "border-emerald-500/30 bg-emerald-500/5 text-emerald-300"
                : "border-border bg-surface text-muted"
            }`}
          >
            <KeyIcon className="h-4 w-4 shrink-0" />
            {info === null
              ? "Checking generation status…"
              : info.generationReady
                ? `Generation enabled — ${info.provider} key ${info.maskedKey} stored locally.`
                : "Generation disabled — no API key stored. Search still works fully offline."}
          </div>

          <section className="rounded-2xl border border-border bg-surface p-5">
            <h2 className="text-sm font-semibold text-foreground">
              Cloud provider
            </h2>
            <p className="mt-1 text-xs text-muted">
              Your key is stored only in a local settings file on this machine
              (data/settings.json, permission 0600). It is sent nowhere except
              the provider&apos;s API, and is never logged or returned by the
              app server.
            </p>

            <div className="mt-4 space-y-2">
              {providers.map((p) => (
                <label
                  key={p.id}
                  className={`flex items-center gap-3 rounded-xl border px-3.5 py-2.5 text-sm transition-colors ${
                    provider === p.id
                      ? "border-accent/50 bg-accent-soft text-foreground"
                      : "border-border text-muted"
                  } ${p.available ? "cursor-pointer hover:border-border-strong" : "cursor-not-allowed opacity-50"}`}
                >
                  <input
                    type="radio"
                    name="provider"
                    checked={provider === p.id}
                    disabled={!p.available}
                    onChange={() => setProvider(p.id)}
                    className="accent-accent"
                  />
                  <span className="flex-1">{p.label}</span>
                  {!p.available && (
                    <span className="text-[10px] uppercase tracking-wide text-faint">
                      coming soon
                    </span>
                  )}
                </label>
              ))}
            </div>

            <div className="mt-4">
              <label className="mb-1.5 block text-[11px] font-medium uppercase tracking-wide text-muted">
                API key
              </label>
              <div className="flex items-center gap-2">
                <input
                  type="password"
                  value={keyDraft}
                  onChange={(e) => setKeyDraft(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && submit()}
                  placeholder={
                    info?.hasApiKey ? `Stored: ${info.maskedKey}` : "sk-ant-…"
                  }
                  className="flex-1 rounded-xl border border-border-strong bg-surface px-3.5 py-2.5 text-sm text-foreground placeholder:text-faint focus:border-accent/50 focus:outline-none"
                />
                <button
                  onClick={submit}
                  disabled={!keyDraft.trim() || busy}
                  className="rounded-xl bg-accent px-4 py-2.5 text-sm font-semibold text-accent-fg transition-colors hover:bg-accent-strong disabled:cursor-not-allowed disabled:bg-surface-2 disabled:text-faint"
                >
                  {busy ? "Saving…" : "Save key"}
                </button>
              </div>
              {info?.hasApiKey && (
                <button
                  onClick={remove}
                  disabled={busy}
                  className="mt-2 text-xs text-muted underline-offset-2 transition-colors hover:text-red-300 hover:underline"
                >
                  Remove stored key
                </button>
              )}
            </div>

            {saved && (
              <div className="mt-3 flex items-center gap-1.5 text-xs text-emerald-300">
                <CheckIcon className="h-3.5 w-3.5" />
                Key saved — generation is now enabled.
              </div>
            )}
            {error && (
              <div className="mt-3 flex items-start gap-1.5 text-xs text-red-300">
                <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                {error}
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-border bg-surface p-5 text-xs leading-relaxed text-muted">
            <h2 className="mb-1.5 text-sm font-semibold text-foreground">
              What runs where
            </h2>
            <p>
              <span className="text-foreground">Offline, always:</span> file
              reading, OCR, keyword + semantic search, file linking, and tag
              suggestions — no internet, no key.
            </p>
            <p className="mt-1.5">
              <span className="text-foreground">Cloud, key required:</span> chat
              answers and file summaries, sent only to{" "}
              {info?.provider ?? "the provider"} with your key.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}