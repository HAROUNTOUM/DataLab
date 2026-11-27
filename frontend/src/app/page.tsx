"use client";

import { AppShell } from "@/components/shell/AppShell";
import { Investigation } from "@/components/Investigation";

export default function Home() {
  return (
    <AppShell>
      <Investigation />
    </AppShell>
  );
}
