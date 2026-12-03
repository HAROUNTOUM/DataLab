"use client";

import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { Logo } from "@/components/brand/Logo";

const NAV = "rounded-full px-3 py-1.5 text-sm text-muted hover:bg-ink-800 hover:text-text";

export function TopBar({ session, onHelp, leaveLabel = "Leave" }: { session?: string; onHelp?: () => void; leaveLabel?: string }) {
  const { state, logout } = useAuth();
  return (
    <header className="border-b border-line bg-ink-900">
      <div className="mx-auto flex h-14 max-w-[1400px] items-center gap-2 px-4">
        <Link href="/" className="mr-3 flex items-center gap-3" aria-label="DataLab PROTEUS home">
          <Logo />
          <span className="hidden h-5 w-px bg-line sm:block" aria-hidden />
          <span className="hidden text-sm font-semibold text-muted sm:block">Proteus</span>
        </Link>
        <nav aria-label="Main" className="flex items-center gap-1">
          <Link href="/" className="rounded-full bg-ink-800 px-3 py-1.5 text-sm font-medium text-text">Challenge</Link>
          <Link href="/board" target="_blank" className={NAV}>Leaderboard</Link>
          {onHelp ? <button type="button" onClick={onHelp} className={NAV}>How to play</button> : null}
        </nav>
        <div className="ml-auto flex items-center gap-3">
          {session ? <span className="hidden rounded-full border border-line px-3 py-1 text-xs font-medium text-muted sm:inline">{session}</span> : null}
          <ThemeToggle />
          {state === "authed" ? <Button variant="ghost" onClick={logout}>{leaveLabel}</Button> : null}
        </div>
      </div>
    </header>
  );
}
