export type ApiEnvelope<T> = { success: boolean; data: T | null; error: string | null };

export type Session = { id: string; current_level: number; total_score: number; status: string; started_at: string };
export type LevelStatus = "locked" | "unlocked" | "captured";
export type Level = {
  sequence_number: number;
  title: string;
  difficulty: string;
  description: string;
  points: number;
  is_final: boolean;
  status: LevelStatus;
};
export type Progress = {
  session_id: string;
  current_level: number;
  total_score: number;
  max_score: number;
  status: string;
  captured_levels: number[];
  final_audit_available: boolean;
};
export type FlagStatus = "correct" | "incorrect" | "already_captured" | "locked";
export type FlagResult = {
  status: FlagStatus;
  points_awarded: number;
  total_score: number;
  current_level: number;
  session_status: string;
};
export type ChatReply = { reply: string; kind: string; intent: string; flag_result: FlagResult | null };
export type ChatMessage = { role: "user" | "assistant"; content: string; created_at: string };
export type LeaderboardRow = { rank: number; display_name: string; total_score: number };

export type TeamInfo = { id: number; name: string; role: "admin" | "member"; join_code: string | null };
export type LlmStatus = { configured: boolean; last4: string | null; model: string; source: "team" | "dev_fallback" | "none" };
export type KeyCheck = { ok: boolean; category: string; message: string };

export type MemoryView = {
  investigations: {
    level: number;
    hypothesis: string | null;
    evidence_examined: string[];
    reasoning: string[];
    conclusion: string | null;
    flag_captured: boolean;
  }[];
  learning: { strengths: string[]; concepts_to_reinforce: string[]; misconceptions: string[] };
};

export type AuditCriterion = { id: string; title: string; passed: boolean; comment: string };
export type AuditResult = {
  submission_id: string;
  status: "accepted" | "rejected";
  criteria: AuditCriterion[];
  missing_levels: number[];
  points_awarded: number;
  total_score: number;
  attempts_remaining: number;
};
export type AuditSubmission = {
  id: string;
  status: string;
  created_at: string;
  criteria: AuditCriterion[];
  missing_levels: number[];
};
export type Participant = { id: string; email: string; display_name: string };
