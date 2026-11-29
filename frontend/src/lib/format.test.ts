import { describe, expect, it } from "vitest";
import { clock, percent } from "@/lib/format";

describe("format", () => {
  it("computes a clamped percentage", () => {
    expect(percent(3, 6)).toBe(50);
    expect(percent(0, 0)).toBe(0);
    expect(percent(9, 6)).toBe(100);
  });
  it("formats a countdown", () => {
    expect(clock(65)).toBe("1:05");
    expect(clock(0)).toBe("0:00");
    expect(clock(-3)).toBe("0:00");
  });
});
