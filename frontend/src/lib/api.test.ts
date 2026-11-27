import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const store = new Map<string, string>();
beforeEach(() => {
  store.clear();
  vi.stubGlobal("sessionStorage", {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => void store.set(k, v),
    removeItem: (k: string) => void store.delete(k),
  });
  vi.stubGlobal("window", { dispatchEvent: vi.fn() });
});
afterEach(() => vi.unstubAllGlobals());

const reply = (status: number, body: unknown) =>
  vi.fn().mockResolvedValue({ ok: status < 400, status, json: async () => body });

describe("api client", () => {
  it("unwraps the success envelope and sends the bearer token", async () => {
    const { api, tokenStore } = await import("@/lib/api");
    tokenStore.set("tok123");
    const fetchMock = reply(200, { success: true, data: { hello: "world" }, error: null });
    vi.stubGlobal("fetch", fetchMock);
    await expect(api.get<{ hello: string }>("/api/x")).resolves.toEqual({ hello: "world" });
    const init = fetchMock.mock.calls[0][1] as RequestInit & { headers: Record<string, string> };
    expect(init.headers.Authorization).toBe("Bearer tok123");
  });

  it("throws ApiError with the server message", async () => {
    const { api, ApiError } = await import("@/lib/api");
    vi.stubGlobal("fetch", reply(409, { success: false, data: null, error: "Session was restarted" }));
    const err = (await api.post("/api/chat", {}).catch((e: unknown) => e)) as InstanceType<typeof ApiError>;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(409);
    expect(err.message).toBe("Session was restarted");
  });

  it("clears the token and signals on 401", async () => {
    const { api, tokenStore } = await import("@/lib/api");
    tokenStore.set("stale");
    vi.stubGlobal("fetch", reply(401, { success: false, data: null, error: "Not authenticated" }));
    await api.get("/api/progress").catch(() => undefined);
    expect(tokenStore.get()).toBeNull();
    expect((window.dispatchEvent as ReturnType<typeof vi.fn>)).toHaveBeenCalled();
  });

  it("survives a non-JSON error body", async () => {
    const { api } = await import("@/lib/api");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 502, json: async () => { throw new Error("bad"); } }));
    await expect(api.get("/api/x")).rejects.toThrow("Request failed (502)");
  });

  it("serialises JSON bodies", async () => {
    const { api } = await import("@/lib/api");
    const fetchMock = reply(200, { success: true, data: null, error: null });
    vi.stubGlobal("fetch", fetchMock);
    await api.post("/api/chat", { a: 1 });
    expect((fetchMock.mock.calls[0][1] as RequestInit).body).toBe('{"a":1}');
    expect((fetchMock.mock.calls[0][1] as RequestInit).method).toBe("POST");
  });
});
