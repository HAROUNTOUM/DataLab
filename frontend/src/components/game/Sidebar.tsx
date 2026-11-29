"use client";

import Link from "next/link";
import { useState } from "react";
import { useFlags, useTeamActions } from "@/lib/play";
import { Button } from "@/components/ui/Button";
import { Panel, Tag } from "@/components/ui/Panel";
import type { PlayState } from "@/lib/types";

async function copy(text: string, mark: (v: boolean) => void) {
  try {
    await navigator.clipboard.writeText(text);
    mark(true);
    setTimeout(() => mark(false), 1500);
  } catch {
    /* clipboard unavailable: the text is selectable */
  }
}

export function Sidebar({ state }: { state: PlayState }) {
  const flags = useFlags(true);
  const team = useTeamActions();
  const [copied, setCopied] = useState<string | null>(null);

  return (
    <div className="flex min-h-0 flex-col gap-3 overflow-y-auto lg:gap-4">
      <Panel id="status" title="Status">
        <dl className="grid grid-cols-3 gap-px bg-line">
          {[
            ["Messages left", `${state.messages_left}`, state.messages_left <= 5 ? "text-amber" : "text-text"],
            ["Flags", `${state.flags_found}/${state.flags_total}`, "text-green"],
            ["Score", `${state.score}`, "text-cyan"],
          ].map(([label, value, tone]) => (
            <div key={label} className="bg-ink-900 p-3">
              <dt className="text-xs text-muted">{label}</dt>
              <dd className={`mt-1 text-2xl tabular-nums ${tone}`}>{value}</dd>
            </div>
          ))}
        </dl>
        <div className="flex gap-1.5 p-3" aria-label={`${state.flags_found} of ${state.flags_total} findings confirmed`}>
          {Array.from({ length: state.flags_total }, (_, i) => (
            <span key={i} className={`h-1.5 flex-1 rounded-full ${i < state.flags_found ? "bg-green" : "bg-line"}`} />
          ))}
        </div>
      </Panel>

      <Panel id="flags" title="Flags found" aside={<Link href="/board" target="_blank" className="font-mono text-xs text-cyan hover:underline">Ranking ↗</Link>}>
        <ul className="divide-y divide-line">
          {(flags.data ?? []).length === 0 ? <li className="p-4 text-sm text-muted">None yet. Explain a finding in your own words.</li> : null}
          {(flags.data ?? []).map((f) => (
            <li key={f.level} className="space-y-1.5 p-3">
              <div className="flex items-center justify-between gap-2">
                <code className="break-all font-mono text-xs text-text">{f.flag}</code>
                <Button variant="ghost" className="!px-2 !py-1" onClick={() => void copy(f.flag, (v) => setCopied(v ? f.level : null))} aria-label={`Copy flag ${f.card_title}`}>
                  {copied === f.level ? "Copied" : "Copy"}
                </Button>
              </div>
              <p className="text-xs leading-relaxed text-muted"><strong className="text-text">{f.card_title}.</strong> {f.card_body}</p>
            </li>
          ))}
        </ul>
      </Panel>

      <Panel id="team" title={state.name} aside={<Tag tone={state.role === "owner" ? "cyan" : "muted"}>{state.role}</Tag>}>
        <ul className="divide-y divide-line">
          {state.members.map((m) => (
            <li key={m.id} className="flex items-center justify-between gap-2 px-3 py-2 text-sm">
              <span>{m.name} {m.role === "owner" ? <Tag tone="cyan">owner</Tag> : null}</span>
              {state.role === "owner" && m.role !== "owner" ? (
                <Button variant="danger" className="!px-2 !py-1" onClick={() => window.confirm(`Remove ${m.name}?`) && team.remove.mutate(m.id)}>Remove</Button>
              ) : null}
            </li>
          ))}
        </ul>
        {state.role === "owner" && state.code ? (
          <div className="space-y-2 border-t border-line p-3">
            <p className="font-mono text-xs text-muted">Share this code with your teammates</p>
            <div className="flex items-center gap-2">
              <code className="flex-1 border border-line-strong px-3 py-1.5 font-mono text-lg">{state.code}</code>
              <Button variant="ghost" className="!px-2.5" onClick={() => void copy(state.code ?? "", (v) => setCopied(v ? "code" : null))}>{copied === "code" ? "Copied" : "Copy"}</Button>
            </div>
            <Button variant="ghost" className="!py-1.5" onClick={() => window.confirm("Rotate the code? The old code stops working.") && team.rotate.mutate()}>Rotate code</Button>
          </div>
        ) : null}
        {state.role === "member" ? (
          <div className="border-t border-line p-3">
            <Button variant="ghost" className="!py-1.5" onClick={() => window.confirm("Leave this session?") && team.leave.mutate()}>Leave session</Button>
          </div>
        ) : null}
        {state.key_mode === "team_memory" ? (
          <div className="space-y-2 border-t border-line p-3">
            <p className="text-xs text-muted">Keys (server memory only)</p>
            {state.providers.map((p) => (
              <div key={p} className="flex items-center justify-between gap-2 text-sm">
                <span>{p}</span>
                {state.keys[p] ? (
                  <span className="flex items-center gap-2"><Tag tone={state.keys[p].status === "ready" ? "green" : "amber"}>{state.keys[p].status}</Tag>
                    <Button variant="ghost" className="!px-2 !py-1" onClick={() => team.disconnect.mutate(p)}>Remove</Button></span>
                ) : <Tag>not connected</Tag>}
              </div>
            ))}
          </div>
        ) : null}
      </Panel>
    </div>
  );
}
