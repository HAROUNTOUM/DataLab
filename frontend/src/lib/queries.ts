"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type {
  AuditResult,
  AuditSubmission,
  ChatMessage,
  ChatReply,
  FlagResult,
  KeyCheck,
  LeaderboardRow,
  Level,
  LlmStatus,
  MemoryView,
  Progress,
  Session,
  TeamInfo,
} from "@/lib/types";

export const keys = {
  session: ["session"] as const,
  progress: ["progress"] as const,
  levels: ["levels"] as const,
  chat: (sid: string) => ["chat", sid] as const,
  memory: ["memory"] as const,
  leaderboard: ["leaderboard"] as const,
  team: ["team"] as const,
  llm: ["llm-key"] as const,
  audits: (sid: string) => ["audits", sid] as const,
};

/** POST /api/sessions is idempotent (create or resume), so it is safe to treat as a query. */
export const useSession = (enabled = true) =>
  useQuery({ queryKey: keys.session, queryFn: () => api.post<Session>("/api/sessions"), staleTime: Infinity, enabled });

export const useProgress = (enabled: boolean) =>
  useQuery({ queryKey: keys.progress, queryFn: () => api.get<Progress>("/api/progress"), enabled });

export const useLevels = (enabled: boolean) =>
  useQuery({ queryKey: keys.levels, queryFn: () => api.get<Level[]>("/api/challenge/levels"), enabled });

export const useChatHistory = (sessionId: string | undefined) =>
  useQuery({
    queryKey: keys.chat(sessionId ?? ""),
    queryFn: () => api.get<ChatMessage[]>(`/api/chat/${sessionId}/messages`),
    enabled: !!sessionId,
  });

export const useMemoryView = (enabled: boolean) =>
  useQuery({ queryKey: keys.memory, queryFn: () => api.get<MemoryView>("/api/memory"), enabled });

export const useLeaderboard = (enabled: boolean) =>
  useQuery({ queryKey: keys.leaderboard, queryFn: () => api.get<LeaderboardRow[]>("/api/leaderboard"), enabled });

export function useRefreshProgress() {
  const qc = useQueryClient();
  return () =>
    Promise.all([keys.progress, keys.levels, keys.session, keys.leaderboard, keys.memory].map((k) => qc.invalidateQueries({ queryKey: k })));
}

export function useSendChat(sessionId: string | undefined) {
  const qc = useQueryClient();
  const refresh = useRefreshProgress();
  return useMutation({
    mutationFn: (message: string) => api.post<ChatReply>("/api/chat", { session_id: sessionId, message }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: keys.chat(sessionId ?? "") });
      await refresh();
    },
  });
}

export function useSubmitFlag(sessionId: string | undefined) {
  const qc = useQueryClient();
  const refresh = useRefreshProgress();
  return useMutation({
    mutationFn: (vars: { level: number; flag: string }) =>
      api.post<FlagResult>("/api/flags/submit", { session_id: sessionId, level: vars.level, flag: vars.flag }),
    onSuccess: async () => {
      await refresh();
      await qc.invalidateQueries({ queryKey: keys.chat(sessionId ?? "") });
    },
  });
}

export function useRestartSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (sessionId: string) => api.post<Session>(`/api/sessions/${sessionId}/restart`),
    onSuccess: () => qc.invalidateQueries(),
  });
}

export const useTeam = (enabled = true) =>
  useQuery({
    queryKey: keys.team,
    queryFn: async (): Promise<TeamInfo | null> => {
      try {
        return await api.get<TeamInfo>("/api/team");
      } catch (error) {
        if (error instanceof Error && "status" in error && (error as { status: number }).status === 404) return null;
        throw error;
      }
    },
    enabled,
  });

export const useLlmStatus = (enabled: boolean) =>
  useQuery({ queryKey: keys.llm, queryFn: () => api.get<LlmStatus>("/api/team/llm-key"), enabled });

export function useTeamMutations() {
  const qc = useQueryClient();
  const invalidate = () => Promise.all([qc.invalidateQueries({ queryKey: keys.team }), qc.invalidateQueries({ queryKey: keys.llm })]);
  return {
    create: useMutation({ mutationFn: (name: string) => api.post<TeamInfo>("/api/teams", { name }), onSuccess: invalidate }),
    join: useMutation({ mutationFn: (code: string) => api.post<TeamInfo>("/api/teams/join", { join_code: code }), onSuccess: invalidate }),
    saveKey: useMutation({
      mutationFn: (vars: { api_key: string; model?: string }) => api.put<LlmStatus>("/api/team/llm-key", vars),
      onSuccess: invalidate,
    }),
    removeKey: useMutation({ mutationFn: () => api.del<LlmStatus>("/api/team/llm-key"), onSuccess: invalidate }),
    testKey: useMutation({ mutationFn: () => api.post<KeyCheck>("/api/team/llm-key/test") }),
  };
}

export const useAuditHistory = (sessionId: string | undefined) =>
  useQuery({
    queryKey: keys.audits(sessionId ?? ""),
    queryFn: () => api.get<AuditSubmission[]>(`/api/final-audit/${sessionId}/submissions`),
    enabled: !!sessionId,
  });

export function useSubmitAudit(sessionId: string | undefined) {
  const qc = useQueryClient();
  const refresh = useRefreshProgress();
  return useMutation({
    mutationFn: (audit: string) => api.post<AuditResult>("/api/final-audit/submit", { session_id: sessionId, audit }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: keys.audits(sessionId ?? "") });
      await refresh();
    },
  });
}
