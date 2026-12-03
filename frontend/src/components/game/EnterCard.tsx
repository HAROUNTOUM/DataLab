"use client";

import { useState, type FormEvent } from "react";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { Credit } from "@/components/ui/Credit";
import type { StartInfo } from "@/lib/types";

/** Home page for players: the team's session code and a display name are the whole login. */
export function EnterCard({ start, notice }: { start?: StartInfo; notice?: string }) {
  const { enter } = useAuth();
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await enter(code.trim(), name.trim());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto grid w-full max-w-5xl items-center gap-10 px-5 py-10 lg:grid-cols-[1.15fr_1fr]">
      <section aria-labelledby="intro" className="space-y-6">
        <p className="text-xs text-cyan">DATALAB · Challenge 03</p>
        <h1 id="intro" className="text-4xl font-semibold leading-[1.05] tracking-tight sm:text-6xl">
          PRO<span className="text-cyan">TEUS</span>
        </h1>
        <div className="max-w-md space-y-3 text-base leading-relaxed text-text/90">
          {(start?.story ?? "").split("\n\n").map((p) => (
            <p key={p}>{p}</p>
          ))}
        </div>
      </section>
      <section aria-labelledby="enter" className="rounded-lg border border-line bg-ink-900 p-6">
        <h2 id="enter" className="mb-1 text-lg font-semibold">Join your team</h2>
        <p className="mb-5 text-sm text-muted">Type the session code your organizers gave your team, and the name your teammates will see.</p>
        <form onSubmit={onSubmit} className="space-y-4">
          <Field label="Session code">
            <Input
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
              placeholder="ABCD-EFGH"
              required
              maxLength={16}
              autoComplete="off"
              autoCapitalize="characters"
              spellCheck={false}
              className="font-mono tracking-[0.15em]"
            />
          </Field>
          <Field label="Your name" hint="Come back any time with the same code and name to continue.">
            <Input value={name} onChange={(e) => setName(e.target.value)} required minLength={2} maxLength={40} autoComplete="nickname" />
          </Field>
          {notice ? <p role="status" className="border-l-2 border-l-amber bg-amber/[0.07] p-3 text-sm">{notice}</p> : null}
          {error ? <p role="alert" className="border-l-2 border-l-red bg-red/[0.07] p-3 text-sm">{error}</p> : null}
          <Button type="submit" className="w-full" disabled={busy || code.trim().length < 4 || name.trim().length < 2}>
            {busy ? "Entering…" : "Enter"}
          </Button>
        </form>
      </section>
      <Credit className="lg:col-span-2" />
    </div>
  );
}
