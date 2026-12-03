import { describe, expect, it } from "vitest";
import { formatElapsed } from "@/components/game/Timer";

describe("formatElapsed", () => {
  it("shows minutes and seconds, then hours", () => {
    expect(formatElapsed(0)).toBe("00:00");
    expect(formatElapsed(65)).toBe("01:05");
    expect(formatElapsed(3599)).toBe("59:59");
    expect(formatElapsed(3600)).toBe("1:00:00");
    expect(formatElapsed(7384.9)).toBe("2:03:04");
  });
  it("never goes negative", () => {
    expect(formatElapsed(-5)).toBe("00:00");
  });
});
