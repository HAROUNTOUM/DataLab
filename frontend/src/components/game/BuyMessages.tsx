"use client";

import { Button } from "@/components/ui/Button";
import { useBuyMessages } from "@/lib/play";
import type { PlayState } from "@/lib/types";

/** Extra messages for points: the price and the count come from the server, so a change there shows here. */
export function BuyMessages({ state, emphasis = false }: { state: PlayState; emphasis?: boolean }) {
  const buy = useBuyMessages();
  const { size, cost, left } = state.extra;
  if (left <= 0 && !emphasis) return null;
  const poor = state.score < cost;
  const reason = left <= 0 ? "Your team has bought all the extra messages it can." : poor ? `You need at least ${cost} points.` : null;
  const ask = () => {
    if (window.confirm(`Buy ${size} more messages for ${cost} points? Your team's score goes down by ${cost}.`)) buy.mutate();
  };
  return (
    <div className={emphasis ? "flex flex-wrap items-center gap-3" : "space-y-1.5"}>
      <Button type="button" variant={emphasis ? "primary" : "ghost"} className={emphasis ? "!py-1.5" : "w-full !py-1.5"} disabled={buy.isPending || Boolean(reason)} onClick={ask}>
        {buy.isPending ? "Buying…" : `+${size} messages for −${cost} points`}
      </Button>
      {reason ? <p className="text-xs text-muted">{reason}</p> : <p className="text-xs text-muted">{left} purchase{left === 1 ? "" : "s"} left</p>}
      {buy.isError ? <p role="alert" className="text-xs text-red">{buy.error.message}</p> : null}
    </div>
  );
}
