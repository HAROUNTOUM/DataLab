"use client";

import { useEffect } from "react";
import { live } from "@/lib/telemetry";

const BLOCKED_COMBOS = new Set(["c", "x", "v", "a", "p", "s", "u"]);
const NOTICE = "Copying is turned off during the challenge.";

const isField = (el: EventTarget | null): boolean =>
  el instanceof HTMLTextAreaElement || el instanceof HTMLInputElement;

/**
 * Makes the conversation hard to lift out of the page: no copy, cut, paste, drag, select-all, print or context menu.
 * Every attempt is counted (never its content) and travels with the next message as a weak signal.
 * This raises the effort; it cannot stop a screenshot or someone retyping, and the server never relies on it.
 */
export function useExamGuards(enabled: boolean): void {
  useEffect(() => {
    if (!enabled) return;
    const stop = (e: Event) => e.preventDefault();

    const onCopy = (e: ClipboardEvent) => {
      e.preventDefault();
      e.clipboardData?.setData("text/plain", NOTICE);
      live.copies += 1;
    };
    const onPaste = (e: ClipboardEvent) => {
      e.preventDefault();
      live.pastes += 1;
    };
    const onContext = (e: Event) => {
      e.preventDefault();
      live.copies += 1;
    };
    const onSelectStart = (e: Event) => {
      if (!isField(e.target)) e.preventDefault();
    };
    const onKeyDown = (e: KeyboardEvent) => {
      const key = e.key.toLowerCase();
      const combo = e.ctrlKey || e.metaKey;
      if (combo && BLOCKED_COMBOS.has(key)) {
        if (key === "a" && isField(e.target)) return; // select-all inside the message box is harmless
        e.preventDefault();
        if (key === "v") live.pastes += 1;
        else if (key === "c" || key === "x") live.copies += 1;
        return;
      }
      if (key === "f12" || (combo && e.shiftKey && ["i", "j", "c"].includes(key))) e.preventDefault();
    };
    const onHidden = () => {
      if (document.visibilityState === "hidden") live.blurs += 1;
    };
    const onBlur = () => {
      live.blurs += 1;
    };

    document.addEventListener("copy", onCopy);
    document.addEventListener("cut", onCopy);
    document.addEventListener("paste", onPaste);
    document.addEventListener("contextmenu", onContext);
    document.addEventListener("dragstart", stop);
    document.addEventListener("drop", stop);
    document.addEventListener("selectstart", onSelectStart);
    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("visibilitychange", onHidden);
    window.addEventListener("blur", onBlur);
    return () => {
      document.removeEventListener("copy", onCopy);
      document.removeEventListener("cut", onCopy);
      document.removeEventListener("paste", onPaste);
      document.removeEventListener("contextmenu", onContext);
      document.removeEventListener("dragstart", stop);
      document.removeEventListener("drop", stop);
      document.removeEventListener("selectstart", onSelectStart);
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("visibilitychange", onHidden);
      window.removeEventListener("blur", onBlur);
    };
  }, [enabled]);
}
