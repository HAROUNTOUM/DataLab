import type { Telemetry } from "@/lib/types";

/** Counts only, never contents. Bounded to what the server accepts. */
export type Counters = {
  keystrokes: number;
  pastes: number;
  trusted: number;
  pointerMoves: number;
  firstKeyAt: number | null;
  lastKeyAt: number | null;
};

export const emptyCounters = (): Counters => ({ keystrokes: 0, pastes: 0, trusted: 0, pointerMoves: 0, firstKeyAt: null, lastKeyAt: null });

const clamp = (value: number, max: number): number => Math.max(0, Math.min(max, Math.round(value)));

export function buildTelemetry(c: Counters, chars: number, webdriver: boolean): Telemetry {
  const typing = c.firstKeyAt !== null && c.lastKeyAt !== null ? c.lastKeyAt - c.firstKeyAt : 0;
  return {
    keystrokes: clamp(c.keystrokes, 5000),
    chars: clamp(chars, 5000),
    pastes: clamp(c.pastes, 200),
    typing_ms: clamp(typing, 3_600_000),
    webdriver,
    trusted_events: clamp(c.trusted, 100000),
    pointer_moves: clamp(c.pointerMoves, 1_000_000),
  };
}
