"use client";

import { useState, type FormEvent } from "react";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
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
    <>
      <section aria-labelledby="intro" className="hero-grid bg-navy text-white">
        <div className="mx-auto grid w-full max-w-6xl items-center gap-10 px-5 py-12 lg:grid-cols-[1.1fr_1fr] lg:py-16">
          <div className="space-y-6">
            <p className="inline-flex items-center gap-2 rounded-full border border-brand/40 bg-brand/10 px-3 py-1 text-xs font-medium tracking-[0.14em] text-brand">
              <span className="size-1.5 rounded-full bg-brand" aria-hidden /> DATALAB · CHALLENGE 03
            </p>
            <h1 id="intro" className="text-5xl font-semibold leading-[1.02] tracking-tight sm:text-7xl">
              PRO<span className="text-brand">TEUS</span>
            </h1>
            <p className="text-xl font-medium text-white/90">Interview Yani. Find out why the model failed.</p>
            <div className="max-w-lg space-y-3 text-base leading-relaxed text-white/70">
              {(start?.story ?? "").split("\n\n").map((p) => (
                <p key={p}>{p}</p>
              ))}
            </div>
          </div>
          <div aria-labelledby="enter" role="group" className="rounded-2xl border border-white/10 bg-white p-6 text-text shadow-[0_24px_60px_-20px_rgb(0_0_0/0.6)]">
            <h2 id="enter" className="mb-1 text-xl font-semibold">Join your team</h2>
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
                  className="font-mono text-base tracking-[0.2em]"
                />
              </Field>
              <Field label="Your name" hint="Come back any time with the same code and name to continue.">
                <Input value={name} onChange={(e) => setName(e.target.value)} required minLength={2} maxLength={40} autoComplete="nickname" />
              </Field>
              {notice ? <p role="status" className="border-l-2 border-l-amber bg-amber/[0.07] p-3 text-sm">{notice}</p> : null}
              {error ? <p role="alert" className="border-l-2 border-l-red bg-red/[0.07] p-3 text-sm">{error}</p> : null}
              <Button type="submit" className="w-full !py-2.5" disabled={busy || code.trim().length < 4 || name.trim().length < 2}>
                {busy ? "Entering…" : "Enter the lab"}
              </Button>
            </form>
          </div>
        </div>
      </section>

      <section aria-label="How it works" className="mx-auto w-full max-w-6xl px-5 py-10">
        <ol className="grid gap-4 sm:grid-cols-3">
          {[
            ["1", "Ask about a step", "Pick one step of the pipeline: the goal, the data, the features, the split, the results. Yani answers with what the team did."],
            ["2", "Explain what it means", "In your own words: the evidence, the cause and the consequence. Naming a term is not enough."],
            ["3", "Earn the flag", "Six findings, 30 messages for your whole team of up to 3. Plan your questions together."],
          ].map(([n, title, body]) => (
            <li key={n} className="rounded-xl border border-line bg-white p-5">
              <span className="mb-3 grid size-8 place-items-center rounded-full bg-navy text-sm font-semibold text-brand">{n}</span>
              <h3 className="font-semibold">{title}</h3>
              <p className="mt-1 text-sm leading-relaxed text-muted">{body}</p>
            </li>
          ))}
        </ol>
      </section>
    </>
  );
}
