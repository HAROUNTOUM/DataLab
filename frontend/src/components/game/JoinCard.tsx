"use client";

import { useState, type FormEvent } from "react";
import { useCreateSession, useJoin } from "@/lib/play";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { Panel } from "@/components/ui/Panel";
import type { StartInfo } from "@/lib/types";

export function JoinCard({ start }: { start?: StartInfo }) {
  const join = useJoin();
  const create = useCreateSession();
  const [code, setCode] = useState("");
  const [name, setName] = useState("");

  const onJoin = (e: FormEvent) => {
    e.preventDefault();
    if (code.trim()) join.mutate(code.trim());
  };
  const onCreate = (e: FormEvent) => {
    e.preventDefault();
    if (name.trim()) create.mutate(name.trim());
  };

  return (
    <div className="mx-auto grid w-full max-w-3xl gap-4 px-4 py-10">
      <Panel id="join" title="Your team's session">
        <form onSubmit={onJoin} className="space-y-4 p-5">
          <p className="max-w-prose text-sm leading-relaxed text-muted">
            Your team shares one session: one conversation with Yani, one message budget of {start?.message_limit ?? 30}, one score. Enter the code your organizers or your teammate gave you.
          </p>
          <Field label="Session code">
            <Input
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
              placeholder="XXXX-XXXX"
              autoComplete="off"
              spellCheck={false}
              maxLength={16}
              className="text-lg"
            />
          </Field>
          {join.isError ? <p role="alert" className="text-sm text-red">{join.error.message}</p> : null}
          <Button type="submit" disabled={join.isPending || code.trim().length < 4}>
            {join.isPending ? "Joining…" : "Join session"}
          </Button>
        </form>
      </Panel>
      {start?.self_service ? (
        <Panel id="create" title="Or start a new session">
          <form onSubmit={onCreate} className="space-y-4 p-5">
            <Field label="Team name">
              <Input value={name} onChange={(e) => setName(e.target.value)} maxLength={60} autoComplete="off" />
            </Field>
            {create.isError ? <p role="alert" className="text-sm text-red">{create.error.message}</p> : null}
            <Button type="submit" variant="ghost" disabled={create.isPending || name.trim().length < 2}>
              Create session
            </Button>
          </form>
        </Panel>
      ) : null}
    </div>
  );
}
