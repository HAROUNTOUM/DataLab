export type MessageKind = "nexus" | "hint" | "flag-ok" | "flag-bad" | "flag-neutral" | "progress";

const FLAG_SHAPE = /^[A-Za-z][A-Za-z0-9_]{1,19}\{[^{}\s]{1,150}\}$/;
const HINT_RE = /^Hint (\d)\/3\./;

/** History rows carry no kind, so deterministic backend replies are recognised by their fixed openings. */
export function classifyAssistantMessage(content: string): { kind: MessageKind; label?: string } {
  const hint = HINT_RE.exec(content);
  if (hint) return { kind: "hint", label: `HINT ${hint[1]}/3` };
  if (content.startsWith("No further hints")) return { kind: "hint", label: "NO MORE HINTS" };
  if (content.startsWith("Flag verified")) return { kind: "flag-ok", label: "VALIDATION" };
  if (content.startsWith("That flag does not validate")) return { kind: "flag-bad", label: "VALIDATION" };
  if (content.startsWith("That flag is already captured") || content.startsWith("That investigation is not open")) {
    return { kind: "flag-neutral", label: "VALIDATION" };
  }
  if (content.startsWith("Status report")) return { kind: "progress", label: "STATUS" };
  return { kind: "nexus" };
}

/** A bare submission shows a label; reasoning kept around a hidden flag shows the flag as a marker. */
export function displayUserText(content: string): string {
  if (content === "[flag submission]") return "Flag submitted for validation";
  return content.replaceAll("[flag]", "⚑ flag");
}

export function looksLikeFlag(value: string): boolean {
  return FLAG_SHAPE.test(value.trim());
}
