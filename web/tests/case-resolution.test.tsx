/**
 * Frontend tests for capturing a confirmed resolution (SCRUM-78).
 *
 * Covers the acceptance criteria that belong to the browser: the field appears when an
 * engineer resolves a case, a blank one cannot be submitted, an AI recommendation is
 * never treated as confirmed on its own, typed text survives a rejected save, and the
 * knowledge sync state is reported without shouting about it.
 */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CaseEditForm } from "../components/CaseEditForm";
import { DiagnosisPanel } from "../components/DiagnosisPanel";
import { KnowledgeSyncBadge } from "../components/KnowledgeSyncBadge";

const { refresh } = vi.hoisted(() => ({ refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));
vi.mock("@/lib/keycloak", () => ({
  getAccessToken: vi.fn().mockResolvedValue("test-token"),
}));

const CASE_ID = "3f1d9b6e-0f7c-4a51-9a2e-1c0b8f6d2a44";

const initial = {
  caseId: CASE_ID,
  initialTitle: "VPN disconnects every 10 minutes",
  initialDescription: "Remote staff lose VPN on home Wi-Fi since Monday's client update.",
  initialPriority: "high",
  initialStatus: "open",
};

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  refresh.mockReset();
  fetchMock = vi.fn().mockResolvedValue(Response.json({ id: CASE_ID }));
  vi.stubGlobal("fetch", fetchMock);
});

const saveButton = () => screen.getByRole("button", { name: /save changes/i });
const resolutionField = () => screen.getByLabelText(/final resolution/i);
const body = () => JSON.parse(fetchMock.mock.calls[0][1].body);

describe("Capturing a confirmed resolution (SCRUM-78)", () => {
  it("asks for a resolution only once the engineer selects Resolved", async () => {
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();

    expect(screen.queryByLabelText(/final resolution/i)).not.toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText(/status/i), "resolved");

    expect(resolutionField()).toBeRequired();
  });

  it("refuses to resolve a case with no resolution", async () => {
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText(/status/i), "resolved");

    await user.click(saveButton());

    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.getByRole("status")).toHaveTextContent(/add the final resolution/i);
  });

  it("refuses to resolve a case with a blank resolution", async () => {
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText(/status/i), "resolved");
    await user.type(resolutionField(), "    ");

    await user.click(saveButton());

    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("sends the resolution with the resolved status", async () => {
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText(/status/i), "resolved");
    await user.type(resolutionField(), "  Rolled back the client and pinned the driver.  ");

    await user.click(saveButton());

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(body()).toMatchObject({
      status: "resolved",
      resolution: "Rolled back the client and pinned the driver.",
    });
  });

  it("shows a stored resolution for editing", () => {
    render(<CaseEditForm {...initial} initialStatus="resolved" initialResolution="The original fix." />);

    expect(resolutionField()).toHaveValue("The original fix.");
  });

  it("omits the resolution instead of sending it blank", async () => {
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();
    await user.clear(screen.getByLabelText(/title/i));
    await user.type(screen.getByLabelText(/title/i), "A retitled case");

    await user.click(saveButton());

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(body()).not.toHaveProperty("resolution");
  });

  it("keeps the typed resolution when the save is rejected", async () => {
    fetchMock.mockResolvedValue(
      Response.json({ detail: "A confirmed resolution is required to resolve a case" }, { status: 422 }),
    );
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText(/status/i), "resolved");
    await user.type(resolutionField(), "Work that must not be lost.");

    await user.click(saveButton());

    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(/confirmed resolution is required/i));
    expect(resolutionField()).toHaveValue("Work that must not be lost.");
  });

  it("keeps the typed resolution when the service is unreachable", async () => {
    fetchMock.mockRejectedValue(new Error("network down"));
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText(/status/i), "resolved");
    await user.type(resolutionField(), "Work that must not be lost.");

    await user.click(saveButton());

    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent(/unavailable/i));
    expect(resolutionField()).toHaveValue("Work that must not be lost.");
  });
});

