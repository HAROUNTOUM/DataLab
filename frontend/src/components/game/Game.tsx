"use client";

import { useState } from "react";
import { useAuth } from "@/lib/auth";
import { useSessionState, useStart } from "@/lib/play";
import { EnterCard } from "@/components/game/EnterCard";
import { KeysCard } from "@/components/game/KeysCard";
import { Play } from "@/components/game/Play";
import { Button } from "@/components/ui/Button";
import { TopBar } from "@/components/game/TopBar";
import { Walkthrough, walkthroughSeen } from "@/components/game/Walkthrough";

const Splash = ({ text }: { text: string }) => (
  <div className="grid flex-1 place-items-center text-xs text-muted" role="status">{text}</div>
);

/** Signed in but not on a team (an organizer removed this player, or an organizer account opened the home page). */
function NotOnATeam() {
  const { logout } = useAuth();
  return (
    <div className="mx-auto max-w-md space-y-4 px-5 py-16 text-center">
      <p role="status" className="text-base">You are not on a team. Enter your session code to join one.</p>
      <Button onClick={logout}>Enter a code</Button>
    </div>
  );
}

/** The whole player experience on one page: the state decides what is shown, not navigation. */
export function Game() {
  const { state: auth } = useAuth();
  const authed = auth === "authed";
  const start = useStart();
  const session = useSessionState(authed);
  const [help, setHelp] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const closeHelp = () => { setHelp(false); setDismissed(true); };
  // First time inside a session: show the practice run once (the dialog records that it was seen).
  const showHelp = help || (authed && Boolean(session.data) && !dismissed && !walkthroughSeen());

  if (auth === "loading") return <Splash text="Opening the lab…" />;
  if (!authed) {
    return (
      <div className="flex min-h-dvh flex-col"><TopBar /><main id="main" className="flex-1"><EnterCard start={start.data} /></main></div>
    );
  }
  if (session.isLoading) return <Splash text="Loading your session…" />;
  if (session.isError) return <Splash text={`Could not reach the lab: ${session.error.message}`} />;

  const state = session.data;
  const needsKeys = state !== null && state !== undefined && state.key_mode === "team_memory" && Object.keys(state.keys).length === 0;
  return (
    <div className="flex h-dvh flex-col">
      <TopBar session={state?.name} onHelp={() => setHelp(true)} />
      {showHelp ? <Walkthrough onClose={closeHelp} /> : null}
      <main id="main" className="min-h-0 flex-1 overflow-y-auto">
        {!state ? <NotOnATeam /> : needsKeys ? <KeysCard state={state} /> : <Play state={state} start={start.data} />}
      </main>
    </div>
  );
}
