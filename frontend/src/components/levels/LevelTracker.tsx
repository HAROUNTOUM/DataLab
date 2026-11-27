import { Panel, Tag } from "@/components/ui/Panel";
import type { Level } from "@/lib/types";

const DIFFICULTY_TONE = { Easy: "green", Medium: "amber", Hard: "red", Final: "cyan" } as const;

export function LevelTracker({ levels, currentLevel }: { levels: Level[] | undefined; currentLevel: number | undefined }) {
  return (
    <Panel id="levels" title="Case index" className="h-full" aside={<span className="font-mono text-[10px] text-muted">{levels?.length ?? 0} files</span>}>
      <ol className="scroll-thin min-h-0 flex-1 overflow-y-auto px-4 py-4">
        {(levels ?? []).map((level, index) => {
          const isCurrent = level.sequence_number === currentLevel && level.status !== "captured";
          const captured = level.status === "captured";
          const locked = level.status === "locked";
          const last = index === (levels?.length ?? 0) - 1;
          return (
            <li key={level.sequence_number} className="relative flex gap-3 pb-5" aria-current={isCurrent ? "step" : undefined}>
              {!last ? (
                <span aria-hidden className={`absolute left-[15px] top-8 h-[calc(100%-1.5rem)] w-px ${captured ? "bg-green/60" : "bg-line"}`} />
              ) : null}
              <span
                aria-hidden
                className={`z-10 grid size-8 shrink-0 place-items-center border font-mono text-xs ${
                  captured
                    ? "border-green bg-green/15 text-green"
                    : isCurrent
                      ? "border-cyan bg-cyan/10 text-cyan shadow-[0_0_0_3px_rgb(70_217_255_/_0.12)]"
                      : "border-dashed border-line-strong text-muted"
                }`}
              >
                {captured ? "✓" : String(level.sequence_number).padStart(2, "0")}
              </span>
              <div className={`min-w-0 ${locked ? "opacity-55" : ""}`}>
                <p className={`text-sm font-medium leading-snug ${isCurrent ? "text-cyan" : "text-text"}`}>
                  {level.title}
                </p>
                <p className="mt-1 flex flex-wrap items-center gap-2">
                  <Tag tone={DIFFICULTY_TONE[level.difficulty as keyof typeof DIFFICULTY_TONE] ?? "muted"}>{level.difficulty}</Tag>
                  <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
                    {captured ? `+${level.points} verified` : locked ? "sealed" : "open"}
                  </span>
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </Panel>
  );
}
