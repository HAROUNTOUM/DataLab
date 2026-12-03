"use client";

import { useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { holdApi } from "@/lib/play";
import { Button } from "@/components/ui/Button";

const HOLD_MS = 2000;
const RADIUS = 44;
const CIRC = 2 * Math.PI * RADIUS;

/** Press and hold for 2 seconds. The server checks the elapsed time on its own clock. */
export function HoldDialog({ nonce, onVerified, onCancel, onRetry }: { nonce: string; onVerified: () => void; onCancel: () => void; onRetry: () => void }) {
  const [pressing, setPressing] = useState(false);
  const [message, setMessage] = useState("Press and hold the button for 2 seconds.");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const started = useRef(0);
  const trusted = useRef(true);

  const begin = (isTrusted: boolean) => {
    if (timer.current) return;
    trusted.current = isTrusted;
    started.current = performance.now();
    setPressing(true);
    setMessage("Keep holding…");
    timer.current = setTimeout(async () => {
      timer.current = null;
      setPressing(false);
      const hold_ms = Math.round(performance.now() - started.current);
      try {
        const res = await holdApi.verify({ nonce, hold_ms, trusted: trusted.current });
        if (res.ok) onVerified();
        else {
          setMessage("That did not count. Try again.");
          onRetry();
        }
      } catch {
        setMessage("Could not verify. Try again.");
        onRetry();
      }
    }, HOLD_MS);
  };
  const end = () => {
    if (timer.current) {
      clearTimeout(timer.current);
      timer.current = null;
      setPressing(false);
      setMessage("Too short. Press and hold for the full 2 seconds.");
    }
  };
  const onKeyDown = (e: KeyboardEvent) => {
    if ((e.key === " " || e.key === "Enter") && !e.repeat) {
      e.preventDefault();
      begin(e.isTrusted);
    }
  };
  const onKeyUp = (e: KeyboardEvent) => {
    if (e.key === " " || e.key === "Enter") end();
  };

  return (
    <div role="dialog" aria-modal="true" aria-labelledby="hold-title" className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4">
      <div className="w-full max-w-sm space-y-5 border border-line-strong bg-ink-900 p-6 text-center">
        <h2 id="hold-title" className="text-xs text-cyan">Quick check: are you there?</h2>
        <button
          type="button"
          aria-label="Press and hold for two seconds"
          onPointerDown={(e: PointerEvent<HTMLButtonElement>) => {
            // Keep the press with the button even if the finger or mouse drifts off the circle: leaving it is not letting go.
            try {
              e.currentTarget.setPointerCapture(e.pointerId);
            } catch {
              /* a pointer that cannot be captured still works while it stays inside */
            }
            begin(e.isTrusted);
          }}
          onPointerUp={end}
          onPointerCancel={end}
          onKeyDown={onKeyDown}
          onKeyUp={onKeyUp}
          onContextMenu={(e) => e.preventDefault()}
          className="relative mx-auto grid size-32 touch-none select-none place-items-center rounded-full border border-line-strong bg-ink-850 text-xs text-text hover:border-cyan"
        >
          <svg viewBox="0 0 100 100" className="absolute inset-0 -rotate-90" aria-hidden>
            <circle cx="50" cy="50" r={RADIUS} fill="none" stroke="var(--color-line)" strokeWidth="4" />
            <circle
              cx="50" cy="50" r={RADIUS} fill="none" stroke="var(--color-cyan)" strokeWidth="4" strokeLinecap="round"
              strokeDasharray={CIRC} strokeDashoffset={pressing ? 0 : CIRC}
              style={{ transition: pressing ? `stroke-dashoffset ${HOLD_MS}ms linear` : "none" }}
            />
          </svg>
          Hold
        </button>
        <p role="status" aria-live="polite" className="min-h-10 text-sm text-muted">{message}</p>
        <Button variant="ghost" onClick={onCancel}>Cancel</Button>
      </div>
    </div>
  );
}
