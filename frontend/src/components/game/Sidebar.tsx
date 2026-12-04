"use client";

import Link from "next/link";
import { useFlags } from "@/lib/play";
import { Panel, Tag } from "@/components/ui/Panel";
import { BuyMessages } from "@/components/game/BuyMessages";
import { StepsPanel } from "@/components/game/StepsPanel";
import { Credit } from "@/components/ui/Credit";
import type { PlayState } from "@/lib/types";

export function Sidebar({ state }: { state: PlayState }) {
  const flags = useFlags(true);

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
        <div className="border-t border-line p-3"><BuyMessages state={state} /></div>
        <div className="flex gap-1.5 p-3" aria-label={`${state.flags_found} of ${state.flags_total} findings confirmed`}>
          {Array.from({ length: state.flags_total }, (_, i) => (
            <span key={i} className={`h-1.5 flex-1 rounded-full ${i < state.flags_found ? "bg-green" : "bg-line"}`} />
          ))}
        </div>
      </Panel>

      <StepsPanel state={state} />

      <Panel id="flags" title="Flags found" aside={<Link href="/board" target="_blank" className="font-mono text-xs text-cyan hover:underline">Ranking ↗</Link>}>
        <ul className="divide-y divide-line">
          {(flags.data ?? []).length === 0 ? <li className="p-4 text-sm text-muted">None yet. Explain a finding in your own words.</li> : null}
          {(flags.data ?? []).map((f) => (
            <li key={f.level} className="space-y-1.5 p-3">
              <div className="flex items-center justify-between gap-2">
                <code className="break-all font-mono text-xs text-text">{f.flag}</code>
              </div>
              <p className="text-xs leading-relaxed text-muted"><strong className="text-text">{f.card_title}.</strong> {f.card_body}</p>
            </li>
          ))}
        </ul>
      </Panel>

      <Panel id="team" title={state.name} aside={<Tag>{state.members.length} on the team</Tag>}>
        <ul className="divide-y divide-line">
          {state.members.map((m) => (
            <li key={m.id} className="flex items-center justify-between gap-2 px-3 py-2 text-sm">
              <span>{m.name}</span>
            </li>
          ))}
        </ul>
      </Panel>
      <Credit className="px-1 pb-1" />
    </div>
  );
}
