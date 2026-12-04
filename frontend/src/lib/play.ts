"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "@/lib/api";
import type {
  AdminRow, ApiKeyRow, BoardRow, ChatOut, FoundFlag, HintOut, Incident, ModelStatus, ModelTest, Msg, NewApiKey, PlayState, StartInfo, Suspect, Telemetry,
} from "@/lib/types";

export const keys = {
  start: ["start"] as const,
  state: ["state"] as const,
  messages: ["messages"] as const,
  flags: ["flags"] as const,
  board: ["board"] as const,
  admin: ["admin"] as const,
};

export const useStart = () => useQuery({ queryKey: keys.start, queryFn: () => api.get<StartInfo>("/api/play/start"), staleTime: Infinity });

/** `null` means this sign-in is not in a team (the API answers 404): for example an organizer removed them. */
export const useSessionState = (enabled: boolean) =>
  useQuery({
    queryKey: keys.state,
    enabled,
    refetchInterval: 8000,
    queryFn: async (): Promise<PlayState | null> => {
      try {
        return await api.get<PlayState>("/api/play/session");
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return null;
        throw error;
      }
    },
  });

export const useMessages = (enabled: boolean) =>
  useQuery({ queryKey: keys.messages, enabled, refetchInterval: 6000, queryFn: () => api.get<Msg[]>("/api/play/messages") });

export const useFlags = (enabled: boolean) =>
  useQuery({ queryKey: keys.flags, enabled, queryFn: () => api.get<FoundFlag[]>("/api/play/flags") });

export function useRefreshGame() {
  const qc = useQueryClient();
  return () => Promise.all([keys.state, keys.messages, keys.flags].map((k) => qc.invalidateQueries({ queryKey: k })));
}

export function useChat() {
  const qc = useQueryClient();
  const refresh = useRefreshGame();
  return useMutation({
    mutationFn: (v: { text: string; telemetry: Telemetry }) => api.post<ChatOut>("/api/play/chat", v),
    onSuccess: (out) => {
      qc.setQueryData(keys.state, out.state);
      void refresh();
    },
  });
}

export function useBuyMessages() {
  const qc = useQueryClient();
  const refresh = useRefreshGame();
  return useMutation({
    mutationFn: () => api.post<PlayState>("/api/play/messages/buy"),
    onSuccess: (state) => {
      qc.setQueryData(keys.state, state);
      void refresh();
    },
  });
}

export function useHint() {
  const refresh = useRefreshGame();
  return useMutation({ mutationFn: () => api.post<HintOut>("/api/play/hint"), onSuccess: () => void refresh() });
}

export const holdApi = {
  issue: () => api.get<{ nonce: string; seconds: number }>("/api/play/hold"),
  verify: (v: { nonce: string; hold_ms: number; trusted: boolean }) => api.post<{ ok: boolean }>("/api/play/hold", v),
};

export const useBoard = () =>
  useQuery({ queryKey: keys.board, refetchInterval: 5000, queryFn: () => api.get<BoardRow[]>("/api/board"), retry: false });

export const useAdminOverview = (enabled: boolean) =>
  useQuery({ queryKey: [...keys.admin, "overview"], enabled, refetchInterval: 5000, retry: false, queryFn: () => api.get<AdminRow[]>("/api/play-admin/overview") });
export const useModelStatus = (enabled: boolean) =>
  useQuery({ queryKey: [...keys.admin, "model"], enabled, retry: false, queryFn: () => api.get<ModelStatus>("/api/play-admin/model") });
export const useChallengeClosed = (enabled: boolean) =>
  useQuery({ queryKey: [...keys.admin, "closed"], enabled, retry: false, queryFn: () => api.get<{ closed: boolean }>("/api/play-admin/closed") });
export const useApiKeys = (enabled: boolean) =>
  useQuery({ queryKey: [...keys.admin, "api-keys"], enabled, retry: false, queryFn: () => api.get<ApiKeyRow[]>("/api/play-admin/api-keys") });
export const useIncidents = (enabled: boolean) =>
  useQuery({ queryKey: [...keys.admin, "incidents"], enabled, refetchInterval: 8000, retry: false, queryFn: () => api.get<Incident[]>("/api/play-admin/incidents") });
export const useSuspects = (enabled: boolean) =>
  useQuery({ queryKey: [...keys.admin, "suspects"], enabled, refetchInterval: 8000, retry: false, queryFn: () => api.get<Suspect[]>("/api/play-admin/suspicion") });

export const useTeamMembers = (session: string | null) =>
  useQuery({ queryKey: [...keys.admin, "members", session], enabled: session !== null, queryFn: () => api.get<{ id: string; name: string }[]>(`/api/play-admin/sessions/${session}/members`) });

export function useAdminActions() {
  const qc = useQueryClient();
  const done = () => void qc.invalidateQueries({ queryKey: keys.admin });
  return {
    create: useMutation({ mutationFn: (name: string) => api.post<{ id: string; name: string; code: string }>("/api/play-admin/sessions", { name }), onSuccess: done }),
    rotate: useMutation({ mutationFn: (id: string) => api.post<{ code: string }>(`/api/play-admin/sessions/${id}/rotate-code`), onSuccess: done }),
    removeMember: useMutation({ mutationFn: (v: { session: string; member: string }) => api.del(`/api/play-admin/sessions/${v.session}/members/${v.member}`), onSuccess: done }),
    bulk: useMutation({ mutationFn: (v: { count: number; prefix: string }) => api.post<{ name: string; code: string }[]>("/api/play-admin/sessions/bulk", v), onSuccess: done }),
    createKey: useMutation({ mutationFn: (name: string) => api.post<NewApiKey>("/api/play-admin/api-keys", { name }), onSuccess: done }),
    revokeKey: useMutation({ mutationFn: (id: number) => api.del(`/api/play-admin/api-keys/${id}`), onSuccess: done }),
    deleteTeam: useMutation({ mutationFn: (id: string) => api.del(`/api/play-admin/sessions/${id}`), onSuccess: done }),
    testModel: useMutation({ mutationFn: () => api.post<ModelTest>("/api/play-admin/model/test") }),
    clear: useMutation({ mutationFn: (id: string) => api.post(`/api/play-admin/sessions/${id}/clear-cooldown`), onSuccess: done }),
    reset: useMutation({ mutationFn: (id: string) => api.post(`/api/play-admin/sessions/${id}/reset`), onSuccess: done }),
    setScore: useMutation({ mutationFn: (v: { id: string; score: number }) => api.post(`/api/play-admin/sessions/${v.id}/score`, { score: v.score }), onSuccess: done }),
    setClosed: useMutation({ mutationFn: (closed: boolean) => api.post("/api/play-admin/closed", { closed }), onSuccess: done }),
    allow: useMutation({ mutationFn: (id: string) => api.post(`/api/play-admin/suspicion/${id}/allowlist`), onSuccess: done }),
  };
}
