"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { BREAK_END, BREAK_START, isBreakTime } from "@/lib/breaktime";

function Mosque() {
  return (
    <svg viewBox="0 0 200 150" className="mosque h-32 w-44" role="img" aria-label="A mosque under a crescent moon">
      <g className="mosque-star" fill="currentColor">
        <circle cx="26" cy="26" r="2" style={{ animationDelay: "0s" }} />
        <circle cx="170" cy="20" r="2.2" style={{ animationDelay: "0.7s" }} />
        <circle cx="150" cy="52" r="1.6" style={{ animationDelay: "1.4s" }} />
        <circle cx="48" cy="58" r="1.6" style={{ animationDelay: "2.1s" }} />
      </g>
      <g className="mosque-crescent">
        <path d="M100 6a11 11 0 1 0 8 19 9 9 0 1 1-8-19z" fill="currentColor" />
      </g>
      <g className="mosque-body" fill="currentColor">
        <path d="M70 108V80a30 30 0 0 1 60 0v28z" className="mosque-dome" />
        <rect x="98" y="38" width="4" height="12" />
        <rect x="26" y="52" width="18" height="56" rx="2" />
        <path d="M26 52l9-18 9 18z" />
        <rect x="156" y="52" width="18" height="56" rx="2" />
        <path d="M156 52l9-18 9 18z" />
        <rect x="14" y="108" width="172" height="10" rx="2" />
      </g>
      <g className="mosque-windows" fill="var(--color-ink-900)">
        <path d="M92 108V92a8 8 0 0 1 16 0v16z" />
        <rect x="32" y="66" width="6" height="10" rx="3" />
        <rect x="162" y="66" width="6" height="10" rx="3" />
      </g>
      <g className="mosque-glow" fill="currentColor" opacity="0.35">
        <circle cx="35" cy="30" r="3" />
        <circle cx="165" cy="30" r="3" />
      </g>
    </svg>
  );
}

export function BreakGate() {
  const path = usePathname();
  const [onBreak, setOnBreak] = useState(false);

  useEffect(() => {
    const check = () => setOnBreak(isBreakTime());
    check();
    const timer = window.setInterval(check, 15_000);
    return () => window.clearInterval(timer);
  }, []);

  // Organizers keep their dashboard during the break.
  if (!onBreak || path.startsWith("/admin")) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm" role="alertdialog" aria-modal="true" aria-labelledby="break-title" aria-describedby="break-text">
      <div className="w-full max-w-md rounded-2xl border border-line bg-ink-900 p-8 text-center shadow-2xl">
        <div className="mosque-wrap mx-auto flex justify-center text-cyan">
          <Mosque />
        </div>
        <h2 id="break-title" className="mt-4 text-xl font-semibold">Break time</h2>
        <p id="break-text" className="mt-2 text-base text-muted">
          The challenge is paused between {BREAK_START.replace(":", "h")} and {BREAK_END.replace(":", "h")} (Algiers time) for lunch and prayer. Rest well, your team&apos;s progress is saved and the challenge reopens at {BREAK_END.replace(":", "h")}.
        </p>
        <Button className="mt-6" onClick={() => window.location.reload()}>Refresh</Button>
      </div>
    </div>
  );
}
