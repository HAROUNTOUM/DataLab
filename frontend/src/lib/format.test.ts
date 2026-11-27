import { describe, expect, it } from "vitest";
import { percent, statusLabel } from "@/lib/format";

describe("format", () => {
  it("computes a clamped percentage", () => {
    expect(percent(300, 1000)).toBe(30);
    expect(percent(0, 0)).toBe(0);
    expect(percent(2000, 1000)).toBe(100);
  });
  it("labels session statuses", () => {
    expect(statusLabel("final_audit_available")).toBe("Final audit open");
    expect(statusLabel("completed")).toBe("Case closed");
    expect(statusLabel("active")).toBe("Investigation active");
    expect(statusLabel(undefined)).toBe("Offline");
  });
});
