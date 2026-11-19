import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import CaseDetailPage from "../app/cases/[id]/page";

const { useParams, refresh } = vi.hoisted(() => ({
  useParams: vi.fn(),
  refresh: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useParams,
  useRouter: () => ({ refresh }),
}));

vi.mock("@/lib/keycloak", () => ({
  getAccessToken: vi.fn().mockResolvedValue("test-token"),
}));

const firstCase = {
  id: "3f1d9b6e-0f7c-4a51-9a2e-1c0b8f6d2a44",
  title: "Checkout latency",
  description: "Checkout requests are slow.",
  priority: "high",
  status: "open",
  actions: [],
};
const secondCase = {
  ...firstCase,
  id: "a18d4c77-9b2e-4e31-b92e-f8c726bd10aa",
  title: "VPN disconnections",
  description: "Remote users lose their VPN connection.",
};
const firstAnalysis = {
  case_id: firstCase.id,
  causes: ["The checkout dependency is slow."],
  recommendations: [{ step: 1, text: "Check the checkout dependency." }],
  sources: [],
  source_model: "test-model",
  generated_at: "2026-01-01T00:00:00Z",
};
const secondAnalysis = {
  ...firstAnalysis,
  case_id: secondCase.id,
  causes: ["The VPN connection is unstable."],
  recommendations: [{ step: 1, text: "Check the VPN connection." }],
  generated_at: "2026-02-03T12:34:56Z",
};

type MockResponse = Response | (() => Promise<Response>);

const responseQueues = new Map<string, Array<() => Promise<Response>>>();
let fetchMock: ReturnType<typeof vi.fn>;

function requestKey(url: string, method: string) {
  return `${method.toUpperCase()} ${url}`;
}

function queueResponse(url: string, method: string, response: MockResponse) {
  const key = requestKey(url, method);
  const queue = responseQueues.get(key) ?? [];
  queue.push(() => Promise.resolve(typeof response === "function" ? response() : response));
  responseQueues.set(key, queue);
}

function queueCasePage(item: typeof firstCase, analysis: MockResponse) {
  queueResponse(`/api/cases/${item.id}`, "GET", Response.json(item));
  queueResponse(`/api/ai/cases/${item.id}/analysis`, "GET", analysis);
  queueResponse("/api/engineers", "GET", Response.json([]));
}

function readRequests(caseId: string) {
  return [
    requestKey(`/api/cases/${caseId}`, "GET"),
    requestKey(`/api/ai/cases/${caseId}/analysis`, "GET"),
    requestKey("/api/engineers", "GET"),
  ];
}

function expectRequests(expected: string[]) {
  const actual = fetchMock.mock.calls.map(([url, init]) =>
    requestKey(String(url), init?.method ?? "GET"),
  );
  expect(actual.sort()).toEqual([...expected].sort());
  for (const [url, init] of fetchMock.mock.calls) {
    expect(new Headers(init?.headers).get("authorization")).toBe("Bearer test-token");
    if (String(url).endsWith("/analysis")) {
      expect(init).toEqual(expect.objectContaining({ cache: "no-store" }));
    }
  }
  expect(refresh).not.toHaveBeenCalled();
}

function expectSavedTimestamp(timestamp: string) {
  const time = screen.getByText(/Last analyzed:/).querySelector("time");
  expect(time).toHaveAttribute("datetime", timestamp);
  expect(time).toHaveTextContent(new Date(timestamp).toLocaleString());
}

function expectOnlyReadRequests(caseIds: string[]) {
  expectRequests(caseIds.flatMap(readRequests));
}

