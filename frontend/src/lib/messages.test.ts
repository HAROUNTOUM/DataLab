import { describe, expect, it } from "vitest";
import { classifyAssistantMessage, displayUserText, looksLikeFlag } from "@/lib/messages";

describe("classifyAssistantMessage", () => {
  it("recognises authored hints", () => {
    expect(classifyAssistantMessage("Hint 2/3. Look closely at the column.")).toEqual({ kind: "hint", label: "HINT 2/3" });
  });
  it("recognises flag verdicts", () => {
    expect(classifyAssistantMessage("Flag verified by the backend. +100 points").kind).toBe("flag-ok");
    expect(classifyAssistantMessage("That flag does not validate. Trust the evidence").kind).toBe("flag-bad");
    expect(classifyAssistantMessage("That flag is already captured. No further points").kind).toBe("flag-neutral");
    expect(classifyAssistantMessage("That investigation is not open yet.").kind).toBe("flag-neutral");
  });
  it("recognises status reports and the exhausted-hints notice", () => {
    expect(classifyAssistantMessage("Status report: 200 of 1000 points.").kind).toBe("progress");
    expect(classifyAssistantMessage("No further hints remain for this level").kind).toBe("hint");
  });
  it("defaults to a normal NEXUS message", () => {
    expect(classifyAssistantMessage("Interesting observation, investigator.").kind).toBe("nexus");
  });
});

describe("displayUserText", () => {
  it("shows a friendly label for stored flag submissions", () => {
    expect(displayUserText("[flag submission]")).toBe("Flag submitted for validation");
    expect(displayUserText("What is leakage?")).toBe("What is leakage?");
  });
  it("keeps reasoning and marks where the hidden flag was", () => {
    expect(displayUserText("every room maps to one diagnosis, so my answer is [flag]")).toBe(
      "every room maps to one diagnosis, so my answer is ⚑ flag",
    );
  });
});

describe("looksLikeFlag", () => {
  it("matches NAME{token} shapes only", () => {
    expect(looksLikeFlag("DATALAB{x_y}")).toBe(true);
    expect(looksLikeFlag("  FLAG{abc} ")).toBe(true);
    expect(looksLikeFlag("hello {world}")).toBe(false);
    expect(looksLikeFlag("")).toBe(false);
  });
});
