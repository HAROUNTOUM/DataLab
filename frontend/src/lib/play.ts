"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "@/lib/api";
import type {
  AdminRow, BoardRow, ChatOut, FoundFlag, HintOut, Incident, KeyOut, Msg, PlayState, StartInfo, Suspect, Telemetry,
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

export function useHint() {
  const refresh = useRefreshGame();
  return useMutation({ mutationFn: () => api.post<HintOut>("/api/play/hint"), onSuccess: () => void refresh() });
}

export function useTeamActions() {
  const refresh = useRefreshGame();
  const done = () => void refresh();
  return {
    connect: useMutation({
      mutationFn: (v: { provider: string; api_key: string }) => api.post<KeyOut>("/api/play/keys", v),
      onSuccess: done,
    }),
    disconnect: useMutation({ mutationFn: (provider: string) => api.del<{ keys: KeyOut["keys"] }>(`/api/play/keys/${provider}`), onSuccess: done }),
  };
}

export const holdApi = {
  issue: () => api.get<{ nonce: string; seconds: number }>("/api/play/hold"),
  verify: (v: { nonce: string; hold_ms: number; trusted: boolean }) => api.post<{ ok: boolean }>("/api/play/hold", v),
};

export const useBoard = () =>
  useQuery({ queryKey: keys.board, refetchInterval: 5000, queryFn: () => api.get<BoardRow[]>("/api/board"), retry: false });

export const useAdminOverview = (enabled: boolean) =>
  useQuery({ queryKey: [...keys.admin, "overview"], enabled, refetchInterval: 5000, retry: false, queryFn: () => api.get<AdminRow[]>("/api/play-admin/overview") });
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
    purge: useMutation({ mutationFn: (id: string) => api.post(`/api/play-admin/sessions/${id}/purge-keys`), onSuccess: done }),
    clear: useMutation({ mutationFn: (id: string) => api.post(`/api/play-admin/sessions/${id}/clear-cooldown`), onSuccess: done }),
    reset: useMutation({ mutationFn: (id: string) => api.post(`/api/play-admin/sessions/${id}/reset`), onSuccess: done }),
    allow: useMutation({ mutationFn: (id: string) => api.post(`/api/play-admin/suspicion/${id}/allowlist`), onSuccess: done }),
  };
}
