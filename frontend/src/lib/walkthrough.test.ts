import { describe, expect, it } from "vitest";
import { ROUNDS, EXAMPLE_FLAG, advance, back } from "./walkthrough";

describe("walkthrough script", () => {
  it("never contains a real-looking flag", () => {
    const flags = JSON.stringify(ROUNDS).match(/FLAG\{[^}]*\}/g) ?? [];
    expect(flags.every((f) => f === EXAMPLE_FLAG)).toBe(true);
  });

  it("advances through every step and wraps to the first round", () => {
    let p = { round: 0, step: 0 };
    const total = ROUNDS.reduce((n, r) => n + r.steps.length, 0);
    for (let i = 0; i < total; i += 1) p = advance(p);
    expect(p).toEqual({ round: 0, step: 0 });
  });

  it("goes back across round boundaries", () => {
    expect(back({ round: 1, step: 0 })).toEqual({ round: 0, step: ROUNDS[0].steps.length - 1 });
    expect(back({ round: 0, step: 0 })).toEqual({ round: ROUNDS.length - 1, step: ROUNDS[ROUNDS.length - 1].steps.length - 1 });
  });
});
