"use client";

import { AppShell } from "@/components/shell/AppShell";
import { AuditPanel } from "@/components/audit/AuditPanel";

export default function AuditPage() {
  return (
    <AppShell>
      <AuditPanel />
    </AppShell>
  );
}
