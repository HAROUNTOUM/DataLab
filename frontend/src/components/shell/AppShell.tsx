"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { useProgress, useSession } from "@/lib/queries";
import { StatusBar } from "@/components/shell/StatusBar";
import { TopBar } from "@/components/shell/TopBar";

export function AppShell({ children }: { children: ReactNode }) {
  const { state } = useAuth();
  const router = useRouter();
  const authed = state === "authed";
  const session = useSession(authed);
  const progress = useProgress(authed && !!session.data);

  useEffect(() => {
    if (state === "anon") router.replace("/login");
  }, [state, router]);

  if (!authed) {
    return (
      <div className="grid flex-1 place-items-center font-mono text-xs uppercase tracking-[0.3em] text-muted" role="status">
        Establishing secure channel…
      </div>
    );
  }

  return (
    <div className="flex h-dvh flex-col">
      <TopBar sessionId={session.data?.id} status={progress.data?.status ?? session.data?.status} />
      <main id="main" className="min-h-0 flex-1 overflow-y-auto">
        {children}
      </main>
      <StatusBar progress={progress.data} />
    </div>
  );
}
