import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { POST as createCase, GET as getCases } from "../app/api/cases/route";
import { GET as getCase, PATCH as updateCase } from "../app/api/cases/[id]/route";
import { POST as approveCase } from "../app/api/cases/[id]/approve/route";
import { POST as assignCase } from "../app/api/cases/[id]/assign/route";
import { GET as getEngineers } from "../app/api/engineers/route";
import { GET as getAnalysis } from "../app/api/ai/cases/[id]/analysis/route";
import { POST as postAnalyze } from "../app/api/ai/cases/[id]/analyze/route";
import { GET as getKnowledgeSearch } from "../app/api/knowledge/search/route";
import { GET as getKnowledgeDocument } from "../app/api/knowledge/documents/[documentId]/route";
import { GET as getCaseKnowledgeSearch } from "../app/api/knowledge/cases/[id]/search/route";

const authorization = "Bearer exact-keycloak-access-token";
let fetchMock: ReturnType<typeof vi.fn>;

function request(url: string, init: RequestInit = {}): Request {
  const headers = new Headers(init.headers);
  headers.set("authorization", authorization);
  return new Request(url, { ...init, headers });
}

function forwardedAuthorization(): string | null {
  const [, init] = fetchMock.mock.calls[0];
  return new Headers(init.headers).get("authorization");
}

beforeEach(() => {
  fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 200 }));
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => vi.unstubAllGlobals());

describe("proxy authorization", () => {
  it("forwards authorization for cases", async () => {
    await getCases(request("http://localhost/api/cases"));

    expect(forwardedAuthorization()).toBe(authorization);
  });

  it("forwards authorization when creating a case", async () => {
    await createCase(request("http://localhost/api/cases", {
      method: "POST",
      body: "{}",
    }));

    expect(forwardedAuthorization()).toBe(authorization);
  });

  it("forwards authorization when getting a case by ID", async () => {
    await getCase(request("http://localhost/api/cases/case-123"), {
      params: Promise.resolve({ id: "case-123" }),
    });

    expect(forwardedAuthorization()).toBe(authorization);
  });

  it("forwards authorization when updating a case by ID", async () => {
    await updateCase(request("http://localhost/api/cases/case-123", {
      method: "PATCH",
      body: "{}",
    }), {
      params: Promise.resolve({ id: "case-123" }),
    });

    expect(forwardedAuthorization()).toBe(authorization);
  });

  it("forwards authorization when approving a case", async () => {
    await approveCase(request("http://localhost/api/cases/case-123/approve", {
      method: "POST",
      body: "{}",
    }), {
      params: Promise.resolve({ id: "case-123" }),
    });

    expect(forwardedAuthorization()).toBe(authorization);
  });

  it("forwards authorization when assigning a case", async () => {
    await assignCase(request("http://localhost/api/cases/case-123/assign", {
      method: "POST",
      body: "{}",
    }), {
      params: Promise.resolve({ id: "case-123" }),
    });

    expect(forwardedAuthorization()).toBe(authorization);
  });

  it("forwards authorization for knowledge search", async () => {
    await getKnowledgeSearch(request("http://localhost/api/knowledge/search?q=runbook"));

    expect(forwardedAuthorization()).toBe(authorization);
    expect(String(fetchMock.mock.calls[0][0])).toMatch(/\/search\?q=runbook$/);
  });

  it("forwards knowledge search offset and X-Has-More", async () => {
    fetchMock.mockResolvedValueOnce(new Response("[]", {
      status: 200,
      headers: { "content-type": "application/json", "x-has-more": "true" },
    }));

    const response = await getKnowledgeSearch(
      request("http://localhost/api/knowledge/search?q=runbook&offset=10"),
    );

    expect(String(fetchMock.mock.calls[0][0])).toMatch(/\/search\?q=runbook&offset=10$/);
    expect(forwardedAuthorization()).toBe(authorization);
    expect(response.headers.get("x-has-more")).toBe("true");
  });

  it("forwards authorization when getting a knowledge result by ID", async () => {
    await getKnowledgeDocument(request("http://localhost/api/knowledge/documents/document-123"), {
      params: Promise.resolve({ documentId: "document-123" }),
    });

    expect(forwardedAuthorization()).toBe(authorization);
    expect(fetchMock.mock.calls[0][0]).toBe("http://localhost:8003/documents/document-123");
  });

  it("forwards authorization for case-specific knowledge search", async () => {
    await getCaseKnowledgeSearch(request("http://localhost/api/knowledge/cases/case-123/search"), {
      params: Promise.resolve({ id: "case-123" }),
    });

    expect(forwardedAuthorization()).toBe(authorization);
    expect(fetchMock.mock.calls[0][0]).toBe("http://localhost:8003/cases/case-123/search");
  });

  it("forwards authorization for AI analysis retrieval", async () => {
    await getAnalysis(request("http://localhost/api/ai/cases/case-123/analysis"), {
      params: Promise.resolve({ id: "case-123" }),
    });

    expect(forwardedAuthorization()).toBe(authorization);
  });

  it("forwards authorization for AI analysis", async () => {
    await postAnalyze(request("http://localhost/api/ai/cases/case-123/analyze"), {
      params: Promise.resolve({ id: "case-123" }),
    });

    expect(forwardedAuthorization()).toBe(authorization);
  });

  it("forwards authorization for engineers", async () => {
    await getEngineers(request("http://localhost/api/engineers"));

    expect(forwardedAuthorization()).toBe(authorization);
  });
});

describe.each([
  ["GET", "analysis", getAnalysis],
  ["POST", "analyze", postAnalyze],
] as const)("AI %s /%s proxy errors", (method, action, handler) => {
  it.each([
    [401, "Invalid or expired token"],
    [403, "Not allowed by a downstream service"],
    [404, "Case not found"],
    [502, "A new AI analysis could not be generated"],
    [503, "Analysis store is unavailable"],
    [504, "Gateway timeout"],
  ])("preserves upstream HTTP %i and its JSON error body", async (status, detail) => {
    fetchMock.mockResolvedValueOnce(Response.json({ detail }, { status }));

    const response = await handler(request(`http://localhost/api/ai/cases/case-123/${action}`, {
      method,
    }), { params: Promise.resolve({ id: "case-123" }) });

    expect(response.status).toBe(status);
    expect(response.headers.get("content-type")).toContain("application/json");
    expect(await response.json()).toEqual({ detail });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toMatch(new RegExp(`/cases/case-123/${action}$`));
    expect(init.method ?? "GET").toBe(method);
  });

  it("preserves non-JSON upstream errors", async () => {
    const body = "<html><body>Upstream temporarily unavailable</body></html>";
    fetchMock.mockResolvedValueOnce(new Response(body, {
      status: 502,
      headers: { "content-type": "text/html" },
    }));

    const response = await handler(request(`http://localhost/api/ai/cases/case-123/${action}`, {
      method,
    }), { params: Promise.resolve({ id: "case-123" }) });

    expect(response.status).toBe(502);
    expect(response.headers.get("content-type")).toBe("text/html");
    expect(await response.text()).toBe(body);
  });

  it("returns a safe 503 response when the upstream connection fails", async () => {
    fetchMock.mockRejectedValueOnce(new Error("private upstream connection details"));

    const response = await handler(request(`http://localhost/api/ai/cases/case-123/${action}`, {
      method,
    }), { params: Promise.resolve({ id: "case-123" }) });

    expect(response.status).toBe(503);
    expect(await response.json()).toEqual({ detail: "Analysis service is unavailable" });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
