"use client";

import { useState, type FormEvent } from "react";
import { useAuditHistory, useProgress, useSession, useSubmitAudit } from "@/lib/queries";
import { Button } from "@/components/ui/Button";
import { TextArea } from "@/components/ui/Field";
import { Panel, Tag } from "@/components/ui/Panel";
import type { AuditCriterion } from "@/lib/types";

const MIN = 200;
const MAX = 8000;
const CHECKLIST = [
  "The nine vulnerabilities you found",
  "The correction for each one",
  "A corrected preprocessing and training pipeline",
  "Why the original ~98% accuracy was misleading",
  "An evaluation strategy suitable for clinical screening",
];

export function AuditPanel() {
  const session = useSession();
  const sid = session.data?.id;
  const progress = useProgress(!!sid);
  const history = useAuditHistory(sid);
  const submit = useSubmitAudit(sid);
  const [text, setText] = useState("");

  const status = progress.data?.status;
  const open = progress.data?.final_audit_available ?? false;
  const done = status === "completed";
  const remaining = submit.data?.attempts_remaining;

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (text.trim().length >= MIN) submit.mutate(text.trim());
  };

  // Never show the "sealed" state until progress is actually known (it flashes while the session loads).
  if (session.isPending || progress.isPending) return <p className="p-6 font-mono text-xs uppercase tracking-[0.2em] text-muted">Loading case file…</p>;

  return (
    <div className="mx-auto grid max-w-4xl gap-4 p-4">
      {done ? (
        <Panel id="closed" title="Case closed" aside={<Tag tone="green">accepted</Tag>}>
          <div className="p-5">
            <p className="text-2xl font-semibold">Audit accepted. {progress.data?.total_score} / {progress.data?.max_score}.</p>
            <p className="mt-2 max-w-prose text-sm leading-relaxed text-muted">
              You traced a 98% result back to leakage, corrupted measurements, contaminated preprocessing and an accuracy trap. Trust the evidence, not the accuracy score.
            </p>
          </div>
        </Panel>
      ) : !open ? (
        <Panel id="sealed" title="Final audit · sealed" aside={<Tag tone="amber">locked</Tag>}>
          <p className="p-5 text-sm leading-relaxed text-muted">
            The final audit opens once all nine vulnerabilities are captured. You have {progress.data?.captured_levels.length ?? 0} of 9 so far.
          </p>
        </Panel>
      ) : (
        <Panel id="audit" title="Final audit" aside={<Tag tone="cyan">open</Tag>}>
          <form onSubmit={onSubmit} className="space-y-4 p-4">
            <div>
              <p className="mb-2 font-mono text-[11px] uppercase tracking-[0.2em] text-muted">Your report should cover</p>
              <ul className="grid gap-1 text-sm sm:grid-cols-2">
                {CHECKLIST.map((item) => (
                  <li key={item} className="flex gap-2"><span aria-hidden className="text-cyan">▸</span>{item}</li>
                ))}
              </ul>
            </div>
            <TextArea
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={14}
              maxLength={MAX}
              aria-label="Audit report"
              placeholder="Write your technical audit here…"
              className="font-mono text-[13px] leading-relaxed"
            />
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className={`font-mono text-[11px] tabular-nums ${text.trim().length < MIN ? "text-amber" : "text-muted"}`}>
                {text.trim().length} / {MAX} characters (minimum {MIN})
                {remaining !== undefined ? ` · ${remaining} attempts left` : ""}
              </p>
              <Button type="submit" disabled={submit.isPending || text.trim().length < MIN}>
                {submit.isPending ? "NEXUS is assessing…" : "Submit audit"}
              </Button>
            </div>
            {submit.isError ? <p role="alert" className="border-l-2 border-l-red bg-red/[0.07] p-3 text-sm">{submit.error.message}</p> : null}
          </form>
        </Panel>
      )}

      {submit.data ? (
        <Result
          status={submit.data.status}
          criteria={submit.data.criteria}
          missing={submit.data.missing_levels}
        />
      ) : null}

      {history.data?.length ? (
        <Panel id="history" title="Earlier attempts">
          <ul className="divide-y divide-line">
            {history.data.map((s) => (
              <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-sm">
                <span className="font-mono text-xs text-muted">{new Date(s.created_at).toLocaleString()}</span>
                <Tag tone={s.status === "accepted" ? "green" : "red"}>{s.status}</Tag>
              </li>
            ))}
          </ul>
        </Panel>
      ) : null}
    </div>
  );
}

function Result({ status, criteria, missing }: { status: string; criteria: AuditCriterion[]; missing: number[] }) {
  const accepted = status === "accepted";
  return (
    <Panel id="result" title="Assessment" aside={<Tag tone={accepted ? "green" : "red"}>{status}</Tag>}>
      <div className="space-y-3 p-4" role="status" aria-live="polite">
        <ul className="space-y-2">
          {criteria.map((c) => (
            <li key={c.id} className="flex gap-3 text-sm">
              <span aria-hidden className={c.passed ? "text-green" : "text-red"}>{c.passed ? "✓" : "✗"}</span>
              <div>
                <p className="font-medium">{c.title}</p>
                {c.comment ? <p className="text-muted">{c.comment}</p> : null}
              </div>
            </li>
          ))}
        </ul>
        {missing.length ? (
          <p className="border-t border-line pt-3 text-sm text-amber">
            Not clearly covered in your report: levels {missing.join(", ")}. Mention each vulnerability and its fix explicitly.
          </p>
        ) : null}
      </div>
    </Panel>
  );
}
