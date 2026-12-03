"use client";

import { useState, type FormEvent } from "react";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";

/** The only password login in the system: organizers. Players use a session code. */
export function AdminLogin() {
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await login(email, password);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main id="main" className="mx-auto w-full max-w-sm px-5 py-16">
      <section aria-labelledby="admin-login" className="rounded-lg border border-line bg-ink-900 p-6">
        <h1 id="admin-login" className="mb-1 text-lg font-semibold">Organizer sign in</h1>
        <p className="mb-5 text-sm text-muted">Teams do not sign in here. They enter their session code on the home page.</p>
        <form onSubmit={onSubmit} className="space-y-4">
          <Field label="Email"><Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" /></Field>
          <Field label="Password"><Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" /></Field>
          {error ? <p role="alert" className="border-l-2 border-l-red bg-red/[0.07] p-3 text-sm">{error}</p> : null}
          <Button type="submit" className="w-full" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</Button>
        </form>
      </section>
    </main>
  );
}