describe("Taking an AI suggestion (SCRUM-78)", () => {
  it("fills the field without confirming or saving anything", async () => {
    const { rerender } = render(<CaseEditForm {...initial} />);

    rerender(<CaseEditForm {...initial} suggestion={{ text: "1. Restart the tunnel.", nonce: 1 }} />);

    expect(resolutionField()).toHaveValue("1. Restart the tunnel.");
    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.getByRole("status")).toHaveTextContent(/edit it, then save to confirm/i);
  });

  it("leaves the suggestion editable before it is confirmed", async () => {
    const { rerender } = render(<CaseEditForm {...initial} initialStatus="resolved" />);
    const user = userEvent.setup();
    rerender(<CaseEditForm {...initial} initialStatus="resolved" suggestion={{ text: "1. Restart the tunnel.", nonce: 1 }} />);

    await user.clear(resolutionField());
    await user.type(resolutionField(), "Restarting did nothing; replaced the client build.");
    await user.click(saveButton());

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(body().resolution).toBe("Restarting did nothing; replaced the client build.");
  });

  it("applies the same suggestion again when it is taken twice", () => {
    const { rerender } = render(<CaseEditForm {...initial} initialStatus="resolved" />);
    rerender(<CaseEditForm {...initial} initialStatus="resolved" suggestion={{ text: "1. Restart the tunnel.", nonce: 1 }} />);
    rerender(<CaseEditForm {...initial} initialStatus="resolved" initialResolution="" suggestion={{ text: "1. Restart the tunnel.", nonce: 2 }} />);

    expect(resolutionField()).toHaveValue("1. Restart the tunnel.");
  });
});

describe("Approving a diagnosis (SCRUM-78)", () => {
  it("says nothing when there is no diagnosis to approve", () => {
    const { container } = render(<DiagnosisPanel caseId={CASE_ID} initialStatus="open" />);

    expect(container).toBeEmptyDOMElement();
  });

  it("still shows an approved case that has no diagnosis", () => {
    render(<DiagnosisPanel caseId={CASE_ID} initialStatus="approved" />);

    expect(screen.getByRole("heading", { name: /case diagnosis/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /approve this case/i })).toBeDisabled();
  });

  it("sends the approver's own note", async () => {
    render(<DiagnosisPanel caseId={CASE_ID} diagnosis="Connection pool exhaustion" initialStatus="open" />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/approval note/i), "Checked the pool metrics first.");

    await user.click(screen.getByRole("button", { name: /approve this case/i }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ note: "Checked the pool metrics first." });
  });

  it("omits a blank note so the service applies its own default", async () => {
    render(<DiagnosisPanel caseId={CASE_ID} diagnosis="Connection pool exhaustion" initialStatus="open" />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(/approval note/i), "   ");

    await user.click(screen.getByRole("button", { name: /approve this case/i }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({});
  });

  it("hides the note field once the case is approved", async () => {
    render(<DiagnosisPanel caseId={CASE_ID} diagnosis="Connection pool exhaustion" initialStatus="open" />);
    const user = userEvent.setup();

    await user.click(screen.getByRole("button", { name: /approve this case/i }));

    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Case approved."));
    expect(screen.queryByLabelText(/approval note/i)).not.toBeInTheDocument();
  });
});

describe("Knowledge sync state (SCRUM-78)", () => {
  it("says nothing when a case has never been queued", () => {
    const { container } = render(<KnowledgeSyncBadge sync={null} />);

    expect(container).toBeEmptyDOMElement();
  });

  it("reports a first attempt as publishing, not as a failure", () => {
    render(<KnowledgeSyncBadge sync={{ operation: "publish", status: "pending", attempts: 0 }} />);

    expect(screen.getByRole("status")).toHaveTextContent(/publishing to the knowledge base/i);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("says a retry is in progress once an attempt has failed", () => {
    render(<KnowledgeSyncBadge sync={{ operation: "publish", status: "pending", attempts: 3 }} />);

    expect(screen.getByRole("status")).toHaveTextContent(/not published yet — retrying automatically/i);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("confirms a published solution", () => {
    render(<KnowledgeSyncBadge sync={{ operation: "publish", status: "synced", attempts: 0 }} />);

    expect(screen.getByRole("status")).toHaveTextContent(/in the knowledge base/i);
  });

  it("stays quiet about a withdrawal after a reopen", () => {
    const { container } = render(
      <KnowledgeSyncBadge sync={{ operation: "withdraw", status: "synced", attempts: 0 }} />,
    );

    expect(container).toBeEmptyDOMElement();
  });

  it("stays quiet about a superseded row", () => {
    const { container } = render(
      <KnowledgeSyncBadge sync={{ operation: "publish", status: "superseded", attempts: 1 }} />,
    );

    expect(container).toBeEmptyDOMElement();
  });
});
