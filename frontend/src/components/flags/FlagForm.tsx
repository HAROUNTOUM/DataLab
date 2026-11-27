"use client";

import { useState, type FormEvent } from "react";
import { useSubmitFlag } from "@/lib/queries";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { Panel, Tag } from "@/components/ui/Panel";
import type { FlagResult } from "@/lib/types";

const VERDICT: Record<FlagResult["status"], { tone: "green" | "red" | "amber" | "muted"; text: string }> = {
  correct: { tone: "green", text: "Verified by the backend" },
  incorrect: { tone: "red", text: "Does not validate" },
  already_captured: { tone: "muted", text: "Already captured" },
  locked: { tone: "amber", text: "Investigation not open yet" },
};

export function FlagForm({ sessionId, level }: { sessionId: string | undefined; level: number | undefined }) {
  const [value, setValue] = useState("");
  const submit = useSubmitFlag(sessionId);

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const flag = value.trim();
    if (!flag || !sessionId || level === undefined) return;
    submit.mutate({ level, flag }, { onSuccess: (r) => r.status === "correct" && setValue("") });
  };
  const result = submit.data;
  const verdict = result ? VERDICT[result.status] : null;

  return (
    <Panel id="flag" title="Submit flag" aside={level ? <Tag tone="cyan">Level {String(level).padStart(2, "0")}</Tag> : null}>
      <form onSubmit={onSubmit} className="space-y-3 p-4">
        <Input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="DATALAB{…}"
          aria-label="Flag"
          autoComplete="off"
          spellCheck={false}
          maxLength={200}
          className="font-mono"
        />
        <Button type="submit" className="w-full" disabled={submit.isPending || !value.trim() || !sessionId}>
          {submit.isPending ? "Validating…" : "Validate flag"}
        </Button>
        <div role="status" aria-live="polite" className="min-h-5 text-sm">
          {submit.isError ? <p className="text-red">{submit.error.message}</p> : null}
          {result && verdict ? (
            <p className="flex items-center gap-2">
              <Tag tone={verdict.tone}>{result.status.replace("_", " ")}</Tag>
              <span className="text-muted">
                {verdict.text}
                {result.points_awarded ? ` · +${result.points_awarded} points` : ""}
              </span>
            </p>
          ) : null}
        </div>
        <p className="text-xs leading-relaxed text-muted">Flags are checked only by the server. Pasting one into the chat works too.</p>
      </form>
    </Panel>
  );
}
