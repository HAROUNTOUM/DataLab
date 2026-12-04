"use client";

import { useState, type FormEvent } from "react";
import { useAuth } from "@/lib/auth";
import { useAdminActions, useAdminOverview, useApiKeys, useChallengeClosed, useIncidents, useModelStatus, useSuspects, useTeamMembers } from "@/lib/play";
import { AdminLogin } from "@/components/game/AdminLogin";
import { Credit } from "@/components/ui/Credit";
import { TopBar } from "@/components/game/TopBar";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { Panel, Tag } from "@/components/ui/Panel";

const MODEL_HINTS: Record<string, string> = {
  connect_timeout: "The server never connected to the model host within 10 s. Likely a firewall or IP allowlist: allow this server's outbound IP.",
  unreachable: "The model host refused or could not be found. Check LLM_BASE_URL.",
  timeout: "The host answered but the model was too slow. Raise LLM_TIMEOUT_SECONDS or switch off thinking (LLM_EXTRA_BODY).",
  invalid_key: "The host rejected the key. Check LLM_API_KEY and the header settings.",
  bad_request: "The host rejected the request. Check LLM_BASE_URL, LLM_CHAT_PATH and LLM_MODEL.",
  not_configured: "Set LLM_BASE_URL and LLM_MODEL.",
};

