import type { ReactNode } from "react";

export function Panel({
  title,
  aside,
  children,
  className = "",
  id,
}: {
  title: string;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
  id: string;
}) {
  return (
    <section aria-labelledby={`${id}-title`} className={`flex min-h-0 flex-col border border-line bg-ink-900/80 backdrop-blur-sm ${className}`}>
      <header className="flex items-center justify-between gap-3 border-b border-line bg-ink-850 px-4 py-2.5">
        <h2 id={`${id}-title`} className="font-mono text-[11px] font-medium uppercase tracking-[0.22em] text-muted">
          {title}
        </h2>
        {aside}
      </header>
      {children}
    </section>
  );
}

export function Tag({ children, tone = "muted" }: { children: ReactNode; tone?: "muted" | "cyan" | "green" | "amber" | "red" }) {
  const tones = {
    muted: "border-line-strong text-muted",
    cyan: "border-cyan/50 text-cyan",
    green: "border-green/50 text-green",
    amber: "border-amber/50 text-amber",
    red: "border-red/50 text-red",
  } as const;
  return (
    <span className={`inline-block border px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-[0.16em] ${tones[tone]}`}>
      {children}
    </span>
  );
}
