"use client";

import { useState, type FormEvent } from "react";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import type { StartInfo } from "@/lib/types";

export function AuthCard({ start }: { start?: StartInfo }) {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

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
      <section aria-labelledby="auth" className="border border-line bg-ink-900 p-6">
        <h2 id="auth" className="mb-5 text-xs text-muted">
          {mode === "login" ? "Sign in" : "Create your account"}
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
            {busy ? "Working…" : mode === "login" ? "Sign in" : "Create account"}
          </Button>
        </form>
        <button
          type="button"
          onClick={() => {
            setMode(mode === "login" ? "register" : "login");
            setError(null);
          }}
          className="mt-4 text-xs text-muted underline-offset-4 hover:text-cyan hover:underline"
        >
          {mode === "login" ? "New here? Create an account" : "Already registered? Sign in"}
        </button>
      </section>
    </div>
  );
}
