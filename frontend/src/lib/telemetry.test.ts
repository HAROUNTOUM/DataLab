import { describe, expect, it } from "vitest";
import { buildTelemetry, emptyCounters } from "@/lib/telemetry";

describe("buildTelemetry", () => {
  it("reports counts only and computes the typing time", () => {
    const c = { ...emptyCounters(), keystrokes: 12, pastes: 1, trusted: 14, pointerMoves: 30, firstKeyAt: 1000, lastKeyAt: 6000 };
    expect(buildTelemetry(c, 40, false)).toEqual({
      keystrokes: 12, chars: 40, pastes: 1, typing_ms: 5000, webdriver: false, trusted_events: 14, pointer_moves: 30,
    });
  });
  it("clamps everything to the server's bounds", () => {
    const c = { ...emptyCounters(), keystrokes: 1e9, pastes: 1e9, trusted: 1e9, pointerMoves: 1e12, firstKeyAt: 0, lastKeyAt: 1e12 };
    const t = buildTelemetry(c, 1e9, true);
    expect(t.keystrokes).toBe(5000);
    expect(t.pastes).toBe(200);
    expect(t.typing_ms).toBe(3_600_000);
    expect(t.pointer_moves).toBe(1_000_000);
    expect(t.webdriver).toBe(true);
  });
  it("is all zero for an untouched composer", () => {
    expect(buildTelemetry(emptyCounters(), 0, false).typing_ms).toBe(0);
  });
});
