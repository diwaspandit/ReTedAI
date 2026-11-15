import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createCase } from "../lib/create-case";

vi.mock("@/lib/keycloak", () => ({
  getAccessToken: vi.fn().mockResolvedValue("test-token"),
}));

const fetchMock = vi.fn<typeof fetch>();
const input = { title: "VPN issue", description: "Cannot connect to VPN", priority: "high" };

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => vi.unstubAllGlobals());

describe("createCase connection", () => {
  it("sends only the agreed fields to the relative API and returns its ID", async () => {
    fetchMock.mockResolvedValue(Response.json({ id: "case-123", status: "open" }, { status: 201 }));
    const inputWithUiField = { ...input, uiOnly: true };

    await expect(createCase(inputWithUiField)).resolves.toEqual({ id: "case-123" });

    const [url, request] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/cases");
    expect(request?.method).toBe("POST");
    const headers = new Headers(request?.headers);
    expect(headers.get("content-type")).toBe("application/json");
    expect(headers.get("authorization")).toBe("Bearer test-token");
    expect(JSON.parse(String(request?.body))).toEqual(input);
  });

  it.each([
    [401, /permission/],
    [403, /permission/],
    [422, /case details/],
    [500, /Could not create/],
    [502, /Could not create/],
  ] as const)("reports HTTP %s without relying on an error response format", async (status, message) => {
    fetchMock.mockResolvedValue(new Response("upstream error", { status }));

    await expect(createCase(input)).rejects.toThrow(message);
  });

  it("reports an unavailable backend", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));

    await expect(createCase(input)).rejects.toThrow(/Could not reach/);
  });

  it.each([{}, { id: null }, { id: 123 }, { id: " " }])(
    "rejects an invalid success ID: %j",
    async (body) => {
      fetchMock.mockResolvedValue(Response.json(body, { status: 201 }));

      await expect(createCase(input)).rejects.toThrow(/Check the case list before trying again/);
    },
  );

  it("does not treat non-JSON success as a created case", async () => {
    fetchMock.mockResolvedValue(new Response("<html>proxy response</html>"));

    await expect(createCase(input)).rejects.toThrow(/unreadable response/);
  });
});
