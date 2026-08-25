"use client";

import { useState } from "react";
import type { Citation, View } from "@/lib/types";
import { AboutView } from "@/components/AboutView";
import { AskView } from "@/components/AskView";
import { FoldersView } from "@/components/FoldersView";
import { SearchView } from "@/components/SearchView";
import { SettingsView } from "@/components/SettingsView";
import { Sidebar } from "@/components/Sidebar";
import { SourceDrawer } from "@/components/SourceDrawer";
import { VaultView } from "@/components/VaultView";

export default function Home() {
  const [view, setView] = useState<View>("ask");
  const [source, setSource] = useState<Citation | null>(null);

  return (
    <div className="flex h-full w-full overflow-hidden bg-background text-foreground">
      <Sidebar view={view} onNavigate={setView} />
      <main className="flex min-w-0 flex-1">
        {view === "ask" && (
          <AskView onOpenSource={setSource} onNavigate={setView} />
        )}
        {view === "search" && <SearchView onOpenSource={setSource} />}
        {view === "vault" && <VaultView onOpenSource={setSource} />}
        {view === "folders" && <FoldersView />}
        {view === "settings" && <SettingsView />}
        {view === "about" && <AboutView />}
      </main>
      <SourceDrawer
        citation={source}
        onClose={() => setSource(null)}
        onOpenSource={setSource}
        onNavigate={setView}
      />
    </div>
  );
}