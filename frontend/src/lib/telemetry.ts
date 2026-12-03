import type { Telemetry } from "@/lib/types";

/** Counts only, never contents. Bounded to what the server accepts. */
export type Counters = {
  keystrokes: number;
  pastes: number; // paste attempts (the page blocks them)
  copies: number; // copy, cut and context-menu attempts on the conversation
  blurs: number; // times the tab lost focus since the last message
  trusted: number;
  pointerMoves: number;
  firstKeyAt: number | null;
  lastKeyAt: number | null;
};

export const emptyCounters = (): Counters => ({
  keystrokes: 0, pastes: 0, copies: 0, blurs: 0, trusted: 0, pointerMoves: 0, firstKeyAt: null, lastKeyAt: null,
});

/** One live set for the whole page: the composer reads it on send, the guards write to it. */
export const live: Counters = emptyCounters();

export function resetLive(): void {
  Object.assign(live, emptyCounters());
}

const clamp = (value: number, max: number): number => Math.max(0, Math.min(max, Math.round(value)));

export function buildTelemetry(c: Counters, chars: number, webdriver: boolean): Telemetry {
  const typing = c.firstKeyAt !== null && c.lastKeyAt !== null ? c.lastKeyAt - c.firstKeyAt : 0;
  return {
    keystrokes: clamp(c.keystrokes, 5000),
    chars: clamp(chars, 5000),
    pastes: clamp(c.pastes, 200),
    copies: clamp(c.copies, 200),
    blurs: clamp(c.blurs, 500),
    typing_ms: clamp(typing, 3_600_000),
    webdriver,
    trusted_events: clamp(c.trusted, 100000),
    pointer_moves: clamp(c.pointerMoves, 1_000_000),
  };
}
