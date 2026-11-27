"use client";

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useChatHistory, useSendChat } from "@/lib/queries";
import { MessageBubble } from "@/components/chat/MessageBubble";
import { Button } from "@/components/ui/Button";
import { Panel } from "@/components/ui/Panel";
import { TextArea } from "@/components/ui/Field";

const MAX_LENGTH = 2000;
const QUICK_ACTIONS = [
  { label: "Hint", text: "Give me a hint" },
  { label: "Status", text: "What have I completed?" },
  { label: "Brief me", text: "Start the next investigation." },
];

export function ChatPanel({ sessionId }: { sessionId: string | undefined }) {
  const history = useChatHistory(sessionId);
  const send = useSendChat(sessionId);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const endRef = useRef<HTMLLIElement>(null);
  const messages = history.data ?? [];

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages.length, pending, send.isError]);

  const submit = (text: string, clearDraft: boolean) => {
    const value = text.trim();
    if (!value || send.isPending || !sessionId) return;
    setPending(value);
    send.mutate(value, {
      onSuccess: () => {
        if (clearDraft) setDraft("");
      },
      onSettled: () => setPending(null),
    });
  };

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    submit(draft, true);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit(draft, true);
    }
  };

  return (
    <Panel id="chat" title="Channel · NEXUS-07" className="h-full" aside={<span className="font-mono text-[10px] text-muted">encrypted · audited</span>}>
      <ol
        role="log"
        aria-live="polite"
        aria-label="Conversation with NEXUS"
        className="scroll-thin flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-4 py-4"
      >
        {history.isLoading ? <li className="font-mono text-xs uppercase tracking-[0.2em] text-muted">Loading transcript…</li> : null}
        {!history.isLoading && messages.length === 0 && !pending ? (
          <li className="border border-dashed border-line-strong p-5">
            <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-cyan">Incoming transmission</p>
            <p className="mt-2 max-w-prose text-sm leading-relaxed text-text">
              The hospital&apos;s liver-screening model claims about 98% accuracy. Something doesn&apos;t add up. Open the case file to meet DR. NEXUS and begin.
            </p>
            <Button className="mt-4" onClick={() => submit("Start the next investigation.", false)} disabled={!sessionId || send.isPending}>
              Begin investigation
            </Button>
          </li>
        ) : null}
        {messages.map((m, i) => (
          <MessageBubble key={`${m.created_at}-${i}`} message={m} />
        ))}
        {pending ? (
          <>
            <MessageBubble message={{ role: "user", content: pending, created_at: "pending" }} />
            <li className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.2em] text-cyan" role="status">
              NEXUS is analysing
              <span aria-hidden className="flex gap-1">
                {[0, 1, 2].map((d) => (
                  <span key={d} className="animate-blink inline-block size-1 rounded-full bg-cyan" style={{ animationDelay: `${d * 160}ms` }} />
                ))}
              </span>
            </li>
          </>
        ) : null}
        {send.isError ? (
          <li role="alert" className="border-l-2 border-l-red bg-red/[0.07] px-4 py-3 text-sm text-text">
            <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.2em] text-red">Transmission failed</p>
            {send.error.message}
          </li>
        ) : null}
        <li ref={endRef} aria-hidden className="h-px" />
      </ol>

      <form onSubmit={onSubmit} className="border-t border-line bg-ink-850 p-3">
        <div className="mb-2 flex flex-wrap gap-2">
          {QUICK_ACTIONS.map((action) => (
            <Button key={action.label} type="button" variant="ghost" className="!px-2.5 !py-1.5" onClick={() => submit(action.text, false)} disabled={send.isPending || !sessionId}>
              {action.label}
            </Button>
          ))}
        </div>
        <div className="flex items-end gap-2">
          <div className="flex-1">
            <TextArea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={onKeyDown}
              rows={2}
              maxLength={MAX_LENGTH}
              placeholder="Share a hypothesis, ask a question, or request a hint…"
              aria-label="Message to NEXUS"
              disabled={!sessionId}
            />
          </div>
          <Button type="submit" disabled={send.isPending || !draft.trim() || !sessionId} className="h-[3.1rem]">
            Send
          </Button>
        </div>
        <p className="mt-1.5 text-right font-mono text-[10px] text-muted">
          Enter to send · Shift+Enter for a new line · {draft.length}/{MAX_LENGTH}
        </p>
      </form>
    </Panel>
  );
}
