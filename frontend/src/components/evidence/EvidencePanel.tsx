"use client";

import { useState } from "react";
import { useLeaderboard, useMemoryView } from "@/lib/queries";
import { Panel, Tag } from "@/components/ui/Panel";
import type { Level } from "@/lib/types";

const TABS = ["Mission", "Notes", "Ranking"] as const;
type TabName = (typeof TABS)[number];

export function EvidencePanel({ level, enabled }: { level: Level | undefined; enabled: boolean }) {
  const [tab, setTab] = useState<TabName>("Mission");

  return (
    <Panel id="evidence" title="Evidence" className="h-full">
      <div role="tablist" aria-label="Evidence views" className="flex border-b border-line">
        {TABS.map((name) => (
          <button
            key={name}
            role="tab"
            id={`tab-${name}`}
            aria-selected={tab === name}
            aria-controls={`tabpanel-${name}`}
            onClick={() => setTab(name)}
            className={`flex-1 border-b-2 px-3 py-2 font-mono text-[11px] uppercase tracking-[0.18em] transition-colors ${
              tab === name ? "border-cyan text-cyan" : "border-transparent text-muted hover:text-text"
            }`}
          >
            {name}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`tabpanel-${tab}`} aria-labelledby={`tab-${tab}`} className="scroll-thin min-h-0 flex-1 overflow-y-auto p-4">
        {tab === "Mission" ? <Mission level={level} /> : null}
        {tab === "Notes" ? <Notes enabled={enabled} /> : null}
        {tab === "Ranking" ? <Ranking enabled={enabled} /> : null}
      </div>
    </Panel>
  );
}

function Mission({ level }: { level: Level | undefined }) {
  if (!level) return <p className="text-sm text-muted">No active investigation.</p>;
  return (
    <div className="space-y-3">
      <p className="flex items-center gap-2">
        <Tag tone="cyan">Level {String(level.sequence_number).padStart(2, "0")}</Tag>
        <Tag>{level.difficulty}</Tag>
      </p>
      <h3 className="text-lg font-semibold leading-snug">{level.title}</h3>
      <p className="text-sm leading-relaxed text-text/90">{level.description}</p>
      <p className="border-t border-line pt-3 font-mono text-[11px] uppercase leading-relaxed tracking-[0.14em] text-muted">
        Worth {level.points} points · ask NEXUS for evidence, request up to three hints, then submit the flag.
      </p>
    </div>
  );
}

function Notes({ enabled }: { enabled: boolean }) {
  const memory = useMemoryView(enabled);
  const data = memory.data;
  if (memory.isLoading) return <p className="text-sm text-muted">Loading notes…</p>;
  if (!data || (data.investigations.length === 0 && !data.learning.strengths.length && !data.learning.concepts_to_reinforce.length)) {
    return <p className="text-sm leading-relaxed text-muted">Nothing logged yet. As you share hypotheses with NEXUS, your reasoning is recorded here. These are your notes, not verified facts.</p>;
  }
  return (
    <div className="space-y-5">
      {data.investigations.map((inv) => (
        <article key={inv.level} className="space-y-1.5 border-l-2 border-line-strong pl-3">
          <p className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.18em] text-muted">
            Level {inv.level} {inv.flag_captured ? <Tag tone="green">captured</Tag> : <Tag tone="amber">unverified</Tag>}
          </p>
          {inv.hypothesis ? <p className="text-sm">{inv.hypothesis}</p> : null}
          {inv.reasoning.map((r) => (
            <p key={r} className="text-xs text-muted">· {r}</p>
          ))}
          {inv.conclusion ? <p className="text-xs text-green">Concluded: {inv.conclusion}</p> : null}
        </article>
      ))}
      {data.learning.strengths.length ? (
        <p className="text-xs text-muted">
          <span className="font-mono uppercase tracking-[0.16em] text-green">Strong on </span>
          {data.learning.strengths.join(", ")}
        </p>
      ) : null}
      {data.learning.concepts_to_reinforce.length ? (
        <p className="text-xs text-muted">
          <span className="font-mono uppercase tracking-[0.16em] text-amber">Review </span>
          {data.learning.concepts_to_reinforce.join(", ")}
        </p>
      ) : null}
    </div>
  );
}

function Ranking({ enabled }: { enabled: boolean }) {
  const board = useLeaderboard(enabled);
  if (board.isLoading) return <p className="text-sm text-muted">Loading ranking…</p>;
  if (!board.data?.length) return <p className="text-sm text-muted">No investigators ranked yet.</p>;
  return (
    <ol className="space-y-1">
      {board.data.map((row) => (
        <li key={`${row.rank}-${row.display_name}`} className="flex items-baseline gap-3 border-b border-line/60 py-1.5 text-sm">
          <span className="w-6 font-mono text-xs text-muted tabular-nums">{String(row.rank).padStart(2, "0")}</span>
          <span className="flex-1 truncate">{row.display_name}</span>
          <span className="font-mono tabular-nums text-cyan">{row.total_score}</span>
        </li>
      ))}
    </ol>
  );
}