beforeEach(() => {
  useParams.mockReturnValue({ id: firstCase.id });
  refresh.mockReset();
  responseQueues.clear();
  fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    const next = responseQueues.get(requestKey(url, method))?.shift();
    if (!next) {
      throw new Error(`Unexpected request: ${method} ${url}`);
    }
    return next();
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => vi.unstubAllGlobals());

describe("Case detail AI analysis navigation", () => {
  it("clears the previous case's analysis and reloads it on return using only read requests", async () => {
    queueCasePage(firstCase, Response.json(firstAnalysis));
    const { rerender } = render(<CaseDetailPage />);
    expect(await screen.findByText("Check the checkout dependency.")).toBeInTheDocument();

    let resolveSecondAnalysis!: (response: Response) => void;
    queueCasePage(secondCase, () => new Promise<Response>((resolve) => {
      resolveSecondAnalysis = resolve;
    }));
    useParams.mockReturnValue({ id: secondCase.id });
    rerender(<CaseDetailPage />);

    expect(screen.queryByText("Check the checkout dependency.")).not.toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: secondCase.title })).toBeInTheDocument();
    await waitFor(() => expect(resolveSecondAnalysis).toBeTypeOf("function"));
    expect(screen.getByText("Loading saved analysis…")).toBeInTheDocument();
    expect(screen.queryByText("The checkout dependency is slow.")).not.toBeInTheDocument();

    await act(async () => resolveSecondAnalysis(Response.json(secondAnalysis)));
    expect(await screen.findByText("Check the VPN connection.")).toBeInTheDocument();

    queueCasePage(firstCase, Response.json(firstAnalysis));
    useParams.mockReturnValue({ id: firstCase.id });
    rerender(<CaseDetailPage />);

    expect(screen.queryByText("Check the VPN connection.")).not.toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: firstCase.title })).toBeInTheDocument();
    expect(await screen.findByText("Check the checkout dependency.")).toBeInTheDocument();
    expect(screen.queryByText("The VPN connection is unstable.")).not.toBeInTheDocument();
    expectRequests([
      ...readRequests(firstCase.id),
      ...readRequests(secondCase.id),
      ...readRequests(firstCase.id),
    ]);
  });

  it("ignores a late saved-analysis response from the previous case without taking other actions", async () => {
    let resolveFirstAnalysis!: (response: Response) => void;
    queueCasePage(firstCase, () => new Promise<Response>((resolve) => {
      resolveFirstAnalysis = resolve;
    }));
    const { rerender } = render(<CaseDetailPage />);
    expect(await screen.findByRole("heading", { name: firstCase.title })).toBeInTheDocument();
    await waitFor(() => expect(resolveFirstAnalysis).toBeTypeOf("function"));

    queueCasePage(secondCase, Response.json(secondAnalysis));
    useParams.mockReturnValue({ id: secondCase.id });
    rerender(<CaseDetailPage />);
    expect(await screen.findByText("Check the VPN connection.")).toBeInTheDocument();

    await act(async () => resolveFirstAnalysis(Response.json(firstAnalysis)));

    expect(screen.getByRole("heading", { name: secondCase.title })).toBeInTheDocument();
    expect(screen.getByText("Check the VPN connection.")).toBeInTheDocument();
    expect(screen.queryByText("Check the checkout dependency.")).not.toBeInTheDocument();
    expect(screen.queryByText("The checkout dependency is slow.")).not.toBeInTheDocument();
    expectRequests([...readRequests(firstCase.id), ...readRequests(secondCase.id)]);
  });

  it("ignores a late explicit generation response after switching cases and sends no additional actions", async () => {
    queueCasePage(firstCase, Response.json(firstAnalysis));
    let resolveGeneration!: (response: Response) => void;
    const analyzeUrl = `/api/ai/cases/${firstCase.id}/analyze`;
    queueResponse(analyzeUrl, "POST", () => new Promise<Response>((resolve) => {
      resolveGeneration = resolve;
    }));
    const { rerender } = render(<CaseDetailPage />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Re-analyze" }));
    await waitFor(() => expect(resolveGeneration).toBeTypeOf("function"));

    queueCasePage(secondCase, Response.json(secondAnalysis));
    useParams.mockReturnValue({ id: secondCase.id });
    rerender(<CaseDetailPage />);
    expect(await screen.findByText("Check the VPN connection.")).toBeInTheDocument();

    await act(async () => resolveGeneration(Response.json({
      ...firstAnalysis,
      causes: ["A late checkout cause."],
      recommendations: [{ step: 1, text: "A late checkout recommendation." }],
    })));

    expect(screen.getByRole("heading", { name: secondCase.title })).toBeInTheDocument();
    expect(screen.getByText("Check the VPN connection.")).toBeInTheDocument();
    expect(screen.queryByText("A late checkout cause.")).not.toBeInTheDocument();
    expect(screen.queryByText("A late checkout recommendation.")).not.toBeInTheDocument();
    expectRequests([
      ...readRequests(firstCase.id),
      requestKey(analyzeUrl, "POST"),
      ...readRequests(secondCase.id),
    ]);
  });

  it("reloads saved analysis with its original timestamp after leaving and reopening a case", async () => {
    queueCasePage(firstCase, Response.json(firstAnalysis));
    const firstVisit = render(<CaseDetailPage />);

    expect(await screen.findByText(firstAnalysis.causes[0])).toBeInTheDocument();
    expectSavedTimestamp(firstAnalysis.generated_at);
    expectOnlyReadRequests([firstCase.id]);

    firstVisit.unmount();
    expectOnlyReadRequests([firstCase.id]);

    queueCasePage(firstCase, Response.json(firstAnalysis));
    render(<CaseDetailPage />);

    expect(await screen.findByText(firstAnalysis.causes[0])).toBeInTheDocument();
    expect(screen.getByText(firstAnalysis.recommendations[0].text)).toBeInTheDocument();
    expect(screen.getByText("AI-generated recommendations — unverified")).toBeInTheDocument();
    expectSavedTimestamp(firstAnalysis.generated_at);
    expectOnlyReadRequests([firstCase.id, firstCase.id]);
  });

  it("ignores a delayed saved-analysis response from an earlier visit after reopening the same case", async () => {
    let resolveEarlierAnalysis!: (response: Response) => void;
    const earlierResponse = new Promise<Response>((resolve) => {
      resolveEarlierAnalysis = resolve;
    });
    queueCasePage(firstCase, () => earlierResponse);
    const firstVisit = render(<CaseDetailPage />);

    await screen.findByText("Loading saved analysis…");
    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(
      `/api/ai/cases/${firstCase.id}/analysis`, expect.anything(),
    ));
    firstVisit.unmount();

    const latestAnalysis = {
      ...firstAnalysis,
      causes: ["The latest saved result after reopening."],
      generated_at: "2026-01-04T10:20:30Z",
    };
    queueCasePage(firstCase, Response.json(latestAnalysis));
    render(<CaseDetailPage />);
    await screen.findByText(latestAnalysis.causes[0]);

    await act(async () => {
      resolveEarlierAnalysis(Response.json(firstAnalysis));
      await earlierResponse;
    });

    expect(screen.getByText(latestAnalysis.causes[0])).toBeInTheDocument();
    expect(screen.queryByText(firstAnalysis.causes[0])).not.toBeInTheDocument();
    expectSavedTimestamp(latestAnalysis.generated_at);
    expectOnlyReadRequests([firstCase.id, firstCase.id]);
  });
});
