import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "ghost" | "danger";

const styles: Record<Variant, string> = {
  primary:
    "bg-cyan text-ink-950 hover:bg-white active:translate-y-px disabled:bg-line-strong disabled:text-muted",
  ghost:
    "border border-line-strong text-text hover:border-cyan hover:text-cyan active:translate-y-px disabled:border-line disabled:text-muted",
  danger:
    "border border-red/60 text-red hover:bg-red/10 active:translate-y-px disabled:border-line disabled:text-muted",
};

export function Button({
  variant = "primary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 rounded-sm px-3.5 py-2 font-mono text-xs font-medium uppercase tracking-[0.12em] transition-colors disabled:cursor-not-allowed ${styles[variant]} ${className}`}
    />
  );
}
