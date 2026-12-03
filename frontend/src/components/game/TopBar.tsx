"use client";

import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Logo } from "@/components/brand/Logo";

const NAV = "rounded-full px-3 py-1.5 text-sm text-white/70 transition-colors hover:bg-white/10 hover:text-white";

export function TopBar({ session, onHelp, leaveLabel = "Leave" }: { session?: string; onHelp?: () => void; leaveLabel?: string }) {
  const { state, logout } = useAuth();
  return (
    <header className="bg-navy text-white">
      <div className="mx-auto flex h-14 max-w-[1400px] items-center gap-2 px-4">
        <Link href="/" className="mr-2 flex items-center gap-3" aria-label="DataLab PROTEUS home">
          <Logo onDark />
          <span className="hidden h-5 w-px bg-white/20 sm:block" aria-hidden />
          <span className="hidden text-sm font-medium tracking-[0.18em] text-white/80 sm:block">PROTEUS</span>
        </Link>
        <nav aria-label="Main" className="ml-2 flex items-center gap-1">
          <Link href="/" className="rounded-full bg-white/10 px-3 py-1.5 text-sm font-medium text-white">Challenge</Link>
          <Link href="/board" target="_blank" className={NAV}>Leaderboard</Link>
          {onHelp ? <button type="button" onClick={onHelp} className={NAV}>How to play</button> : null}
        </nav>
        <div className="ml-auto flex items-center gap-3">
          {session ? <span className="hidden rounded-full border border-brand/40 bg-brand/10 px-3 py-1 text-xs font-medium text-brand sm:inline">{session}</span> : null}
          {state === "authed" ? <Button variant="onDark" onClick={logout}>{leaveLabel}</Button> : null}
        </div>
      </div>
      <div className="h-0.5 bg-gradient-to-r from-brand/0 via-brand to-brand/0" aria-hidden />
    </header>
  );
}
