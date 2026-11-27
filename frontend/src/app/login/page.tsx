"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";

export default function LoginPage() {
  const { state, login, register } = useAuth();
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (state === "authed") router.replace("/");
  }, [state, router]);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === "login") await login(email, password);
      else await register(email, name, password);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main id="main" className="mx-auto grid min-h-dvh w-full max-w-5xl items-center gap-10 px-5 py-10 lg:grid-cols-[1.1fr_1fr]">
      <section aria-labelledby="intro" className="space-y-6">
        <p className="font-mono text-[11px] uppercase tracking-[0.35em] text-cyan">DATALAB School of AI · Béjaïa · Challenge 03</p>
        <h1 id="intro" className="font-mono text-4xl font-semibold leading-[1.05] tracking-tight sm:text-6xl">
          HEPATO<span className="text-cyan">SCAN</span>
        </h1>
        <p className="max-w-md text-lg leading-relaxed text-text/90">
          A hospital&apos;s liver-screening model reports <span className="font-mono text-amber">98%</span> accuracy. DR. NEXUS thinks that number is a lie, and needs an investigator to prove it.
        </p>
        <ul className="space-y-2 font-mono text-[11px] uppercase tracking-[0.16em] text-muted">
          <li>▸ nine hidden flaws in one ML pipeline</li>
          <li>▸ evidence-guided hints, never answers</li>
          <li>▸ educational exercise · not a medical tool</li>
        </ul>
      </section>

      <section aria-labelledby="auth" className="border border-line bg-ink-900/85 p-6 backdrop-blur-sm">
        <h2 id="auth" className="mb-5 font-mono text-[11px] uppercase tracking-[0.25em] text-muted">
          {mode === "login" ? "Resume your case file" : "Open a case file"}
        </h2>
        <form onSubmit={onSubmit} className="space-y-4">
          <Field label="Email">
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
          </Field>
          {mode === "register" ? (
            <Field label="Display name">
              <Input value={name} onChange={(e) => setName(e.target.value)} required maxLength={80} autoComplete="nickname" />
            </Field>
          ) : null}
          <Field label="Password" hint={mode === "register" ? "At least 10 characters." : undefined}>
            <Input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={mode === "register" ? 10 : 1}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
            />
          </Field>
          {error ? <p role="alert" className="border-l-2 border-l-red bg-red/[0.07] p-3 text-sm">{error}</p> : null}
          <Button type="submit" className="w-full" disabled={busy}>
            {busy ? "Authenticating…" : mode === "login" ? "Sign in" : "Create account"}
          </Button>
        </form>
        <button
          type="button"
          onClick={() => {
            setMode(mode === "login" ? "register" : "login");
            setError(null);
          }}
          className="mt-4 font-mono text-[11px] uppercase tracking-[0.18em] text-muted underline-offset-4 hover:text-cyan hover:underline"
        >
          {mode === "login" ? "New investigator? Create an account" : "Already registered? Sign in"}
        </button>
      </section>
    </main>
  );
}
