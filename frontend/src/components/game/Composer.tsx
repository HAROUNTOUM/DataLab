"use client";

import { useEffect, useState, type FormEvent, type KeyboardEvent } from "react";
import { buildTelemetry, live, resetLive } from "@/lib/telemetry";
import { AiNotice } from "@/components/game/AiNotice";
import { clock } from "@/lib/format";
import { Button } from "@/components/ui/Button";
import { TextArea } from "@/components/ui/Field";
import { BuyMessages } from "@/components/game/BuyMessages";
import type { PlayState, Telemetry } from "@/lib/types";

const MAX = 700;

export function Composer({ state, busy, onSend, onHint, onVerify, hintBusy }: {
  state: PlayState; busy: boolean; hintBusy: boolean;
  onSend: (text: string, telemetry: Telemetry) => Promise<boolean>; onHint: () => void; onVerify: () => void;
}) {
  const [text, setText] = useState("");
  const [now, setNow] = useState(() => Date.now());
  const [until] = useState(() => Date.now() + state.cooldown_seconds * 1000);

  useEffect(() => {
    const move = (e: PointerEvent) => {
      live.pointerMoves += 1;
      if (e.isTrusted) live.trusted += 1;
    };
    window.addEventListener("pointermove", move, { passive: true });
    const tick = setInterval(() => setNow(Date.now()), 1000);
    return () => {
      window.removeEventListener("pointermove", move);
      clearInterval(tick);
    };
  }, []);

  const closed = state.status === "closed";
  const cooldown = Math.max(0, Math.ceil((until - now) / 1000));
  const ended = state.challenge_closed;
  const blocked = ended || closed || cooldown > 0 || state.hold_required;

  const submit = async (e?: FormEvent) => {
    e?.preventDefault();
    const value = text.trim();
    if (!value || busy || blocked) return;
    const telemetry = buildTelemetry(live, value.length, typeof navigator !== "undefined" && navigator.webdriver === true);
    resetLive();
    if (await onSend(value, telemetry)) setText("");
  };
  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    const c = live;
    c.keystrokes += 1;
    if (e.isTrusted) c.trusted += 1;
    const t = performance.now();
    c.firstKeyAt ??= t;
    c.lastKeyAt = t;
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submit();
    }
  };
  // Pasting is blocked page-wide (useExamGuards); this only makes sure nothing slips into the box.
  const onPaste = (e: React.ClipboardEvent) => {
    e.preventDefault();
  };

  return (
    <form onSubmit={submit} className="border-t border-line bg-ink-850 p-3">
      <AiNotice id="composer" />
      {ended ? (
        <p role="status" className="mb-2 border-l-2 border-l-amber bg-amber/[0.06] px-3 py-2 text-sm">The challenge is closed. Thank you for playing! Your results are saved.</p>
      ) : closed ? (
        <div role="status" className="mb-2 space-y-2 border-l-2 border-l-amber bg-amber/[0.06] px-3 py-2 text-sm">
          <p>Your team has used all {state.message_limit} messages. The session is closed.</p>
          <BuyMessages state={state} emphasis />
        </div>
      ) : cooldown > 0 ? (
        <p role="status" className="mb-2 border-l-2 border-l-red bg-red/[0.06] px-3 py-2 text-sm">Lab security: no messages for {clock(cooldown)}.</p>
      ) : state.hold_required ? (
        <div className="mb-2 flex flex-wrap items-center gap-3 border-l-2 border-l-cyan bg-cyan/[0.05] px-3 py-2 text-sm">
          <span>Quick check before the next message.</span>
          <Button type="button" variant="ghost" onClick={onVerify} className="!py-1.5">Hold to verify</Button>
        </div>
      ) : null}
      <div className="flex items-end gap-2">
        <div className="flex-1">
          <TextArea
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={onKeyDown}
            onPaste={onPaste}
            rows={2}
            maxLength={MAX}
            disabled={blocked}
            aria-label="Message to Yani"
            placeholder={state.messages_used === 0 ? "Step 1: ask Yani about the goal of the project. Pasting is turned off." : "Ask about a step, or explain what it shows in your own words."}
          />
        </div>
        <Button type="submit" disabled={busy || blocked || !text.trim()} className="h-[3.1rem]">Send</Button>
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <Button type="button" variant="ghost" onClick={onHint} disabled={hintBusy || closed} className="!px-2.5 !py-1.5">
          {state.hint_costs[0] === 0 && state.hint_costs[1] === 0 ? "Hint (free)" : `Hint (−${state.hint_costs[0]}, then −${state.hint_costs[1]})`}
        </Button>
        <span>Enter to send · {text.length}/{MAX} · <span className={state.messages_left <= 5 ? "text-amber" : ""}>{state.messages_left} of {state.message_limit} messages left</span></span>
      </div>
    </form>
  );
}
