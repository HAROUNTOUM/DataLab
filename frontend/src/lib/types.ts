export type ApiEnvelope<T> = { success: boolean; data: T | null; error: string | null };

export type KeyHealth = Record<string, { status: string; last_error: string | null }>;
export type Member = { id: string; name: string; role: "owner" | "member" };
export type PlayState = {
  name: string;
  role: "owner" | "member";
  status: "active" | "closed";
  code: string | null;
  members: Member[];
  messages_used: number;
  message_limit: number;
  messages_left: number;
  flags_found: number;
  flags_total: number;
  score: number;
  cooldown_seconds: number;
  key_mode: "dev_shared" | "team_memory";
  keys: KeyHealth;
  providers: string[];
  hold_required: boolean;
};
export type StartInfo = {
  story: string;
  greeting: string;
  message_limit: number;
  key_mode: "dev_shared" | "team_memory";
  providers: string[];
  self_service: boolean;
};
export type Msg = { id: number; role: "user" | "assistant" | "system"; sender: string; content: string; created_at: string };
export type FoundFlag = { level: string; flag: string; card_title: string; card_body: string };
export type ChatKind = "reply" | "deflect" | "warden" | "busy" | "closed" | "cooldown" | "unavailable" | "need_keys" | "rephrase";
export type ChatOut = {
  kind: ChatKind;
  reply: string;
  counted: boolean;
  new_flags: FoundFlag[];
  cooldown_seconds: number;
  state: PlayState;
};
export type HintOut = { text: string | null; cost: number; tier: number; exhausted: boolean; score: number };
export type KeyOut = { provider: string; ok: boolean; category: string; keys: KeyHealth };
export type BoardRow = {
  rank: number;
  name: string;
  flags: number;
  flags_total: number;
  score: number;
  messages_used: number;
  last_flag_at: string | null;
  status: string;
};
export type AdminRow = {
  id: string;
  rank: number;
  name: string;
  code: string;
  members: number;
  messages_used: number;
  message_limit: number;
  flags: number;
  score: number;
  status: string;
  strikes: number;
  cooldown_until: string | null;
  keys: KeyHealth;
};
export type Incident = { id: number; session_id: string; category: string; severity: number; action: string; detail: Record<string, unknown>; created_at: string };
export type Suspect = { participant_id: string; name: string; score: number; signals: { name: string; weight: number }[]; allowlisted: boolean; challenge: boolean };
export type Telemetry = {
  keystrokes: number;
  chars: number;
  pastes: number;
  typing_ms: number;
  webdriver: boolean;
  trusted_events: number;
  pointer_moves: number;
};

export type Participant = { id: string; email: string; display_name: string };
