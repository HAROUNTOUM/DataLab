"use client";

import { useState, type FormEvent } from "react";
import { useAuth } from "@/lib/auth";
import { useAdminActions, useAdminOverview, useIncidents, useStart, useSuspects } from "@/lib/play";
import { AuthCard } from "@/components/game/AuthCard";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { Panel, Tag } from "@/components/ui/Panel";

/** Organizers' page: sessions and codes, key health (never key values), incidents, AI-suspicion review. */
export default function AdminPage() {
  const { state: auth, logout } = useAuth();
  const authed = auth === "authed";
  const start = useStart();
  const overview = useAdminOverview(authed);
  const incidents = useIncidents(authed);
  const suspects = useSuspects(authed);
  const actions = useAdminActions();
  const [count, setCount] = useState("13");
  const [prefix, setPrefix] = useState("Team");
  const made = actions.bulk.data;

  if (auth === "loading") return null;
  if (!authed) return <AuthCard start={start.data} />;
  if (overview.isError) {
    return (
      <main className="mx-auto max-w-xl p-8 text-center">
        <p role="alert" className="border-l-2 border-l-red bg-red/[0.07] p-4 text-sm">{overview.error.message}. This page is for organizers.</p>
        <Button variant="ghost" className="mt-4" onClick={logout}>Sign out</Button>
      </main>
    );
  }
  const onBulk = (e: FormEvent) => {
    e.preventDefault();
    actions.bulk.mutate({ count: Number(count), prefix });
  };

  return (
    <main id="main" className="mx-auto grid w-full max-w-[1400px] gap-4 p-4">
      <header className="flex items-center justify-between">
        <h1 className="text-xl">PROTEUS <span className="text-muted">· organizers</span></h1>
        <Button variant="ghost" onClick={logout}>Sign out</Button>
      </header>

      <Panel id="bulk" title="Create sessions">
        <form onSubmit={onBulk} className="flex flex-wrap items-end gap-3 p-4">
          <label className="text-xs text-muted">How many<Input value={count} onChange={(e) => setCount(e.target.value)} inputMode="numeric" className="mt-1 w-24" /></label>
          <label className="text-xs text-muted">Name prefix<Input value={prefix} onChange={(e) => setPrefix(e.target.value)} className="mt-1 w-40" /></label>
          <Button type="submit" disabled={actions.bulk.isPending}>Create</Button>
          {actions.bulk.isError ? <p role="alert" className="text-sm text-red">{actions.bulk.error.message}</p> : null}
        </form>
        {made ? (
          <ul className="grid gap-1 border-t border-line p-4 text-sm sm:grid-cols-2 lg:grid-cols-3">
            {made.map((s) => <li key={s.code}>{s.name}: <strong className="tracking-[0.15em]">{s.code}</strong></li>)}
          </ul>
        ) : null}
      </Panel>

      <Panel id="sessions" title="Sessions">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-muted"><tr>
              {["#", "Team", "Code", "Members", "Msgs", "Flags", "Score", "Keys", "Security", "Actions"].map((h) => <th key={h} scope="col" className="px-3 py-2">{h}</th>)}
            </tr></thead>
            <tbody>
              {(overview.data ?? []).map((r) => (
                <tr key={r.id} className="border-t border-line align-top">
                  <td className="px-3 py-2 text-muted">{r.rank}</td>
                  <td className="px-3 py-2 font-medium">{r.name} <Tag tone={r.status === "active" ? "green" : "muted"}>{r.status}</Tag></td>
                  <td className="px-3 py-2 font-mono">{r.code}</td>
                  <td className="px-3 py-2 tabular-nums">{r.members}</td>
                  <td className="px-3 py-2 tabular-nums">{r.messages_used}/{r.message_limit}</td>
                  <td className="px-3 py-2 tabular-nums">{r.flags}/6</td>
                  <td className="px-3 py-2 tabular-nums text-cyan">{r.score}</td>
                  <td className="px-3 py-2">{Object.keys(r.keys).length === 0 ? <Tag>none</Tag> : Object.entries(r.keys).map(([p, k]) => <Tag key={p} tone={k.status === "ready" ? "green" : "amber"}>{p}: {k.status}</Tag>)}</td>
                  <td className="px-3 py-2">{r.strikes ? <Tag tone="red">{r.strikes} strikes</Tag> : <Tag>clean</Tag>}</td>
                  <td className="flex flex-wrap gap-1.5 px-3 py-2">
                    <Button variant="ghost" className="!px-2 !py-1" onClick={() => actions.purge.mutate(r.id)}>Purge keys</Button>
                    <Button variant="ghost" className="!px-2 !py-1" onClick={() => actions.clear.mutate(r.id)}>Clear cooldown</Button>
                    <Button variant="danger" className="!px-2 !py-1" onClick={() => window.confirm(`Reset ${r.name}? All messages, flags and hints are deleted.`) && actions.reset.mutate(r.id)}>Reset</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel id="suspects" title="AI-suspicion review">
          <ul className="divide-y divide-line">
            {(suspects.data ?? []).length === 0 ? <li className="p-4 text-sm text-muted">Nobody flagged.</li> : null}
            {(suspects.data ?? []).map((s) => (
              <li key={s.participant_id} className="space-y-1 p-3 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium">{s.name} <Tag tone={s.challenge ? "red" : "muted"}>score {s.score}</Tag> {s.allowlisted ? <Tag tone="cyan">allowlisted</Tag> : null}</span>
                  {!s.allowlisted ? <Button variant="ghost" className="!px-2 !py-1" onClick={() => actions.allow.mutate(s.participant_id)}>Allowlist</Button> : null}
                </div>
                <p className="text-xs text-muted">{s.signals.map((x) => x.name).join(", ") || "no signals"}</p>
              </li>
            ))}
          </ul>
        </Panel>
        <Panel id="incidents" title="Security incidents">
          <ul className="max-h-96 divide-y divide-line overflow-y-auto">
            {(incidents.data ?? []).length === 0 ? <li className="p-4 text-sm text-muted">No incidents.</li> : null}
            {(incidents.data ?? []).map((i) => (
              <li key={i.id} className="p-3 text-sm">
                <span className="text-xs text-muted">{new Date(i.created_at).toLocaleTimeString()}</span> <Tag tone={i.severity >= 2 ? "red" : "amber"}>{i.category}</Tag> {i.action}
                <p className="mt-1 truncate text-xs text-muted">{String(i.detail.text ?? "")}</p>
              </li>
            ))}
          </ul>
        </Panel>
      </div>
    </main>
  );
}
