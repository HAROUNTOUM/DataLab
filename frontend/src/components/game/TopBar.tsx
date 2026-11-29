"use client";

import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";

const NAV = "rounded-full px-3 py-1.5 text-sm text-muted hover:bg-ink-800 hover:text-text";

export function TopBar({ session, onHelp }: { session?: string; onHelp?: () => void }) {
  const { state, logout } = useAuth();
  return (
    <header className="border-b border-line bg-white">
      <div className="mx-auto flex h-14 max-w-[1400px] items-center gap-2 px-4">
        <Link href="/" className="mr-3 flex items-center gap-2.5" aria-label="PROTEUS home">
          <span aria-hidden className="grid size-7 place-items-center rounded-md bg-[#20beff] text-sm font-bold text-white">P</span>
          <span className="text-lg font-semibold tracking-tight text-text">Proteus</span>
        </Link>
        <nav aria-label="Main" className="flex items-center gap-1">
          <Link href="/" className="rounded-full bg-ink-800 px-3 py-1.5 text-sm font-medium text-text">Challenge</Link>
          <Link href="/board" target="_blank" className={NAV}>Leaderboard</Link>
          {onHelp ? <button type="button" onClick={onHelp} className={NAV}>How to play</button> : null}
        </nav>
        <div className="ml-auto flex items-center gap-3">
          {session ? <span className="hidden rounded-full border border-line px-3 py-1 text-xs font-medium text-muted sm:inline">{session}</span> : null}
          {state === "authed" ? <Button variant="ghost" onClick={logout}>Sign out</Button> : null}
        </div>
      </div>
    </header>
  );
}
