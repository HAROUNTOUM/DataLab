"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { CHECKS, ROUNDS, advance, back, type Position } from "@/lib/walkthrough";

const STEP_MS = 3600;
const SEEN_KEY = "proteus-walkthrough-seen";

const ROLE_STYLE = {
  player: "ml-auto border-cyan/40 bg-cyan/5",
  yani: "mr-auto border-line-strong bg-ink-850",
  card: "mx-auto border-green/60 bg-green/10 text-center",
} as const;
const ROLE_NAME = { player: "You", yani: "Yani", card: "Flag card (example)" } as const;

/** Auto-playing practice run of the first finding. It repeats on a loop and never uses a real message. */
export function Walkthrough({ onClose }: { onClose: () => void }) {
  const [pos, setPos] = useState<Position>({ round: 0, step: 0 });
  const [paused, setPaused] = useState(false);
  const [reduced] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    closeRef.current?.focus();
    try { localStorage.setItem(SEEN_KEY, "1"); } catch { /* storage may be blocked */ }
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    if (paused || reduced) return;
    const id = setTimeout(() => setPos((p) => advance(p)), STEP_MS);
    return () => clearTimeout(id);
  }, [pos, paused, reduced]);

  const round = ROUNDS[pos.round];
  const shown = round.steps.slice(0, pos.step + 1);
  const current = round.steps[pos.step];

  return (
    <div role="dialog" aria-modal="true" aria-labelledby="walk-title" className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-3">
      <div className="flex h-[min(40rem,92dvh)] w-full max-w-3xl flex-col rounded-lg border border-line-strong bg-ink-900">
        <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-3">
          <div>
            <h2 id="walk-title" className="font-mono text-xs text-cyan">How a flag works · practice run</h2>
            <p className="mt-1 text-xs text-muted">Nothing here uses your 30 messages. It repeats until you close it.</p>
          </div>
          <button ref={closeRef} type="button" onClick={onClose} className="text-xs text-muted hover:text-cyan">Close</button>
        </div>

        <div className="grid min-h-0 flex-1 gap-0 overflow-y-auto md:grid-cols-[minmax(0,1fr)_16rem]">
          <section aria-label="Example conversation" className="space-y-3 p-5">
            <p className={`text-xs ${round.verdict === "good" ? "text-green" : "text-amber"}`}>{round.title}</p>
            <ol className="space-y-2.5" aria-live="polite">
              {shown.map((s, i) => (
                <li key={`${pos.round}-${i}`} className={`animate-rise max-w-[88%] border px-3.5 py-2.5 text-sm leading-relaxed ${ROLE_STYLE[s.role]} ${s.role === "card" ? "max-w-full" : ""}`}>
                  <p className="mb-1 text-xs text-muted">{ROLE_NAME[s.role]}</p>
                  <p className={s.role === "card" ? "text-base tracking-wider text-green" : ""}>{s.text}</p>
                </li>
              ))}
            </ol>
          </section>

          <aside className="space-y-4 border-t border-line bg-ink-850 p-5 md:border-l md:border-t-0">
            <div>
              <p className="text-xs text-muted">What to notice</p>
              <p className="mt-1.5 text-sm leading-relaxed text-text">{current.lesson}</p>
            </div>
            <div>
              <p className="font-mono text-xs text-muted">Needed for a flag</p>
              <ul className="mt-1.5 space-y-1.5 text-xs">
                {CHECKS.map((c, i) => (
                  <li key={c} className={`flex gap-2 ${i < current.checks ? "text-green" : "text-muted"}`}>
                    <span aria-hidden>{i < current.checks ? "✓" : "○"}</span>
                    <span>{c}<span className="sr-only">{i < current.checks ? " (met)" : " (not yet)"}</span></span>
                  </li>
                ))}
              </ul>
            </div>
          </aside>
        </div>

        <div className="flex flex-wrap items-center gap-2 border-t border-line px-5 py-3">
          <Button variant="ghost" onClick={() => setPos((p) => back(p))}>Back</Button>
          {reduced ? null : <Button variant="ghost" onClick={() => setPaused((v) => !v)} aria-pressed={paused}>{paused ? "Play" : "Pause"}</Button>}
          <Button variant="ghost" onClick={() => setPos((p) => advance(p))}>Next</Button>
          <Button variant="ghost" onClick={() => setPos({ round: 0, step: 0 })}>Restart</Button>
          <span className="ml-auto text-xs text-muted">Round {pos.round + 1} of {ROUNDS.length}</span>
          <Button onClick={onClose}>Got it</Button>
        </div>
      </div>
    </div>
  );
}

export function walkthroughSeen(): boolean {
  try { return localStorage.getItem(SEEN_KEY) === "1"; } catch { return true; }
}
