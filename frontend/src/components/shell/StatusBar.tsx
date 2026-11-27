import { percent } from "@/lib/format";
import type { Progress } from "@/lib/types";

const FLAG_TOTAL = 10;

export function StatusBar({ progress }: { progress?: Progress }) {
  const score = progress?.total_score ?? 0;
  const max = progress?.max_score ?? 1000;
  const flags = progress?.captured_levels.length ?? 0;
  const pct = percent(score, max);

  return (
    <footer className="border-t border-line bg-ink-900/95 px-4 py-2">
      <dl className="mx-auto flex max-w-[1500px] flex-wrap items-center gap-x-8 gap-y-1 font-mono text-[11px] uppercase tracking-[0.18em]">
        <div className="flex items-baseline gap-2">
          <dt className="text-muted">Score</dt>
          <dd className="text-sm text-text tabular-nums">
            {score} <span className="text-muted">/ {max}</span>
          </dd>
        </div>
        <div className="flex items-baseline gap-2">
          <dt className="text-muted">Flags</dt>
          <dd className="text-sm text-text tabular-nums">
            {flags} <span className="text-muted">/ {FLAG_TOTAL}</span>
          </dd>
        </div>
        <div className="flex min-w-48 flex-1 items-center gap-3">
          <dt className="text-muted">Progress</dt>
          <dd className="flex flex-1 items-center gap-3">
            <div
              role="progressbar"
              aria-valuenow={pct}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label="Investigation progress"
              className="h-1.5 flex-1 bg-line"
            >
              <div className="h-full origin-left bg-green transition-transform duration-500" style={{ transform: `scaleX(${pct / 100})` }} />
            </div>
            <span className="text-sm tabular-nums text-text">{pct}%</span>
          </dd>
        </div>
      </dl>
    </footer>
  );
}
