import { afterEach, beforeEach, expect, it, vi } from "vitest";

const { getAccessToken } = vi.hoisted(() => ({
  getAccessToken: vi.fn(),
}));

vi.mock("../lib/keycloak", () => ({ getAccessToken }));

import { authenticatedFetch } from "../lib/authenticated-fetch";

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  vi.resetAllMocks();
  getAccessToken.mockResolvedValue("signed-access-token");
  fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 200 }));
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => vi.unstubAllGlobals());

it("sends the exact Keycloak bearer token and preserves caller headers", async () => {
  await authenticatedFetch("/api/cases", {
    headers: { "content-type": "application/json" },
  });

  const [, init] = fetchMock.mock.calls[0];
  const headers = new Headers(init.headers);
  expect(headers.get("authorization")).toBe("Bearer signed-access-token");
  expect(headers.get("content-type")).toBe("application/json");
});

it("does not make an API request when sign-in is missing", async () => {
  getAccessToken.mockRejectedValue(new Error("Sign in is required to continue."));

  await expect(authenticatedFetch("/api/cases")).rejects.toThrow("Sign in is required");
  expect(fetchMock).not.toHaveBeenCalled();
});
