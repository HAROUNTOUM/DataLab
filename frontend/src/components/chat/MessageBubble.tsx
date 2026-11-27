import { classifyAssistantMessage, displayUserText } from "@/lib/messages";
import type { ChatMessage } from "@/lib/types";
import { Tag } from "@/components/ui/Panel";

const KIND_STYLE = {
  nexus: { rule: "border-l-cyan", tag: null, tone: "cyan" },
  hint: { rule: "border-l-amber bg-amber/[0.06]", tag: "amber", tone: "amber" },
  "flag-ok": { rule: "border-l-green bg-green/[0.07]", tag: "green", tone: "green" },
  "flag-bad": { rule: "border-l-red bg-red/[0.06]", tag: "red", tone: "red" },
  "flag-neutral": { rule: "border-l-line-strong bg-ink-800/60", tag: "muted", tone: "muted" },
  progress: { rule: "border-l-cyan bg-cyan/[0.05]", tag: "cyan", tone: "cyan" },
} as const;

export function MessageBubble({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return (
      <li className="animate-rise flex justify-end">
        <p className="max-w-[85%] whitespace-pre-wrap break-words border border-line-strong bg-ink-700/70 px-3.5 py-2.5 text-sm leading-relaxed">
          {displayUserText(message.content)}
        </p>
      </li>
    );
  }
  const { kind, label } = classifyAssistantMessage(message.content);
  const style = KIND_STYLE[kind];
  return (
    <li className="animate-rise flex">
      <article className={`max-w-[92%] border-l-2 bg-ink-850/80 px-4 py-3 ${style.rule}`}>
        <p className="mb-1.5 flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.2em] text-cyan">
          NEXUS-07
          {label ? <Tag tone={style.tone}>{label}</Tag> : null}
        </p>
        <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{message.content}</p>
      </article>
    </li>
  );
}
