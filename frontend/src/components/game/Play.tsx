"use client";

import { useRef, useState } from "react";
import { ApiError } from "@/lib/api";
import { holdApi, useChat, useHint, useMessages, useRefreshGame } from "@/lib/play";
import { Panel } from "@/components/ui/Panel";
import { Composer } from "@/components/game/Composer";
import { HoldDialog } from "@/components/game/HoldDialog";
import { Sidebar } from "@/components/game/Sidebar";
import { Timer } from "@/components/game/Timer";
import { useExamGuards } from "@/lib/guards";
import { Transcript, type Notice } from "@/components/game/Transcript";
import type { FoundFlag, PlayState, StartInfo, Telemetry } from "@/lib/types";

export function Play({ state, start }: { state: PlayState; start?: StartInfo }) {
  const messages = useMessages(true);
  const chat = useChat();
  const hint = useHint();
  const refresh = useRefreshGame();
  const [notices, setNotices] = useState<Notice[]>([]);
  const [reveals, setReveals] = useState<FoundFlag[]>([]);
  const [pending, setPending] = useState<string | null>(null);
  const [nonce, setNonce] = useState<string | null>(null);
  const seq = useRef(0);
  useExamGuards(true);

  const notice = (kind: Notice["kind"], text: string) => setNotices((n) => [...n.slice(-4), { id: ++seq.current, kind, text }]);
  const openHold = async () => {
    try {
      setNonce((await holdApi.issue()).nonce);
    } catch (e) {
      notice("error", e instanceof Error ? e.message : "Could not start the check");
    }
  };

  const send = async (text: string, telemetry: Telemetry): Promise<boolean> => {
    setPending(text);
    setNotices([]);
    try {
      const out = await chat.mutateAsync({ text, telemetry });
      if (out.new_flags.length) setReveals((r) => [...r, ...out.new_flags]);
      if (out.kind !== "reply") notice(out.kind, out.reply);
      return out.counted || out.kind === "reply";
    } catch (e) {
      if (e instanceof ApiError && e.status === 428) {
        void refresh();
        void openHold();
      } else notice("error", e instanceof Error ? e.message : "Something went wrong");
      return false;
    } finally {
      setPending(null);
    }
  };
  const askHint = () => hint.mutate(undefined, {
    onSuccess: (h) => notice(h.exhausted ? "closed" : "deflect", h.exhausted ? "No more hints for the current step." : h.cost === 0 ? "Hint used. It is free." : `Hint used (−${h.cost} points).`),
    onError: (e) => notice("error", e.message),
  });

  return (
    <div className="no-copy mx-auto grid h-full w-full max-w-[1400px] gap-3 p-3 lg:grid-cols-[minmax(0,1fr)_21rem] lg:gap-4 lg:p-4">
      <Panel id="chat" title="Channel · Yani" aside={<Timer state={state} />} className="min-h-[70dvh] lg:min-h-0">
        <Transcript greeting={start?.greeting ?? ""} messages={messages.data ?? []} notices={notices} reveals={reveals} pending={pending} />
        <Composer state={state} busy={chat.isPending} hintBusy={hint.isPending} onSend={send} onHint={askHint} onVerify={() => void openHold()} />
      </Panel>
      <Sidebar state={state} />
      {nonce ? (
        <HoldDialog nonce={nonce} onVerified={() => { setNonce(null); void refresh(); }} onCancel={() => setNonce(null)} onRetry={() => void openHold()} />
      ) : null}
    </div>
  );
}
