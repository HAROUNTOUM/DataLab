export function percent(value: number, max: number): number {
  if (max <= 0) return 0;
  return Math.max(0, Math.min(100, Math.round((value / max) * 100)));
}

export function statusLabel(status: string | undefined): string {
  switch (status) {
    case "active":
      return "Investigation active";
    case "final_audit_available":
      return "Final audit open";
    case "completed":
      return "Case closed";
    default:
      return "Offline";
  }
}
