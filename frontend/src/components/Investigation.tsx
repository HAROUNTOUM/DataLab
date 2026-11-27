"use client";

import { useState } from "react";
import { useLevels, useProgress, useSession } from "@/lib/queries";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { EvidencePanel } from "@/components/evidence/EvidencePanel";
import { FlagForm } from "@/components/flags/FlagForm";
import { LevelTracker } from "@/components/levels/LevelTracker";

const MOBILE_VIEWS = ["Chat", "Cases", "Evidence"] as const;
type MobileView = (typeof MOBILE_VIEWS)[number];

export function Investigation() {
  const session = useSession();
  const sessionId = session.data?.id;
  const progress = useProgress(!!sessionId);
  const levels = useLevels(!!sessionId);
  const [view, setView] = useState<MobileView>("Chat");

  const currentLevel = progress.data?.current_level ?? session.data?.current_level;
  const level = levels.data?.find((l) => l.sequence_number === currentLevel);
  const show = (name: MobileView) => (view === name ? "flex" : "hidden lg:flex");

  if (session.isError) {
    return (
      <p role="alert" className="m-6 border-l-2 border-l-red bg-red/[0.07] p-4 text-sm">
        Could not open your investigation: {session.error.message}
      </p>
    );
  }

  return (
    <div className="mx-auto flex h-full max-w-[1500px] flex-col gap-3 p-3 lg:p-4">
      <div role="tablist" aria-label="Workspace panels" className="grid grid-cols-3 border border-line lg:hidden">
        {MOBILE_VIEWS.map((name) => (
          <button
            key={name}
            role="tab"
            aria-selected={view === name}
            onClick={() => setView(name)}
            className={`py-2 font-mono text-[11px] uppercase tracking-[0.18em] ${view === name ? "bg-cyan/10 text-cyan" : "text-muted"}`}
          >
            {name}
          </button>
        ))}
      </div>

      <div className="grid min-h-0 flex-1 gap-3 lg:grid-cols-[17.5rem_minmax(0,1fr)_21rem] lg:gap-4">
        <div className={`${show("Cases")} min-h-0 flex-col`}>
          <LevelTracker levels={levels.data} currentLevel={currentLevel} />
        </div>
        <div className={`${show("Chat")} min-h-0 flex-col`}>
          <ChatPanel sessionId={sessionId} />
        </div>
        <div className={`${show("Evidence")} min-h-0 flex-col gap-3 lg:gap-4`}>
          <div className="min-h-0 flex-1">
            <EvidencePanel level={level} enabled={!!sessionId} />
          </div>
          <FlagForm sessionId={sessionId} level={currentLevel} />
        </div>
      </div>
    </div>
  );
}
