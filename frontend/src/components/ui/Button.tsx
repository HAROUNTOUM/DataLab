import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "ghost" | "danger";

const styles: Record<Variant, string> = {
  primary: "bg-cyan text-white hover:bg-[#096788] active:translate-y-px disabled:bg-line disabled:text-muted",
  ghost: "border border-line-strong bg-white text-cyan hover:bg-ink-850 active:translate-y-px disabled:border-line disabled:text-muted",
  danger: "border border-red/50 bg-white text-red hover:bg-red/5 active:translate-y-px disabled:border-line disabled:text-muted",
};

export function Button({
  variant = "primary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 rounded-full px-4 py-1.5 text-sm font-medium transition-colors disabled:cursor-not-allowed ${styles[variant]} ${className}`}
    />
  );
}
