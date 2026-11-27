"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { statusLabel } from "@/lib/format";
import { useRestartSession } from "@/lib/queries";
import { Button } from "@/components/ui/Button";

const NAV = [
  { href: "/", label: "Investigation" },
  { href: "/audit", label: "Final audit" },
  { href: "/team", label: "Team" },
];

export function TopBar({ sessionId, status }: { sessionId?: string; status?: string }) {
  const pathname = usePathname();
  const { logout } = useAuth();
  const restart = useRestartSession();

  const onRestart = () => {
    if (!sessionId) return;
    if (window.confirm("Restart the investigation? Your score and captured flags for this attempt are reset (history is kept).")) {
      restart.mutate(sessionId);
    }
  };

  return (
    <header className="border-b border-line bg-ink-900/90 backdrop-blur">
      <div className="mx-auto flex max-w-[1500px] flex-wrap items-center gap-x-6 gap-y-2 px-4 py-2.5">
        <Link href="/" className="flex items-baseline gap-2">
          <span className="font-mono text-sm font-semibold tracking-[0.32em] text-text">HEPATOSCAN</span>
          <span className="hidden font-mono text-[10px] uppercase tracking-[0.2em] text-muted sm:inline">case 03 · pipeline audit</span>
        </Link>

        <nav aria-label="Main navigation" className="order-3 flex w-full gap-1 sm:order-none sm:w-auto">
          {NAV.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`border-b-2 px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.18em] transition-colors ${
                  active ? "border-cyan text-cyan" : "border-transparent text-muted hover:text-text"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="ml-auto flex items-center gap-3">
          <p className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.18em] text-muted" role="status">
            <span aria-hidden className="animate-pulse-dot inline-block size-2 rounded-full bg-green" />
            <span className="text-green">NEXUS-07 online</span>
            <span className="hidden text-muted md:inline">· {statusLabel(status)}</span>
          </p>
          {sessionId ? (
            <Button variant="ghost" onClick={onRestart} disabled={restart.isPending} aria-label="Restart investigation">
              Restart
            </Button>
          ) : null}
          <Button variant="ghost" onClick={logout}>
            Sign out
          </Button>
        </div>
      </div>
    </header>
  );
}
