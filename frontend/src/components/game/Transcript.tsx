"use client";

import { Fragment, useEffect, useRef } from "react";
import { Tag } from "@/components/ui/Panel";
import { AiNotice } from "@/components/game/AiNotice";
import type { ChatKind, FoundFlag, Msg } from "@/lib/types";

export type Notice = { id: number; kind: ChatKind | "error"; text: string };

const NOTICE_STYLE: Record<string, string> = {
  warden: "border-l-red bg-red/[0.07]",
  cooldown: "border-l-red bg-red/[0.05]",
  deflect: "border-l-line-strong bg-ink-800",
  busy: "border-l-amber bg-amber/[0.06]",
  closed: "border-l-amber bg-amber/[0.06]",
  unavailable: "border-l-amber bg-amber/[0.06]",
  error: "border-l-red bg-red/[0.07]",
};

export function Transcript({ greeting, messages, notices, reveals, pending }: {
  greeting: string; messages: Msg[]; notices: Notice[]; reveals: FoundFlag[]; pending: string | null;
}) {
  const fresh = messages.length === 0 && !pending;
  const end = useRef<HTMLLIElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [messages.length, notices.length, reveals.length, pending]);

  return (
    <ol
      role="log" aria-live="polite" aria-label="Conversation with Yani"
      className="ai-mark scroll-thin relative flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-4 py-4"
    >
      <li aria-hidden className="contents"><AiNotice id="top" /></li>
      <li className="flex">
        <Yani text={greeting} />
      </li>
      {fresh ? (
        <li className="animate-rise">
          <div className="rounded-lg border border-cyan/40 bg-cyan/[0.06] p-4 text-sm leading-relaxed">
            <p className="mb-2 font-semibold text-cyan">Start here</p>
            <ol className="list-decimal space-y-1 pl-5">
              <li><strong>Ask</strong> Yani about the goal of the project and the kind of data the team had.</li>
              <li><strong>Explain</strong>, in your own words and in a second message, what kind of learning this is and why.</li>
              <li>The flag then appears here. Pick the next step from the list on the right.</li>
            </ol>
          </div>
        </li>
      ) : null}
      {messages.map((m, i) => (
        <Fragment key={m.id}>
          {i > 0 && i % 3 === 0 ? <li aria-hidden className="contents"><AiNotice id={`m${i}`} /></li> : null}
          {m.role === "user" ? (
          <li key={m.id} className="animate-rise flex flex-col items-end gap-1">
            <span className="text-xs text-muted">{m.sender}</span>
            <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-lg border border-line bg-ink-800 px-3.5 py-2.5 text-sm leading-relaxed">{m.content}</p>
          </li>
        ) : m.role === "system" ? (
          <li key={m.id} className="animate-rise">
            <p className="border-l-2 border-l-amber bg-amber/[0.06] px-4 py-3 text-sm leading-relaxed">
              <Tag tone="amber">hint · {m.sender}</Tag> <span className="ml-1">{m.content.replace(/^Hint \(-\d+\): /, "")}</span>
            </p>
          </li>
        ) : (
          <li key={m.id} className="animate-rise flex">
            <Yani text={m.content} />
          </li>
        )}
        </Fragment>
      ))}
      {pending ? (
        <>
          <li className="flex justify-end">
            <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-lg border border-line bg-ink-800 px-3.5 py-2.5 text-sm opacity-70">{pending}</p>
          </li>
          <li role="status" className="text-xs text-cyan">Yani is thinking…</li>
        </>
      ) : null}
      {reveals.map((f) => (
        <li key={f.level} className="animate-rise border border-green/50 bg-green/[0.06] p-4">
          <p className="mb-2 flex items-center gap-2 font-mono text-xs text-green">Finding confirmed <Tag tone="green">flag</Tag></p>
          <code className="block break-all font-mono text-base text-text">{f.flag}</code>
          <p className="mt-3 text-sm"><strong>{f.card_title}.</strong> <span className="text-text/90">{f.card_body}</span></p>
        </li>
      ))}
      {notices.map((n) => (
        <li key={n.id} role={n.kind === "error" ? "alert" : undefined} className={`animate-rise border-l-2 px-4 py-3 text-sm leading-relaxed ${NOTICE_STYLE[n.kind] ?? NOTICE_STYLE.deflect}`}>
          <p className="mb-1 text-xs text-muted">{n.kind === "warden" || n.kind === "cooldown" ? "Lab security" : n.kind === "deflect" || n.kind === "rephrase" ? "Yani" : "System"}</p>
          {n.text}
        </li>
      ))}
      <li aria-hidden className="contents"><AiNotice id="bottom" /></li>
      <li ref={end} aria-hidden className="h-px" />
    </ol>
  );
}

function Yani({ text }: { text: string }) {
  return (
    <article className="max-w-[92%] border-l-2 border-l-cyan bg-ink-850 px-4 py-3">
      <p className="mb-1.5 text-xs text-cyan">Yani</p>
      <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{text}</p>
    </article>
  );
}
