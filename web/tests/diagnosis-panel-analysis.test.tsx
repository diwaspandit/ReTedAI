import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AIAnalysisPanel } from "../components/AIAnalysisPanel";
import { DiagnosisPanel } from "../components/DiagnosisPanel";

vi.mock("@/lib/authenticated-fetch", () => ({
  authenticatedFetch: (...args: [RequestInfo | URL, RequestInit?]) => globalThis.fetch(...args),
}));

const CASE_ID = "3f1d9b6e-0f7c-4a51-9a2e-1c0b8f6d2a44";
const OTHER_CASE_ID = "a18d4c77-9b2e-4e31-b92e-f8c726bd10aa";
const SAVED_ANALYSIS_URL = `/api/ai/cases/${CASE_ID}/analysis`;
const ANALYZE_URL = `/api/ai/cases/${CASE_ID}/analyze`;

let fetchMock: ReturnType<typeof vi.fn>;

const savedAnalysis = {
  case_id: CASE_ID,
  causes: ["A recent deployment changed a dependency."],
  recommendations: [{ step: 1, text: "Review the latest deployment." }],
  sources: [],
  source_model: "test-model",
  generated_at: "2026-01-01T00:00:00Z",
};

function mockNoSavedAnalysis() {
  fetchMock.mockResolvedValueOnce(
    Response.json({ detail: "No analysis yet" }, { status: 404 }),
  );
}

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});

