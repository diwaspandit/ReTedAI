import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AIAnalysisPanel } from "../components/AIAnalysisPanel";
import { DiagnosisPanel } from "../components/DiagnosisPanel";

const CASE_ID = "3f1d9b6e-0f7c-4a51-9a2e-1c0b8f6d2a44";
const OTHER_CASE_ID = "a18d4c77-9b2e-4e31-b92e-f8c726bd10aa";
const SAVED_ANALYSIS_URL = (caseId: string) => `/api/ai/cases/${caseId}/analysis`;
const ANALYZE_URL = (caseId: string) => `/api/ai/cases/${caseId}/analyze`;
const APPROVE_URL = `/api/cases/${CASE_ID}/approve`;

type MockResponse = Response | (() => Promise<Response>);

const responseQueues = new Map<string, Array<() => Promise<Response>>>();
let fetchMock: ReturnType<typeof vi.fn>;

vi.mock("@/lib/keycloak", () => ({
  getAccessToken: vi.fn().mockResolvedValue("test-token"),
}));

function requestKey(url: string, method: string) {
  return `${method.toUpperCase()} ${url}`;
}

function queueResponse(url: string, method: string, response: MockResponse) {
  const key = requestKey(url, method);
  const queue = responseQueues.get(key) ?? [];
  queue.push(() => Promise.resolve(typeof response === "function" ? response() : response));
  responseQueues.set(key, queue);
}

function queueMissingAnalysis(caseId = CASE_ID) {
  queueResponse(
    SAVED_ANALYSIS_URL(caseId),
    "GET",
    Response.json({ detail: "No analysis yet" }, { status: 404 }),
  );
}

const savedAnalysis = {
  case_id: CASE_ID,
  causes: ["A recent deployment changed a dependency."],
  recommendations: [{ step: 1, text: "Review the latest deployment." }],
  sources: [],
  source_model: "test-model",
  generated_at: "2026-01-01T00:00:00Z",
};

