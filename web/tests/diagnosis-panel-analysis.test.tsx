import { render, screen, waitFor, within } from "@testing-library/react";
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

    await waitFor(() => expect(resolveSavedAnalysis).toBeTypeOf("function"));
    resolveSavedAnalysis(Response.json({ detail: "No analysis yet" }, { status: 404 }));
    expect(await screen.findByText(/No analysis yet/)).toBeInTheDocument();
  });

  it("distinguishes authentication and service failures from missing analysis", async () => {
    queueResponse(
      SAVED_ANALYSIS_URL(CASE_ID),
      "GET",
      Response.json({ detail: "Not authenticated" }, { status: 401 }),
    );
    const { unmount } = render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Your session has expired or is not authenticated",
    );
    expect(screen.queryByText(/No analysis yet/)).not.toBeInTheDocument();

    unmount();
    queueResponse(
      SAVED_ANALYSIS_URL(CASE_ID),
      "GET",
      Response.json({ detail: "Analysis store is unavailable" }, { status: 503 }),
    );
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The saved-analysis service is unavailable",
    );
    expect(screen.getByRole("button", { name: "Retry loading saved analysis" })).toBeInTheDocument();
    expect(screen.queryByText(/No analysis yet/)).not.toBeInTheDocument();
  });

  it.each([
    [
      "forbidden access",
      () => Promise.resolve(Response.json(savedAnalysis, { status: 403 })),
      "You do not have permission to view this case's saved analysis.",
    ],
    [
      "a missing case",
      () => Promise.resolve(Response.json(
        { ...savedAnalysis, detail: "Case not found" },
        { status: 404 },
      )),
      "This case could not be found.",
    ],
    [
      "a network failure",
      () => Promise.reject(new Error("private network details")),
      "Could not reach the saved-analysis service. Please try again.",
    ],
    [
      "invalid JSON",
      () => Promise.resolve(new Response("not JSON")),
      "The saved-analysis service returned an invalid response. Please try again.",
    ],
    [
      "invalid analysis data",
      () => Promise.resolve(Response.json({
        ...savedAnalysis,
        recommendations: [{ step: "one", text: "Review the latest deployment." }],
      })),
      "The saved-analysis service returned an invalid response. Please try again.",
    ],
    [
      "an invalid timestamp",
      () => Promise.resolve(Response.json({ ...savedAnalysis, generated_at: "not a date" })),
      "The saved-analysis service returned an invalid response. Please try again.",
    ],
    [
      "the wrong case ID",
      () => Promise.resolve(Response.json({ ...savedAnalysis, case_id: OTHER_CASE_ID })),
      "The saved-analysis service returned an invalid response. Please try again.",
    ],
  ] as const)("shows a saved-analysis error for %s without displaying analysis or taking other actions", async (_scenario, response, message) => {
    queueResponse(SAVED_ANALYSIS_URL(CASE_ID), "GET", response);
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(message);
    expect(alert).not.toHaveTextContent("private network details");
    expect(screen.getByRole("button", { name: "Retry loading saved analysis" })).toBeInTheDocument();
    expect(screen.queryByText(/No analysis yet/)).not.toBeInTheDocument();
    expect(screen.queryByText("A recent deployment changed a dependency.")).not.toBeInTheDocument();
    expect(screen.queryByText("Review the latest deployment.")).not.toBeInTheDocument();
    expect(screen.queryByText("AI-generated recommendations — unverified")).not.toBeInTheDocument();
    expect(screen.queryByText("Generic local guidance — not AI generated")).not.toBeInTheDocument();
    expect(screen.queryByText(/Last analyzed:/)).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([url, init]) =>
      requestKey(String(url), init?.method ?? "GET"),
    )).toEqual([requestKey(SAVED_ANALYSIS_URL(CASE_ID), "GET")]);
  });

  it("does not apply a late retrieval response after switching cases", async () => {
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
    rerender(<AIAnalysisPanel key={OTHER_CASE_ID} caseId={OTHER_CASE_ID} />);

    expect(await screen.findByText("Analysis for the selected case.")).toBeInTheDocument();
    resolveFirstCase(Response.json(savedAnalysis));
    await waitFor(() => {
      expect(screen.queryByText("A recent deployment changed a dependency.")).not.toBeInTheDocument();
    });
    expect(screen.getByText("Analysis for the selected case.")).toBeInTheDocument();
  });

  it("does not apply a late generation response after switching cases", async () => {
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

    rerender(<AIAnalysisPanel key={OTHER_CASE_ID} caseId={OTHER_CASE_ID} />);
    expect(await screen.findByText("Analysis for the selected case.")).toBeInTheDocument();

    resolveGeneration(Response.json(savedAnalysis));
    await waitFor(() => {
      expect(screen.queryByText("A recent deployment changed a dependency.")).not.toBeInTheDocument();
    });
    expect(screen.getByText("Analysis for the selected case.")).toBeInTheDocument();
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

  it("disables regeneration while keeping the saved analysis visible, then replaces it after success", async () => {
    const regeneratedAnalysis = {
      ...savedAnalysis,
      causes: ["An upstream service is unavailable."],
      recommendations: [{ step: 1, text: "Restore the upstream service." }],
      generated_at: "2026-02-03T12:34:56Z",
    };
    queueResponse(SAVED_ANALYSIS_URL(CASE_ID), "GET", Response.json(savedAnalysis));
    let resolveGeneration!: (response: Response) => void;
    queueResponse(
      ANALYZE_URL(CASE_ID),
      "POST",
      () => new Promise<Response>((resolve) => {
        resolveGeneration = resolve;
      }),
    );
    render(<AIAnalysisPanel caseId={CASE_ID} />);
    const user = userEvent.setup();

    const regenerateButton = await screen.findByRole("button", { name: "Re-analyze" });
    expect(regenerateButton).toBeEnabled();
    await user.click(regenerateButton);
    await waitFor(() => expect(resolveGeneration).toBeTypeOf("function"));

    const generatingButton = screen.getByRole("button", { name: "Generating analysis…" });
    expect(generatingButton).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent("Generating analysis…");
    expect(screen.getByText("A recent deployment changed a dependency.")).toBeInTheDocument();
    expect(screen.getByText("Review the latest deployment.")).toBeInTheDocument();
    const savedTimestamp = screen.getByText(/Last analyzed:/).querySelector("time");
    expect(savedTimestamp).toHaveAttribute("dateTime", savedAnalysis.generated_at);
    expect(savedTimestamp).toHaveTextContent(new Date(savedAnalysis.generated_at).toLocaleString());
    expect(screen.queryByText("Restore the upstream service.")).not.toBeInTheDocument();

    await user.click(generatingButton);
    expect(fetchMock).toHaveBeenCalledTimes(2);

    resolveGeneration(Response.json(regeneratedAnalysis));

    expect(await screen.findByText("Restore the upstream service.")).toBeInTheDocument();
    expect(screen.getByText("An upstream service is unavailable.")).toBeInTheDocument();
    expect(screen.queryByText("A recent deployment changed a dependency.")).not.toBeInTheDocument();
    expect(screen.queryByText("Review the latest deployment.")).not.toBeInTheDocument();
    const updatedTimestamp = screen.getByText(/Last analyzed:/).querySelector("time");
    expect(updatedTimestamp).toHaveAttribute("dateTime", regeneratedAnalysis.generated_at);
    expect(updatedTimestamp).toHaveTextContent(new Date(regeneratedAnalysis.generated_at).toLocaleString());
    expect(screen.getByRole("button", { name: "Re-analyze" })).toBeEnabled();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([url, init]) =>
      requestKey(String(url), init?.method ?? "GET"),
    )).toEqual([
      requestKey(SAVED_ANALYSIS_URL(CASE_ID), "GET"),
      requestKey(ANALYZE_URL(CASE_ID), "POST"),
    ]);
  });

  it("keeps the previous saved analysis visible when regeneration fails", async () => {
    queueResponse(SAVED_ANALYSIS_URL(CASE_ID), "GET", Response.json(savedAnalysis));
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

    await user.click(await screen.findByRole("button", { name: "Re-analyze" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "AI analysis is currently unavailable",
    );
    expect(screen.getByText("A recent deployment changed a dependency.")).toBeInTheDocument();
    expect(screen.getByText("AI-generated recommendations — unverified")).toBeInTheDocument();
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
  });

  it("displays a safe error when analysis fails", async () => {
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

    await user.click(await screen.findByRole("button", { name: /analyze/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "AI analysis is currently unavailable",
    );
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
    render(<DiagnosisPanel caseId={CASE_ID} initialStatus="pending" />);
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
