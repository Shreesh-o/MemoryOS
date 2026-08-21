"use client";

import { useState } from "react";
import type { ChatTurn, Citation, View } from "@/lib/types";
import { getSettings, sendChat } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { CitationCard } from "@/components/CitationCard";
import { AlertIcon, KeyIcon, PaperPlaneIcon, SparklesIcon } from "@/components/icons";

function renderInline(text: string) {
  const parts = text.split("**");
  return parts.map((part, i) =>
    i % 2 === 1 ? (
      <strong key={i} className="font-semibold text-zinc-100">
        {part}
      </strong>
    ) : (
      <span key={i}>{part}</span>
    ),
  );
}

const suggestions = [
  "What chunking strategy did I settle on?",
  "Hybrid retrieval setup",
  "Confidence gate behavior",
];

export function AskView({
  onOpenSource,
  onNavigate,
}: {
  onOpenSource: (citation: Citation) => void;
  onNavigate: (v: View) => void;
}) {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);
  const settings = useApi(getSettings);

  async function send(text?: string) {
    const question = (text ?? input).trim();
    if (!question || thinking) return;
    setInput("");
    setTurns((prev) => [...prev, { role: "user", text: question }]);
    setThinking(true);
    try {
      const res = await sendChat(question);
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.answer,
          citations: res.citations,
          gateRejected: res.gateRejected,
          suggestedQueries: res.suggestedQueries,
          needsApiKey: res.needsApiKey,
        },
      ]);
    } catch (err) {
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          text:
            err instanceof Error
              ? `Request failed: ${err.message}`
              : "Request failed.",
          gateRejected: true,
        },
      ]);
    } finally {
      setThinking(false);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <header className="border-b border-zinc-800/80 px-8 py-5">
        <div className="flex items-center gap-2 text-xs font-medium text-violet-400">
          <SparklesIcon className="h-3.5 w-3.5" />
          Grounded Q&A
        </div>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-zinc-100">
          Ask your vault
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          Answers are built from your own chunks and cited back to the source.
        </p>
      </header>

      <div className="flex-1 space-y-6 overflow-y-auto px-8 py-6">
        {turns.length === 0 && !thinking && (
          <div className="flex h-full flex-col items-center justify-center gap-6 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-500 to-indigo-600 text-white shadow-lg shadow-indigo-900/40">
              <SparklesIcon className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-zinc-100">
                Ask anything about your files
              </h2>
              <p className="mx-auto mt-1 max-w-sm text-sm text-zinc-500">
                Every answer is retrieved from your vault and cited back to the
                exact source chunk.
              </p>
            </div>
            <div className="flex flex-wrap items-center justify-center gap-2">
              {suggestions.map((s) => (
                <button
                  key={s}
                  onClick={() => send(s)}
                  className="rounded-full border border-zinc-700 bg-zinc-800/60 px-3.5 py-1.5 text-xs text-zinc-300 transition-colors hover:border-violet-500/40 hover:text-violet-300"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {turns.map((turn, i) =>
          turn.role === "user" ? (
            <div key={i} className="flex justify-end">
              <div className="max-w-[70%] rounded-2xl rounded-br-md bg-violet-600/90 px-4 py-2.5 text-sm leading-relaxed text-white shadow-lg shadow-violet-900/20">
                {turn.text}
              </div>
            </div>
          ) : turn.gateRejected ? (
            <div key={i} className="max-w-[85%]">
              <div className="rounded-2xl rounded-bl-md border border-amber-500/30 bg-amber-500/5 p-4">
                <div className="flex items-start gap-3">
                  <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-amber-500/15 text-amber-400">
                    <AlertIcon className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-xs font-semibold uppercase tracking-wide text-amber-400">
                      Confidence gate
                    </div>
                    <p className="mt-1.5 text-sm leading-relaxed text-zinc-300">
                      {turn.text}
                    </p>
                    {turn.suggestedQueries &&
                      turn.suggestedQueries.length > 0 && (
                        <div className="mt-3 flex flex-wrap gap-2">
                          {turn.suggestedQueries.map((q) => (
                            <button
                              key={q}
                              onClick={() => send(q)}
                              className="rounded-full border border-zinc-700 bg-zinc-800/60 px-3 py-1 text-xs text-zinc-300 transition-colors hover:border-violet-500/40 hover:text-violet-300"
                            >
                              {q}
                            </button>
                          ))}
                        </div>
                      )}
                  </div>
                </div>
              </div>
            </div>
          ) : turn.needsApiKey ? (
            <div key={i} className="max-w-[85%]">
              <div className="rounded-2xl rounded-bl-md border border-sky-500/30 bg-sky-500/5 p-4">
                <div className="flex items-start gap-3">
                  <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400">
                    <KeyIcon className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="text-xs font-semibold uppercase tracking-wide text-sky-400">
                      API key required
                    </div>
                    <p className="mt-1.5 text-sm leading-relaxed text-zinc-300">
                      Retrieval found {turn.citations?.length ?? 0} source
                      {turn.citations?.length === 1 ? "" : "s"} below — all
                      offline. Generated answers need a cloud API key.
                    </p>
                    <button
                      onClick={() => onNavigate("settings")}
                      className="mt-3 rounded-full bg-sky-600 px-3.5 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-sky-500"
                    >
                      Add API key in Settings
                    </button>
                  </div>
                </div>
                {turn.citations && turn.citations.length > 0 && (
                  <div className="mt-4">
                    <div className="mb-2 flex items-center gap-2 text-[11px] font-medium uppercase tracking-wide text-zinc-500">
                      Retrieved sources
                      <span className="rounded-full bg-zinc-800 px-1.5 py-px text-[10px] text-zinc-400">
                        {turn.citations.length}
                      </span>
                    </div>
                    <div className="grid gap-2">
                      {turn.citations.map((c, j) => (
                        <CitationCard
                          key={j}
                          citation={c}
                          index={j + 1}
                          onOpen={onOpenSource}
                        />
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div key={i} className="max-w-[85%]">
              <div className="rounded-2xl rounded-bl-md border border-zinc-800 bg-zinc-900/60 p-4">
                <div className="mb-3 flex items-center gap-1.5 text-[11px] font-medium text-zinc-500">
                  <SparklesIcon className="h-3.5 w-3.5 text-violet-400" />
                  MemoryOS
                </div>
                <p className="text-sm leading-relaxed text-zinc-200">
                  {renderInline(turn.text)}
                </p>
                {turn.citations && turn.citations.length > 0 && (
                  <div className="mt-4">
                    <div className="mb-2 flex items-center gap-2 text-[11px] font-medium uppercase tracking-wide text-zinc-500">
                      Sources
                      <span className="rounded-full bg-zinc-800 px-1.5 py-px text-[10px] text-zinc-400">
                        {turn.citations.length}
                      </span>
                    </div>
                    <div className="grid gap-2">
                      {turn.citations.map((c, j) => (
                        <CitationCard
                          key={j}
                          citation={c}
                          index={j + 1}
                          onOpen={onOpenSource}
                        />
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ),
        )}

        {thinking && (
          <div className="flex items-center gap-2.5 pl-2 text-sm text-zinc-500">
            <span className="flex gap-1">
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-violet-400 [animation-delay:0ms]" />
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-violet-400 [animation-delay:120ms]" />
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-violet-400 [animation-delay:240ms]" />
            </span>
            Retrieving chunks and generating…
          </div>
        )}
      </div>

      <div className="border-t border-zinc-800/80 px-8 py-4">
        <div className="flex items-center gap-3 rounded-2xl border border-zinc-700/80 bg-zinc-900/70 p-2 pl-4 transition-colors focus-within:border-violet-500/50">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && send()}
            placeholder="Ask anything about your vault…"
            className="flex-1 bg-transparent text-sm text-zinc-100 placeholder:text-zinc-500 focus:outline-none"
          />
          <button
            onClick={() => send()}
            disabled={!input.trim() || thinking}
            className="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-600 text-white transition-colors hover:bg-violet-500 disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-600"
          >
            <PaperPlaneIcon className="h-4 w-4" />
          </button>
        </div>
        <p className="mt-2 text-center text-[11px] text-zinc-600">
          {settings.data?.generationReady
            ? `Retrieval runs locally · answers generated via ${settings.data.provider === "anthropic" ? "Claude" : settings.data.provider}`
            : "Retrieval runs locally · add an API key in Settings for generated answers"}
        </p>
      </div>
    </div>
  );
}