describe("AI analysis panel", () => {
  it("loads saved analysis without generating or taking another case action", async () => {
    fetchMock.mockResolvedValueOnce(Response.json(savedAnalysis));
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(await screen.findByText("AI-generated recommendations — unverified")).toBeInTheDocument();
    expect(screen.getByText("A recent deployment changed a dependency.")).toBeInTheDocument();
    expect(screen.getByText("Review the latest deployment.")).toBeInTheDocument();
    expect(screen.getByText(/Last analyzed:/)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith(
      SAVED_ANALYSIS_URL,
      expect.objectContaining({ cache: "no-store" }),
    );
    expect(fetchMock.mock.calls[0][0]).not.toMatch(/\/analyze|\/approve|automation/i);
  });

  it("identifies local fallback guidance distinctly", async () => {
    fetchMock.mockResolvedValueOnce(
      Response.json({ ...savedAnalysis, source_model: "local" }),
    );
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(await screen.findByText("Generic local guidance — not AI generated")).toBeInTheDocument();
    expect(screen.queryByText("AI-generated recommendations — unverified")).not.toBeInTheDocument();
  });

  it("shows loading saved analysis separately from generating", async () => {
    let resolveSavedAnalysis!: (response: Response) => void;
    fetchMock.mockReturnValueOnce(
      new Promise<Response>((resolve) => {
        resolveSavedAnalysis = resolve;
      }),
    );
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(screen.getByRole("status")).toHaveTextContent("Loading saved analysis");
    expect(screen.queryByText("Generating analysis…")).not.toBeInTheDocument();

    resolveSavedAnalysis(Response.json({ detail: "No analysis yet" }, { status: 404 }));
    expect(await screen.findByText(/No analysis yet/)).toBeInTheDocument();
  });

  it("distinguishes authentication and service failures from missing analysis", async () => {
    fetchMock.mockResolvedValueOnce(
      Response.json({ detail: "Not authenticated" }, { status: 401 }),
    );
    const { unmount } = render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Your session has expired or is not authenticated",
    );
    expect(screen.queryByText(/No analysis yet/)).not.toBeInTheDocument();

    unmount();
    fetchMock.mockResolvedValueOnce(
      Response.json({ detail: "Analysis store is unavailable" }, { status: 503 }),
    );
    render(<AIAnalysisPanel caseId={CASE_ID} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The saved-analysis service is unavailable",
    );
    expect(screen.getByRole("button", { name: "Retry loading saved analysis" })).toBeInTheDocument();
    expect(screen.queryByText(/No analysis yet/)).not.toBeInTheDocument();
  });

  it("does not apply a late retrieval response after switching cases", async () => {
    let resolveFirstCase!: (response: Response) => void;
    fetchMock.mockReturnValueOnce(
      new Promise<Response>((resolve) => {
        resolveFirstCase = resolve;
      }),
    );
    fetchMock.mockResolvedValueOnce(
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
    mockNoSavedAnalysis();
    let resolveGeneration!: (response: Response) => void;
    fetchMock.mockReturnValueOnce(
      new Promise<Response>((resolve) => {
        resolveGeneration = resolve;
      }),
    );
    fetchMock.mockResolvedValueOnce(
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
    mockNoSavedAnalysis();
    fetchMock.mockResolvedValueOnce(Response.json(savedAnalysis));
    render(<AIAnalysisPanel caseId={CASE_ID} />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: /analyze/i }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        ANALYZE_URL,
        expect.objectContaining({ method: "POST" }),
      );
    });
  });

  it("displays returned causes and troubleshooting steps", async () => {
    mockNoSavedAnalysis();
    fetchMock.mockResolvedValueOnce(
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
      }),
    );
    render(<AIAnalysisPanel caseId={CASE_ID} />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: /analyze/i }));

    expect(await screen.findByText("A recent deployment changed a dependency.")).toBeInTheDocument();
    expect(screen.getByText("The upstream service is unavailable.")).toBeInTheDocument();
    expect(screen.getByText("Review the latest deployment.")).toBeInTheDocument();
    expect(screen.getByText("Check upstream service health.")).toBeInTheDocument();
  });

  it("keeps the previous saved analysis visible when regeneration fails", async () => {
    fetchMock.mockResolvedValueOnce(Response.json(savedAnalysis));
    fetchMock.mockResolvedValueOnce(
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
    fetchMock.mockResolvedValueOnce(
      Response.json({ detail: "Unavailable" }, { status: 503 }),
    );
    fetchMock.mockResolvedValueOnce(Response.json(savedAnalysis));
    render(<AIAnalysisPanel caseId={CASE_ID} />);
    const user = userEvent.setup();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The saved-analysis service is unavailable",
    );
    await user.click(screen.getByRole("button", { name: "Retry loading saved analysis" }));

    expect(await screen.findByText("AI-generated recommendations — unverified")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls.every(([url]) => url === SAVED_ANALYSIS_URL)).toBe(true);
  });

  it("shows a clear generation error when no saved analysis exists", async () => {
    mockNoSavedAnalysis();
    fetchMock.mockResolvedValueOnce(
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

  it("keeps approval clearly scoped to the case diagnosis", async () => {
    fetchMock.mockResolvedValueOnce(Response.json({ status: "approved" }));
    render(<DiagnosisPanel caseId={CASE_ID} diagnosis="Database connection failure" initialStatus="pending" />);
    const user = userEvent.setup();

    expect(screen.getByRole("heading", { name: "Case diagnosis" })).toBeInTheDocument();
    expect(screen.getByText(/approves the case and records the approval/)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Approve this case" }));

    expect(fetchMock).toHaveBeenCalledWith(
      `/api/cases/${CASE_ID}/approve`,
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
    fetchMock.mockReturnValueOnce(
      new Promise<Response>((_resolve, reject) => {
        rejectApproval = reject;
      }),
    );
    render(<DiagnosisPanel caseId={CASE_ID} initialStatus="pending" />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: "Approve this case" }));
    expect(screen.getByRole("button", { name: "Approving case…" })).toBeDisabled();

    rejectApproval(new Error("network unavailable"));

    expect(await screen.findByRole("status")).toHaveTextContent(
      "Could not reach the case service. Please try again.",
    );
    expect(screen.getByRole("button", { name: "Approve this case" })).toBeEnabled();
  });
});
