"use client";

import { useState, type FormEvent } from "react";
import { useLlmStatus, useTeam, useTeamMutations } from "@/lib/queries";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { Panel, Tag } from "@/components/ui/Panel";

export function TeamPanel() {
  const team = useTeam();
  const m = useTeamMutations();
  const llm = useLlmStatus(!!team.data);

  if (team.isLoading) return <p className="p-6 font-mono text-xs uppercase tracking-[0.2em] text-muted">Loading team…</p>;
  if (team.isError) return <p role="alert" className="m-6 text-sm text-red">{team.error.message}</p>;

  if (!team.data) {
    return (
      <div className="mx-auto grid max-w-4xl gap-4 p-4 md:grid-cols-2">
        <Panel id="create-team" title="Create a team">
          <SimpleForm
            label="Team name"
            placeholder="Team Alpha"
            action="Create team"
            pending={m.create.isPending}
            error={m.create.error?.message}
            onSubmit={(v) => m.create.mutate(v)}
            hint="You become the team admin and can add the team's own API key."
          />
        </Panel>
        <Panel id="join-team" title="Join with a code">
          <SimpleForm
            label="Join code"
            placeholder="Paste the code from your team admin"
            action="Join team"
            pending={m.join.isPending}
            error={m.join.error?.message}
            onSubmit={(v) => m.join.mutate(v)}
            hint="Members share the team's API key but can never see it."
          />
        </Panel>
      </div>
    );
  }

  const isAdmin = team.data.role === "admin";
  return (
    <div className="mx-auto grid max-w-4xl gap-4 p-4">
      <Panel id="team" title="Team" aside={<Tag tone={isAdmin ? "cyan" : "muted"}>{team.data.role}</Tag>}>
        <div className="flex flex-wrap items-end justify-between gap-4 p-4">
          <div>
            <p className="text-xl font-semibold">{team.data.name}</p>
            <p className="mt-1 text-sm text-muted">NEXUS uses your team&apos;s own API key for every conversation.</p>
          </div>
          {isAdmin && team.data.join_code ? <JoinCode code={team.data.join_code} /> : null}
        </div>
      </Panel>

      <Panel id="llm-key" title="LLM API key" aside={llm.data ? <KeyBadge status={llm.data} /> : null}>
        <div className="space-y-4 p-4">
          {llm.data ? (
            <p className="text-sm text-muted">
              {llm.data.configured
                ? `Configured${llm.data.last4 ? ` (ending ${llm.data.last4})` : ""} · model ${llm.data.model}`
                : "No key yet. NEXUS conversations are disabled until your team admin adds one (hints, status and flag checks still work)."}
            </p>
          ) : null}
          {isAdmin ? (
            <KeyForm
              saving={m.saveKey.isPending}
              error={m.saveKey.error?.message}
              onSave={(api_key, model) => m.saveKey.mutate({ api_key, ...(model ? { model } : {}) })}
              defaultModel={llm.data?.model}
            />
          ) : (
            <p className="text-sm text-muted">Only the team admin can change the key.</p>
          )}
          {isAdmin && llm.data?.configured ? (
            <div className="flex flex-wrap items-center gap-3 border-t border-line pt-4">
              <Button variant="ghost" onClick={() => m.testKey.mutate()} disabled={m.testKey.isPending}>
                {m.testKey.isPending ? "Testing…" : "Test key"}
              </Button>
              <Button variant="danger" onClick={() => window.confirm("Remove the team API key?") && m.removeKey.mutate()} disabled={m.removeKey.isPending}>
                Remove key
              </Button>
              <p role="status" aria-live="polite" className="text-sm">
                {m.testKey.data ? (
                  <span className={m.testKey.data.ok ? "text-green" : "text-red"}>{m.testKey.data.message}</span>
                ) : null}
                {m.testKey.isError ? <span className="text-red">{m.testKey.error.message}</span> : null}
              </p>
            </div>
          ) : null}
        </div>
      </Panel>
    </div>
  );
}

function KeyBadge({ status }: { status: { configured: boolean; source: string } }) {
  if (!status.configured) return <Tag tone="amber">no key</Tag>;
  return <Tag tone="green">{status.source === "dev_fallback" ? "dev key" : "key set"}</Tag>;
}

function JoinCode({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable: the code is still visible to copy by hand */
    }
  };
  return (
    <div>
      <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.2em] text-muted">Join code</p>
      <button onClick={copy} className="border border-line-strong px-3 py-1.5 font-mono text-sm hover:border-cyan" aria-label="Copy join code">
        {code} <span className="ml-2 text-[10px] text-cyan">{copied ? "copied" : "copy"}</span>
      </button>
    </div>
  );
}

function SimpleForm(props: {
  label: string;
  placeholder: string;
  action: string;
  hint: string;
  pending: boolean;
  error?: string;
  onSubmit: (value: string) => void;
}) {
  const [value, setValue] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (value.trim()) props.onSubmit(value.trim());
  };
  return (
    <form onSubmit={submit} className="space-y-3 p-4">
      <Field label={props.label} hint={props.hint}>
        <Input value={value} onChange={(e) => setValue(e.target.value)} placeholder={props.placeholder} autoComplete="off" />
      </Field>
      {props.error ? <p role="alert" className="text-sm text-red">{props.error}</p> : null}
      <Button type="submit" disabled={props.pending || !value.trim()}>
        {props.pending ? "Working…" : props.action}
      </Button>
    </form>
  );
}

function KeyForm({
  onSave,
  saving,
  error,
  defaultModel,
}: {
  onSave: (key: string, model: string) => void;
  saving: boolean;
  error?: string;
  defaultModel?: string;
}) {
  const [key, setKey] = useState("");
  const [model, setModel] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!key.trim()) return;
    onSave(key.trim(), model.trim());
    setKey("");
  };
  return (
    <form onSubmit={submit} className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
      <Field label="API key" hint="Write-only. It is encrypted on the server and never shown again.">
        <Input type="password" value={key} onChange={(e) => setKey(e.target.value)} autoComplete="off" spellCheck={false} placeholder="Paste your team's key" />
      </Field>
      <Field label="Model (optional)" hint={defaultModel ? `Default: ${defaultModel}` : undefined}>
        <Input value={model} onChange={(e) => setModel(e.target.value)} autoComplete="off" spellCheck={false} placeholder="Leave empty for the default" />
      </Field>
      <Button type="submit" disabled={saving || !key.trim()}>
        {saving ? "Saving…" : "Save key"}
      </Button>
      {error ? <p role="alert" className="text-sm text-red sm:col-span-3">{error}</p> : null}
    </form>
  );
}
