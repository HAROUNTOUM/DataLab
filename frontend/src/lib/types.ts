export type ApiEnvelope<T> = { success: boolean; data: T | null; error: string | null };

export type Member = { id: string; name: string };
export type PlayState = {
  name: string;
  status: "active" | "closed";
  members: Member[];
  messages_used: number;
  message_limit: number;
  messages_left: number;
  flags_found: number;
  flags_total: number;
  score: number;
  cooldown_seconds: number;
  hold_required: boolean;
  challenge_closed: boolean;
  hint_costs: [number, number];
  extra: { size: number; cost: number; left: number };
  revealed: string[];
  solved: string[];
  timer_started: boolean;
  timer_running: boolean;
  elapsed_seconds: number;
};
export type StartInfo = {
  story: string;
  greeting: string;
  message_limit: number;
};
export type Msg = { id: number; role: "user" | "assistant" | "system"; sender: string; content: string; created_at: string };
export type FoundFlag = { level: string; flag: string; card_title: string; card_body: string };
export type ChatKind = "reply" | "deflect" | "warden" | "busy" | "closed" | "cooldown" | "unavailable" | "rephrase";
export type ChatOut = {
  kind: ChatKind;
  reply: string;
  counted: boolean;
  new_flags: FoundFlag[];
  cooldown_seconds: number;
  state: PlayState;
};
export type HintOut = { text: string | null; cost: number; tier: number; exhausted: boolean; score: number };
export type ModelStatus = { configured: boolean; host: string; model: string; has_key: boolean };
export type ModelTest = { ok: boolean; category: string; latency_ms: number };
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
};
export type ApiKeyRow = { id: number; name: string; prefix: string; created_at: string; last_used_at: string | null; revoked: boolean };
export type NewApiKey = { id: number; name: string; prefix: string; key: string };
export type Incident = { id: number; session_id: string; category: string; severity: number; action: string; detail: Record<string, unknown>; created_at: string };
export type Suspect = { participant_id: string; name: string; score: number; signals: { name: string; weight: number }[]; allowlisted: boolean; challenge: boolean };
export type Telemetry = {
  keystrokes: number;
  chars: number;
  pastes: number;
  copies: number;
  blurs: number;
  typing_ms: number;
  webdriver: boolean;
  trusted_events: number;
  pointer_moves: number;
};

