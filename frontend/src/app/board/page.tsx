"use client";

import { useBoard } from "@/lib/play";
import { percent } from "@/lib/format";
import { Tag } from "@/components/ui/Panel";
import { Credit } from "@/components/ui/Credit";
import { TopBar } from "@/components/game/TopBar";

/** Ranking board: read-only, team names only. Meant for a projector or a phone. */
export default function BoardPage() {
  const board = useBoard();
  const rows = board.data ?? [];
  return (
    <>
    <TopBar />
    <main id="main" className="mx-auto w-full max-w-5xl px-4 py-8">
      <header className="mb-6 flex flex-wrap items-baseline justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Leaderboard</h1>
          <p className="mt-1 text-sm text-muted">Teams ranked by score. Each finding is worth 100 points minus hints.</p>
        </div>
        <p className="flex items-center gap-2 text-xs text-muted" role="status">
          <span aria-hidden className="animate-pulse-dot inline-block size-2 rounded-full bg-green" /> live · every 5 seconds
        </p>
      </header>
      {board.isError ? (
        <p role="alert" className="border-l-2 border-l-red bg-red/[0.07] p-4 text-sm">{board.error.message}. If this board is for organizers only, sign in on the /admin page first.</p>
      ) : null}
      <div className="overflow-x-auto rounded-lg border border-line bg-ink-900">
        <table className="w-full text-left">
          <caption className="sr-only">Team ranking</caption>
          <thead className="bg-ink-850 text-xs font-medium text-muted">
            <tr>
              <th scope="col" className="px-4 py-3">#</th>
              <th scope="col" className="px-4 py-3">Team</th>
              <th scope="col" className="px-4 py-3">Findings</th>
              <th scope="col" className="px-4 py-3 text-right">Score</th>
              <th scope="col" className="px-4 py-3 text-right">Messages</th>
              <th scope="col" className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.name} className="border-t border-line">
                <td className="px-4 py-3 text-lg font-medium tabular-nums text-muted">{r.rank}</td>
                <td className="px-4 py-3 font-medium">{r.name}</td>
                <td className="px-4 py-3">
                  <span className="flex items-center gap-1.5" aria-label={`${r.flags} of ${r.flags_total} findings`}>
                    {Array.from({ length: r.flags_total }, (_, i) => (
                      <span key={i} className={`size-3 rounded-full ${i < r.flags ? "bg-green" : "bg-line"}`} />
                    ))}
                    <span className="ml-2 font-mono text-sm tabular-nums text-muted">{r.flags}/{r.flags_total}</span>
                  </span>
                </td>
                <td className="px-4 py-3 text-right text-lg font-semibold tabular-nums text-text">{r.score}</td>
                <td className="px-4 py-3 text-right text-sm tabular-nums text-muted">{r.messages_used} <span className="text-xs">({percent(r.messages_used, 30)}%)</span></td>
                <td className="px-4 py-3"><Tag tone={r.status === "active" ? "green" : "muted"}>{r.status}</Tag></td>
              </tr>
            ))}
            {rows.length === 0 && !board.isError ? (
              <tr><td colSpan={6} className="px-4 py-10 text-center text-muted">No teams yet.</td></tr>
            ) : null}
          </tbody>
        </table>
      </div>
      <Credit className="mt-6" />
    </main>
    </>
  );
}
