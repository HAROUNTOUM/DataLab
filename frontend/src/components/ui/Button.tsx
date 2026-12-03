import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "ghost" | "danger" | "onDark";

const styles: Record<Variant, string> = {
  primary: "bg-brand text-navy shadow-[0_1px_0_rgb(0_0_0/0.08)] hover:bg-[#00dcc0] active:translate-y-px disabled:bg-line disabled:text-muted disabled:shadow-none",
  ghost: "border border-line-strong bg-white text-text hover:border-cyan hover:text-cyan active:translate-y-px disabled:border-line disabled:text-muted",
  danger: "border border-red/50 bg-white text-red hover:bg-red/5 active:translate-y-px disabled:border-line disabled:text-muted",
  onDark: "border border-white/25 bg-white/5 text-white hover:border-brand hover:text-brand active:translate-y-px",
};

export function Button({
  variant = "primary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 rounded-full px-4 py-1.5 text-sm font-semibold transition-colors disabled:cursor-not-allowed ${styles[variant]} ${className}`}
    />
  );
}