/** Organizers' page: sessions and codes, key health (never key values), incidents, AI-suspicion review. */
export default function AdminPage() {
  const { state: auth, logout } = useAuth();
  const authed = auth === "authed";
  const overview = useAdminOverview(authed);
  const incidents = useIncidents(authed);
  const suspects = useSuspects(authed);
  const model = useModelStatus(authed);
  const apiKeys = useApiKeys(authed);
  const [keyName, setKeyName] = useState("");
  const actions = useAdminActions();
  const closedState = useChallengeClosed(authed);
  const [teamName, setTeamName] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [count, setCount] = useState("13");
  const [prefix, setPrefix] = useState("Team");
  const made = actions.bulk.data;

  if (auth === "loading") return null;
  if (!authed) return <AdminLogin />;
  if (overview.isError) {
    return (
      <main className="mx-auto max-w-xl p-8 text-center">
        <p role="alert" className="border-l-2 border-l-red bg-red/[0.07] p-4 text-sm">{overview.error.message}. This page is for organizers.</p>
        <Button variant="ghost" className="mt-4" onClick={logout}>Sign out</Button>
      </main>
    );
  }
  const onCreate = (e: FormEvent) => {
    e.preventDefault();
    if (teamName.trim().length >= 2) actions.create.mutate(teamName.trim(), { onSuccess: () => setTeamName("") });
  };
  const onKey = (e: FormEvent) => {
    e.preventDefault();
    if (keyName.trim().length >= 2) actions.createKey.mutate(keyName.trim(), { onSuccess: () => setKeyName("") });
  };
  const onBulk = (e: FormEvent) => {
    e.preventDefault();
    actions.bulk.mutate({ count: Number(count), prefix });
  };

  return (
    <>
    <TopBar leaveLabel="Sign out" />
    <main id="main" className="mx-auto grid w-full max-w-[1400px] gap-4 p-4">
      <h1 className="text-2xl font-semibold">Organizers</h1>

      <Panel id="challenge" title="Challenge">
        <div className="flex flex-wrap items-center gap-3 p-4 text-sm">
          <Tag tone={closedState.data?.closed ? "red" : "green"}>{closedState.data?.closed ? "closed" : "open"}</Tag>
          <span className="text-muted">{closedState.data?.closed ? "Teams cannot send messages, use hints or buy messages. They can still read their results." : "Teams can play."}</span>
          <Button
            variant={closedState.data?.closed ? "ghost" : "danger"}
            disabled={closedState.data === undefined || actions.setClosed.isPending}
            onClick={() => {
              const next = !closedState.data?.closed;
              if (!next || window.confirm("Close the challenge for every team now? Nobody can send messages, use hints or buy messages until you reopen it.")) actions.setClosed.mutate(next);
            }}
          >
            {closedState.data?.closed ? "Reopen the challenge" : "Close the challenge"}
          </Button>
        </div>
      </Panel>

      <Panel id="model" title="Model">
        <div className="flex flex-wrap items-center gap-3 p-4 text-sm">
          {model.data ? (
            model.data.configured ? (
              <span>Internal model <strong>{model.data.model}</strong> at <strong>{model.data.host}</strong> {model.data.has_key ? "(key set)" : "(no key)"}</span>
            ) : (
              <span className="text-red">Not configured: set LLM_BASE_URL and LLM_MODEL in the server environment, then redeploy.</span>
            )
          ) : <span className="text-muted">Checking…</span>}
          <Button variant="ghost" disabled={actions.testModel.isPending || !model.data?.configured} onClick={() => actions.testModel.mutate()}>Test the model</Button>
          {actions.testModel.data ? (
            <Tag tone={actions.testModel.data.ok ? "green" : "red"}>{actions.testModel.data.ok ? `ok · ${actions.testModel.data.latency_ms} ms` : actions.testModel.data.category}</Tag>
          ) : null}
          {actions.testModel.data && !actions.testModel.data.ok ? <span className="text-muted">{MODEL_HINTS[actions.testModel.data.category] ?? ""}</span> : null}
          {actions.testModel.isError ? <span role="alert" className="text-red">{actions.testModel.error.message}</span> : null}
        </div>
      </Panel>

      <Panel id="keys" title="API keys for outside dashboards">
        <p className="px-4 pt-3 text-sm text-muted">Give a dashboard read-only access to the ranking: <code>GET /api/external/leaderboard</code> with the header <code>X-API-Key</code>. A key is shown once, when you create it.</p>
        <form onSubmit={onKey} className="flex flex-wrap items-end gap-3 p-4">
          <label className="text-xs text-muted">Name<Input value={keyName} onChange={(e) => setKeyName(e.target.value)} maxLength={60} placeholder="leaderboard-aggregator" className="mt-1 w-64" /></label>
          <Button type="submit" disabled={actions.createKey.isPending || keyName.trim().length < 2}>Create key</Button>
          {actions.createKey.isError ? <p role="alert" className="text-sm text-red">{actions.createKey.error.message}</p> : null}
        </form>
        {actions.createKey.data ? (
          <div role="status" className="border-t border-line bg-amber/[0.07] p-4 text-sm">
            <p><strong>{actions.createKey.data.name}</strong>: copy this key now, it will not be shown again.</p>
            <code className="mt-2 block break-all rounded-md bg-ink-800 p-3 text-base">{actions.createKey.data.key}</code>
          </div>
        ) : null}
        <ul className="divide-y divide-line border-t border-line">
          {(apiKeys.data ?? []).length === 0 ? <li className="p-4 text-sm text-muted">No keys yet.</li> : null}
          {(apiKeys.data ?? []).map((k) => (
            <li key={k.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-sm">
              <span><strong>{k.name}</strong> <code className="text-muted">{k.prefix}…</code> {k.revoked ? <Tag tone="red">revoked</Tag> : <Tag tone="green">active</Tag>}
                <span className="ml-2 text-xs text-muted">{k.last_used_at ? `last used ${new Date(k.last_used_at).toLocaleString()}` : "never used"}</span></span>
              {!k.revoked ? <Button variant="danger" className="!px-2 !py-1" onClick={() => window.confirm(`Revoke ${k.name}? Dashboards using it stop working at once.`) && actions.revokeKey.mutate(k.id)}>Revoke</Button> : null}
            </li>
          ))}
        </ul>
      </Panel>

      <Panel id="team" title="Create a team">
        <form onSubmit={onCreate} className="flex flex-wrap items-end gap-3 p-4">
          <label className="text-xs text-muted">Team name<Input value={teamName} onChange={(e) => setTeamName(e.target.value)} maxLength={60} className="mt-1 w-64" /></label>
          <Button type="submit" disabled={actions.create.isPending || teamName.trim().length < 2}>Create team</Button>
          {actions.create.isError ? <p role="alert" className="text-sm text-red">{actions.create.error.message}</p> : null}
        </form>
        {actions.create.data ? (
          <p role="status" className="border-t border-line p-4 text-sm">
            <strong>{actions.create.data.name}</strong> is ready. Give the team this session code: <strong className="font-mono text-lg tracking-[0.15em]">{actions.create.data.code}</strong>. The team types it on the home page to enter.
          </p>
        ) : null}
      </Panel>

      <Panel id="bulk" title="Create many teams at once">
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
              {["#", "Team", "Code", "Members", "Msgs", "Flags", "Score", "Security", "Actions"].map((h) => <th key={h} scope="col" className="px-3 py-2">{h}</th>)}
            </tr></thead>
            <tbody>
              {(overview.data ?? []).map((r) => (
                <tr key={r.id} className="border-t border-line align-top">
                  <td className="px-3 py-2 text-muted">{r.rank}</td>
                  <td className="px-3 py-2 font-medium">{r.name} <Tag tone={r.status === "active" ? "green" : "muted"}>{r.status}</Tag></td>
                  <td className="px-3 py-2 font-mono">{r.code}</td>
                  <td className="px-3 py-2 tabular-nums">{r.members}/3</td>
                  <td className="px-3 py-2 tabular-nums">{r.messages_used}/{r.message_limit}</td>
                  <td className="px-3 py-2 tabular-nums">{r.flags}/6</td>
                  <td className="px-3 py-2 tabular-nums text-cyan">{r.score}</td>
                  <td className="px-3 py-2">{r.strikes ? <Tag tone="red">{r.strikes} strikes</Tag> : <Tag>clean</Tag>}</td>
                  <td className="flex flex-wrap gap-1.5 px-3 py-2">
                    <Button variant="ghost" className="!px-2 !py-1" onClick={() => setOpen(open === r.id ? null : r.id)}>Members</Button>
                    <Button variant="ghost" className="!px-2 !py-1" onClick={() => window.confirm(`New code for ${r.name}? The old code stops working.`) && actions.rotate.mutate(r.id)}>New code</Button>
                    <Button variant="ghost" className="!px-2 !py-1" onClick={() => {
                      const input = window.prompt(`New score for ${r.name} (now ${r.score}). Flags found later still add points.`, String(r.score));
                      const value = input === null || input.trim() === "" ? NaN : Number(input);
                      if (Number.isInteger(value) && value >= 0) actions.setScore.mutate({ id: r.id, score: value });
                      else if (input !== null) window.alert("Enter a whole number, 0 or more.");
                    }}>Set score</Button>
                    <Button variant="ghost" className="!px-2 !py-1" onClick={() => actions.clear.mutate(r.id)}>Clear cooldown</Button>
                    <Button variant="danger" className="!px-2 !py-1" onClick={() => window.confirm(`Delete ${r.name}? The team, its players, messages and flags are removed for good.`) && actions.deleteTeam.mutate(r.id)}>Delete</Button>
                    <Button variant="danger" className="!px-2 !py-1" onClick={() => window.confirm(`Reset ${r.name}? All messages, flags and hints are deleted.`) && actions.reset.mutate(r.id)}>Reset</Button>
                  </td>
                </tr>
              )).flatMap((row, i) => {
                const id = (overview.data ?? [])[i]?.id;
                return open === id && id ? [row, <MembersRow key={`${id}-m`} session={id} onRemove={(member) => actions.removeMember.mutate({ session: id, member })} />] : [row];
              })}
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
      <Credit />
    </main>
    </>
  );
}

function MembersRow({ session, onRemove }: { session: string; onRemove: (member: string) => void }) {
  const members = useTeamMembers(session);
  return (
    <tr className="border-t border-line bg-ink-850">
      <td colSpan={9} className="px-3 py-2">
        {(members.data ?? []).length === 0 ? <span className="text-xs text-muted">Nobody has entered yet.</span> : (
          <ul className="flex flex-wrap gap-2">
            {(members.data ?? []).map((m) => (
              <li key={m.id} className="flex items-center gap-2 rounded-full border border-line bg-ink-900 px-3 py-1 text-sm">
                {m.name}
                <button type="button" aria-label={`Remove ${m.name}`} className="text-red hover:underline" onClick={() => window.confirm(`Remove ${m.name} from the team?`) && onRemove(m.id)}>Remove</button>
              </li>
            ))}
          </ul>
        )}
      </td>
    </tr>
  );
}
