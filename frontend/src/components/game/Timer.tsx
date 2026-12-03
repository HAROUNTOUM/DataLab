"use client";

import { useEffect, useState } from "react";
import type { PlayState } from "@/lib/types";

export function formatElapsed(total: number): string {
  const s = Math.max(0, Math.floor(total));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  const mm = String(m).padStart(2, "0");
  const ss = String(sec).padStart(2, "0");
  return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

/**
 * The team's clock, from its first message to its sixth flag (or the close). The server says how much time has passed;
 * this only counts up between updates, so changing the computer's clock changes nothing.
 */
export function Timer({ state }: { state: PlayState }) {
  const { timer_started: started, timer_running: running, elapsed_seconds: base } = state;
  const [now, setNow] = useState(() => Date.now());
  const [anchor, setAnchor] = useState(() => ({ base, at: Date.now() }));

  useEffect(() => {
    // Re-sync whenever the server sends a new value, then count up each second while the clock runs.
    const sync = setTimeout(() => {
      setAnchor({ base, at: Date.now() });
      setNow(Date.now());
    }, 0);
    const id = running ? setInterval(() => setNow(Date.now()), 1000) : undefined;
    return () => {
      clearTimeout(sync);
      if (id !== undefined) clearInterval(id);
    };
  }, [base, running]);

  const shown = running ? anchor.base + Math.max(0, (now - anchor.at) / 1000) : base;
  const label = !started ? "Starts at your first message" : running ? "Team time" : "Final time";
  return (
    <div className="flex items-center gap-2.5" role="timer" aria-label={`${label}: ${started ? formatElapsed(shown) : "not started"}`}>
      <span className="hidden text-xs text-muted sm:inline">{label}</span>
      <span className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 font-mono text-sm tabular-nums ${running ? "border-brand/60 bg-navy text-brand" : "border-line bg-ink-800 text-muted"}`}>
        <span className={`size-1.5 rounded-full ${running ? "animate-pulse-dot bg-brand" : "bg-line-strong"}`} aria-hidden />
        {started ? formatElapsed(shown) : "00:00"}
      </span>
    </div>
  );
}
