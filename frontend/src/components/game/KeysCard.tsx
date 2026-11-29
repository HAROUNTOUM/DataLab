"use client";

import { useState, type FormEvent } from "react";
import { useTeamActions } from "@/lib/play";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { Panel, Tag } from "@/components/ui/Panel";
import type { PlayState } from "@/lib/types";

const LABEL: Record<string, string> = { tokenrouter: "TokenRouter (primary)", groq: "Groq (fallback)" };

export function KeysCard({ state }: { state: PlayState }) {
  const { connect } = useTeamActions();
  const [values, setValues] = useState<Record<string, string>>({});
  const [result, setResult] = useState<Record<string, string>>({});

  const submit = (provider: string) => (e: FormEvent) => {
    e.preventDefault();
    const api_key = (values[provider] ?? "").trim();
    if (!api_key) return;
    connect.mutate(
      { provider, api_key },
      {
        onSuccess: (out) => setResult((r) => ({ ...r, [provider]: out.ok ? "connected" : out.category.replace("_", " ") })),
        onSettled: () => setValues((v) => ({ ...v, [provider]: "" })), // the key never stays in the page
      },
    );
  };

  return (
    <div className="mx-auto grid w-full max-w-3xl gap-4 px-4 py-10">
      <Panel id="keys" title="Connect your team's keys">
        <div className="space-y-5 p-5">
          <p className="max-w-prose text-sm leading-relaxed text-muted">
            Yani needs a free API key from your team. Create a <strong className="text-text">fresh free key just for this event</strong>, paste it once, and delete or rotate it afterwards. It stays in the server&apos;s memory only: never in a database, a file or a log. At least one key is needed; with both, the second is the fallback.
          </p>
          {state.providers.map((provider) => {
            const health = state.keys[provider];
            return (
              <form key={provider} onSubmit={submit(provider)} className="grid gap-3 border-t border-line pt-4 sm:grid-cols-[1fr_auto] sm:items-end">
                <Field label={LABEL[provider] ?? provider} hint={result[provider] && result[provider] !== "connected" ? `Not accepted: ${result[provider]}` : undefined}>
                  <Input
                    type="password"
                    value={values[provider] ?? ""}
                    onChange={(e) => setValues((v) => ({ ...v, [provider]: e.target.value }))}
                    autoComplete="off"
                    spellCheck={false}
                    placeholder={health ? "Connected. Paste a new key to replace it." : "Paste the key"}
                  />
                </Field>
                <div className="flex items-center gap-3">
                  {health ? <Tag tone="green">connected</Tag> : null}
                  <Button type="submit" disabled={connect.isPending || !(values[provider] ?? "").trim()}>
                    {connect.isPending ? "Checking…" : "Connect"}
                  </Button>
                </div>
              </form>
            );
          })}
          {connect.isError ? <p role="alert" className="text-sm text-red">{connect.error.message}</p> : null}
        </div>
      </Panel>
    </div>
  );
}