beforeEach(() => {
  responseQueues.clear();
  fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    const queue = responseQueues.get(requestKey(url, method));
    const next = queue?.shift();
    if (!next) {
      throw new Error(`Unexpected request: ${method} ${url}`);
    }
    return next();
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => vi.unstubAllGlobals());

describe("AI analysis panel", () => {
  it("loads saved analysis without generating or taking another case action", async () => {
    queueResponse(SAVED_ANALYSIS_URL(CASE_ID), "GET", Response.json(savedAnalysis));
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(await screen.findByText("AI-generated recommendations — unverified")).toBeInTheDocument();
    expect(screen.getByText("A recent deployment changed a dependency.")).toBeInTheDocument();
    expect(screen.getByText("Review the latest deployment.")).toBeInTheDocument();
    expect(screen.getByText(/Last analyzed:/)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith(
      SAVED_ANALYSIS_URL(CASE_ID),
      expect.objectContaining({ cache: "no-store" }),
    );
    expect(fetchMock.mock.calls[0][0]).not.toMatch(/\/analyze|\/approve|automation/i);
  });

  it("reloads saved analysis with its original timestamp when reopening the same case without taking other actions", async () => {
    queueResponse(SAVED_ANALYSIS_URL(CASE_ID), "GET", Response.json(savedAnalysis));
    const { unmount } = render(<AIAnalysisPanel caseId={CASE_ID} />);
    const originalTimestamp = new Date(savedAnalysis.generated_at).toLocaleString();

    expect(await screen.findByText("Review the latest deployment.")).toBeInTheDocument();
    const firstTimestamp = screen.getByText(/Last analyzed:/).querySelector("time");
    expect(firstTimestamp).toHaveAttribute("dateTime", savedAnalysis.generated_at);
    expect(firstTimestamp).toHaveTextContent(originalTimestamp);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    unmount();
    expect(screen.queryByText("Review the latest deployment.")).not.toBeInTheDocument();

    queueResponse(SAVED_ANALYSIS_URL(CASE_ID), "GET", Response.json(savedAnalysis));
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(await screen.findByText("Review the latest deployment.")).toBeInTheDocument();
    const reopenedTimestamp = screen.getByText(/Last analyzed:/).querySelector("time");
    expect(reopenedTimestamp).toHaveAttribute("dateTime", savedAnalysis.generated_at);
    expect(reopenedTimestamp).toHaveTextContent(originalTimestamp);
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls.map(([url, init]) =>
      requestKey(String(url), init?.method ?? "GET"),
    )).toEqual([
      requestKey(SAVED_ANALYSIS_URL(CASE_ID), "GET"),
      requestKey(SAVED_ANALYSIS_URL(CASE_ID), "GET"),
    ]);
  });

  it("identifies local fallback guidance distinctly", async () => {
    queueResponse(
      SAVED_ANALYSIS_URL(CASE_ID),
      "GET",
      Response.json({ ...savedAnalysis, source_model: "local" }),
    );
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(await screen.findByText("Generic local guidance — not AI generated")).toBeInTheDocument();
    expect(screen.queryByText("AI-generated recommendations — unverified")).not.toBeInTheDocument();
  });

  it("shows loading saved analysis separately from generating", async () => {
    let resolveSavedAnalysis!: (response: Response) => void;
    queueResponse(
      SAVED_ANALYSIS_URL(CASE_ID),
      "GET",
      () => new Promise<Response>((resolve) => {
        resolveSavedAnalysis = resolve;
      }),
    );
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(screen.getByRole("status")).toHaveTextContent("Loading saved analysis");
    expect(screen.queryByText("Generating analysis…")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Analyze with AI" })).toBeDisabled();
    expect(screen.getByRole("region", { name: "AI analysis" })).toHaveAttribute("aria-busy", "true");
    expect(screen.queryByText(/No analysis yet/)).not.toBeInTheDocument();

    await waitFor(() => expect(resolveSavedAnalysis).toBeTypeOf("function"));
    resolveSavedAnalysis(Response.json({ detail: "No analysis yet" }, { status: 404 }));
    expect(await screen.findByText(/No analysis yet/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Analyze with AI" })).toBeEnabled();
    expect(screen.getByRole("region", { name: "AI analysis" })).toHaveAttribute("aria-busy", "false");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it.each([
    [401, "Your session has expired or is not authenticated"],
    [403, "You do not have permission to view this case's saved analysis"],
    [404, "This case could not be found"],
    [503, "The saved-analysis service is unavailable"],
  ])("distinguishes retrieval HTTP %i from missing analysis", async (status, message) => {
    queueResponse(
      SAVED_ANALYSIS_URL(CASE_ID),
      "GET",
      Response.json({ detail: "Case not found" }, { status }),
    );
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(screen.getByRole("button", { name: "Retry loading saved analysis" })).toBeInTheDocument();
    expect(screen.queryByText(/No analysis yet/)).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["network failure", () => Promise.reject(new Error("private connection details")), "Could not reach the saved-analysis service"],
    ["invalid JSON", async () => new Response("not JSON"), "returned an invalid response"],
    ["invalid analysis data", async () => Response.json({ ...savedAnalysis, recommendations: [{ step: "one", text: "Review the latest deployment." }] }), "returned an invalid response"],
    ["invalid timestamp", async () => Response.json({ ...savedAnalysis, generated_at: "invalid" }), "returned an invalid response"],
    ["wrong case ID", async () => Response.json({ ...savedAnalysis, case_id: OTHER_CASE_ID }), "returned an invalid response"],
  ] as const)("handles retrieval %s without displaying an empty or incorrect result", async (_name, response, message) => {
    queueResponse(SAVED_ANALYSIS_URL(CASE_ID), "GET", response);
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(screen.getByRole("button", { name: "Retry loading saved analysis" })).toBeInTheDocument();
    expect(screen.queryByText(/No analysis yet/)).not.toBeInTheDocument();
    expect(screen.queryByText(savedAnalysis.causes[0])).not.toBeInTheDocument();
    expect(screen.getByRole("alert")).not.toHaveTextContent("private connection details");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it.each([200, 503])("ignores a late retrieval HTTP %i response after switching cases", async (status) => {
    let resolveFirstCase!: (response: Response) => void;
    queueResponse(
      SAVED_ANALYSIS_URL(CASE_ID),
      "GET",
      () => new Promise<Response>((resolve) => {
        resolveFirstCase = resolve;
      }),
    );
    queueResponse(
      SAVED_ANALYSIS_URL(OTHER_CASE_ID),
      "GET",
      Response.json({
        ...savedAnalysis,
        case_id: OTHER_CASE_ID,
        causes: ["Analysis for the selected case."],
      }),
    );

    const { rerender } = render(<AIAnalysisPanel key={CASE_ID} caseId={CASE_ID} />);
    await waitFor(() => expect(resolveFirstCase).toBeTypeOf("function"));
    rerender(<AIAnalysisPanel key={OTHER_CASE_ID} caseId={OTHER_CASE_ID} />);

    expect(await screen.findByText("Analysis for the selected case.")).toBeInTheDocument();
    await act(async () => {
      resolveFirstCase(Response.json(status === 200 ? savedAnalysis : { detail: "Unavailable" }, { status }));
    });
    expect(screen.queryByText("A recent deployment changed a dependency.")).not.toBeInTheDocument();
    expect(screen.getByText("Analysis for the selected case.")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it.each([200, 502])("ignores a late generation HTTP %i response after switching cases", async (status) => {
    queueMissingAnalysis(CASE_ID);
    let resolveGeneration!: (response: Response) => void;
    queueResponse(
      ANALYZE_URL(CASE_ID),
      "POST",
      () => new Promise<Response>((resolve) => {
        resolveGeneration = resolve;
      }),
    );
    queueResponse(
      SAVED_ANALYSIS_URL(OTHER_CASE_ID),
      "GET",
      Response.json({
        ...savedAnalysis,
        case_id: OTHER_CASE_ID,
        causes: ["Analysis for the selected case."],
      }),
    );

    const { rerender } = render(<AIAnalysisPanel key={CASE_ID} caseId={CASE_ID} />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Analyze with AI" }));
    await waitFor(() => expect(resolveGeneration).toBeTypeOf("function"));

    rerender(<AIAnalysisPanel key={OTHER_CASE_ID} caseId={OTHER_CASE_ID} />);
    expect(await screen.findByText("Analysis for the selected case.")).toBeInTheDocument();

    await act(async () => {
      resolveGeneration(Response.json(status === 200 ? savedAnalysis : { detail: "Unavailable" }, { status }));
    });
    expect(screen.queryByText("A recent deployment changed a dependency.")).not.toBeInTheDocument();
    expect(screen.getByText("Analysis for the selected case.")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("clicking Analyze posts to the case analysis endpoint", async () => {
    queueMissingAnalysis();
    queueResponse(ANALYZE_URL(CASE_ID), "POST", Response.json(savedAnalysis));
    render(<AIAnalysisPanel caseId={CASE_ID} />);
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: /analyze/i }));

    expect(fetchMock).toHaveBeenCalledWith(
      ANALYZE_URL(CASE_ID),
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("displays returned causes, numbered steps in order, and the generation timestamp", async () => {
    const generatedAt = "2026-02-03T12:34:56Z";
    queueMissingAnalysis();
    queueResponse(
      ANALYZE_URL(CASE_ID),
      "POST",
      Response.json({
        ...savedAnalysis,
        causes: [
          "A recent deployment changed a dependency.",
          "The upstream service is unavailable.",
        ],
        recommendations: [
          { step: 1, text: "Review the latest deployment." },
          { step: 2, text: "Check upstream service health." },
        ],
        sources: ["runbook-1"],
        generated_at: generatedAt,
      }),
    );
    render(<AIAnalysisPanel caseId={CASE_ID} />);
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: /analyze/i }));

    expect(await screen.findByText("A recent deployment changed a dependency.")).toBeInTheDocument();
    expect(screen.getByText("The upstream service is unavailable.")).toBeInTheDocument();
    const recommendationList = screen.getByText("Review the latest deployment.").closest("ol");
    expect(recommendationList).toBeInTheDocument();
    const steps = within(recommendationList!).getAllByRole("listitem");
    expect(steps.map((step) => step.textContent)).toEqual([
      "Review the latest deployment.",
      "Check upstream service health.",
    ]);
    expect(steps[0]).toHaveAttribute("value", "1");
    expect(steps[1]).toHaveAttribute("value", "2");

    const timestamp = screen.getByText(/Last analyzed:/).querySelector("time");
    expect(timestamp).toHaveAttribute("dateTime", generatedAt);
    expect(timestamp).toHaveTextContent(new Date(generatedAt).toLocaleString());
  });

  it("keeps saved content while regenerating and replaces it only when the new result succeeds", async () => {
    queueResponse(SAVED_ANALYSIS_URL(CASE_ID), "GET", Response.json(savedAnalysis));
    let resolveGeneration!: (response: Response) => void;
    queueResponse(ANALYZE_URL(CASE_ID), "POST", () => new Promise<Response>((resolve) => {
      resolveGeneration = resolve;
    }));
    render(<AIAnalysisPanel caseId={CASE_ID} />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Re-analyze" }));

    const generating = screen.getByRole("button", { name: "Generating analysis…" });
    expect(generating).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent("Generating analysis");
    expect(screen.getByRole("region", { name: "AI analysis" })).toHaveAttribute("aria-busy", "true");
    expect(screen.getByText(savedAnalysis.causes[0])).toBeInTheDocument();
    expect(screen.getByText(new Date(savedAnalysis.generated_at).toLocaleString())).toHaveAttribute("datetime", savedAnalysis.generated_at);
    await user.click(generating);
    expect(fetchMock).toHaveBeenCalledTimes(2);

    const updated = {
      ...savedAnalysis,
      causes: ["The latest saved cause."],
      recommendations: [{ step: 1, text: "Verify the latest finding." }],
      generated_at: "2026-01-02T12:34:56Z",
    };
    await act(async () => resolveGeneration(Response.json(updated)));

    expect(await screen.findByText(updated.causes[0])).toBeInTheDocument();
    expect(screen.getByText(updated.recommendations[0].text)).toBeInTheDocument();
    expect(screen.queryByText(savedAnalysis.causes[0])).not.toBeInTheDocument();
    expect(screen.queryByText(savedAnalysis.recommendations[0].text)).not.toBeInTheDocument();
    expect(screen.getByText(new Date(updated.generated_at).toLocaleString())).toHaveAttribute("datetime", updated.generated_at);
    expect(screen.getByRole("button", { name: "Re-analyze" })).toBeEnabled();
    expect(screen.getByRole("region", { name: "AI analysis" })).toHaveAttribute("aria-busy", "false");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it.each([
    ["provider failure", async () => Response.json({ detail: "AI analysis is currently unavailable" }, { status: 502 }), "AI analysis is currently unavailable"],
    ["save failure", async () => Response.json({ detail: "Analysis could not be saved" }, { status: 503 }), "Analysis could not be saved"],
    ["network failure", () => Promise.reject(new Error("private connection details")), "Could not generate a new analysis"],
    ["invalid JSON", async () => new Response("not JSON"), "returned an invalid response"],
    ["wrong case ID", async () => Response.json({ ...savedAnalysis, case_id: OTHER_CASE_ID, causes: ["Another case's cause."] }), "returned an invalid response"],
  ] as const)("keeps the previous saved analysis and timestamp after regeneration %s", async (_name, response, message) => {
    queueResponse(SAVED_ANALYSIS_URL(CASE_ID), "GET", Response.json(savedAnalysis));
    queueResponse(ANALYZE_URL(CASE_ID), "POST", response);
    render(<AIAnalysisPanel caseId={CASE_ID} />);
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: "Re-analyze" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(screen.getByText("A recent deployment changed a dependency.")).toBeInTheDocument();
    expect(screen.getByText(savedAnalysis.recommendations[0].text)).toBeInTheDocument();
    expect(screen.getByText(new Date(savedAnalysis.generated_at).toLocaleString())).toHaveAttribute("datetime", savedAnalysis.generated_at);
    expect(screen.getByText("AI-generated recommendations — unverified")).toBeInTheDocument();
    expect(screen.queryByText("Another case's cause.")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Re-analyze" })).toBeEnabled();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("offers a saved-analysis retry after retrieval fails", async () => {
    queueResponse(
      SAVED_ANALYSIS_URL(CASE_ID),
      "GET",
      Response.json({ detail: "Unavailable" }, { status: 503 }),
    );
    queueResponse(SAVED_ANALYSIS_URL(CASE_ID), "GET", Response.json(savedAnalysis));
    render(<AIAnalysisPanel caseId={CASE_ID} />);
    const user = userEvent.setup();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The saved-analysis service is unavailable",
    );
    await user.click(screen.getByRole("button", { name: "Retry loading saved analysis" }));

    expect(await screen.findByText("AI-generated recommendations — unverified")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls.every(([url]) => url === SAVED_ANALYSIS_URL(CASE_ID))).toBe(true);
  });

  it("shows a clear generation error when no saved analysis exists", async () => {
    queueMissingAnalysis();
    queueResponse(
      ANALYZE_URL(CASE_ID),
      "POST",
      Response.json(
        { detail: "AI analysis is currently unavailable" },
        { status: 502 },
      ),
    );
    render(<AIAnalysisPanel caseId={CASE_ID} />);
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: "Analyze with AI" }));
    expect(await screen.findByText("AI analysis is currently unavailable")).toBeInTheDocument();
    expect(screen.getByText(/No analysis yet/)).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("AI analysis is currently unavailable");
    expect(screen.queryByText(/provider internals/)).not.toBeInTheDocument();
  });
});

describe("case diagnosis panel", () => {
  it("keeps approval clearly scoped to the case diagnosis", async () => {
    queueResponse(APPROVE_URL, "POST", Response.json({ status: "approved" }));
    render(<DiagnosisPanel caseId={CASE_ID} diagnosis="Database connection failure" initialStatus="pending" />);
    const user = userEvent.setup();

    expect(screen.getByRole("heading", { name: "Case diagnosis" })).toBeInTheDocument();
    expect(screen.getByText(/approves the case and records the approval/)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Approve this case" }));

    expect(fetchMock).toHaveBeenCalledWith(
      APPROVE_URL,
      expect.objectContaining({ method: "POST" }),
    );
    expect(await screen.findByText("Case approved.")).toBeInTheDocument();
  });

  it("shows an already-approved case and does not offer another approval", () => {
    render(<DiagnosisPanel caseId={CASE_ID} initialStatus="approved" />);

    expect(screen.getByText("approved")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Approve this case" })).toBeDisabled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("disables approval while pending and recovers after a network error", async () => {
    let rejectApproval!: (error: Error) => void;
    queueResponse(
      APPROVE_URL,
      "POST",
      () => new Promise<Response>((_resolve, reject) => {
        rejectApproval = reject;
      }),
    );
    // A diagnosis is required for the panel to appear at all (SCRUM-78): approving
    // nothing is not an action the case service has a meaning for.
    render(<DiagnosisPanel caseId={CASE_ID} diagnosis="Database connection failure" initialStatus="pending" />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Approve this case" }));
    await waitFor(() => expect(rejectApproval).toBeTypeOf("function"));
    expect(screen.getByRole("button", { name: "Approving case…" })).toBeDisabled();

    rejectApproval(new Error("network unavailable"));
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Could not reach the case service. Please try again.",
    );
    expect(screen.getByRole("button", { name: "Approve this case" })).toBeEnabled();
  });
});
