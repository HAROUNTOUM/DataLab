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
    <section aria-labelledby={`${id}-title`} className={`flex min-h-0 shrink-0 flex-col overflow-hidden rounded-lg border border-line bg-ink-900 ${className}`}>
      <header className="flex items-center justify-between gap-3 border-b border-line bg-ink-900 px-4 py-3">
        <h2 id={`${id}-title`} className="text-sm font-semibold text-text">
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
    <span className={`inline-block rounded-full border px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>
      {children}
    </span>
  );
}
