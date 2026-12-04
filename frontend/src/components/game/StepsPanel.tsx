import { Panel } from "@/components/ui/Panel";
import type { PlayState } from "@/lib/types";

/** The map of the project, in order. Only the steps: what each one shows is for the player to find out. */
export const STEPS: readonly { key: string; label: string; ask: string }[] = [
  { key: "problem", label: "The goal", ask: "What is the goal of the project? What kind of data did you have?" },
  { key: "data", label: "The data", ask: "How is the data spread across the protein families?" },
  { key: "features", label: "The features", ask: "What does the model actually receive as input?" },
  { key: "split", label: "The split", ask: "How was the data split into train and test?" },
  { key: "results", label: "The results", ask: "What accuracy did you get on training data and on new families?" },
  { key: "model", label: "The model", ask: "Which model did you use, and how was it set up?" },
];

export function StepsPanel({ state }: { state: PlayState }) {
  const asked = new Set(state.revealed);
  const next = STEPS.find((s) => !asked.has(s.key));
  return (
    <Panel id="steps" title="Steps of the project">
      <ol className="divide-y divide-line">
        {STEPS.map((s, i) => {
          const done = asked.has(s.key);
          const isNext = next?.key === s.key;
          return (
            <li key={s.key} className={`flex items-center gap-3 px-3 py-2 text-sm ${isNext ? "bg-cyan/[0.07]" : ""}`}>
              <span className={`grid size-5 shrink-0 place-items-center rounded-full text-xs font-medium ${done ? "bg-green text-on-accent" : isNext ? "bg-cyan text-on-accent" : "border border-line-strong text-muted"}`} aria-hidden>
                {done ? "✓" : i + 1}
              </span>
              <span className={done ? "text-muted" : "font-medium"}>{s.label}</span>
              <span className="ml-auto text-xs text-muted">{done ? "asked" : isNext ? "ask this next" : ""}</span>
            </li>
          );
        })}
      </ol>
      <p className="border-t border-line px-3 py-2.5 text-xs leading-relaxed text-muted">
        For each step: <strong className="text-text">1. Ask</strong> Yani about it, then <strong className="text-text">2. Explain</strong> in your own words what it shows.
        Any order works.
      </p>
    </Panel>
  );
}
