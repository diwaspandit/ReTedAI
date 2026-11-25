/**
 * Frontend tests for the case assignment panel (SCRUM-30 Task 5).
 *
 * The panel loads engineers from /api/engineers and posts the choice to
 * /api/cases/{id}/assign. The network is mocked here.
 */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CaseAssignment } from "../components/CaseAssignment";

const { refresh } = vi.hoisted(() => ({ refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));
vi.mock("@/lib/keycloak", () => ({
  getAccessToken: vi.fn().mockResolvedValue("test-token"),
}));

const CASE_ID = "3f1d9b6e-0f7c-4a51-9a2e-1c0b8f6d2a44";
const MAYA = { id: "maya-chen", name: "Maya Chen", role: "Platform engineer", availability: "available" };
const NOAH = { id: "noah-williams", name: "Noah Williams", role: "Systems engineer", availability: "available" };

let fetchMock: ReturnType<typeof vi.fn>;

function mockEngineers(engineers = [MAYA, NOAH]) {
  fetchMock.mockImplementation(async (url: string) => {
    if (url === "/api/engineers") return Response.json(engineers);
    return Response.json({ id: CASE_ID });
  });
}

beforeEach(() => {
  refresh.mockReset();
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});

const assignButton = () => screen.getByRole("button", { name: /^(assign|reassign)$/i });

describe("Case assignment panel (SCRUM-30 Task 5)", () => {
  it("lists the available engineers", async () => {
    mockEngineers();
    render(<CaseAssignment caseId={CASE_ID} />);

    expect(await screen.findByRole("option", { name: /maya chen/i })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /noah williams/i })).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/engineers",
      expect.objectContaining({ headers: expect.any(Headers) }),
    );
  });

  it("shows the currently assigned engineer and offers Reassign", async () => {
    mockEngineers();
    render(<CaseAssignment caseId={CASE_ID} assignedEngineer={MAYA} />);

    expect(screen.getByText("Maya Chen")).toBeInTheDocument();
    expect(screen.getByText("Platform engineer")).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: /reassign/i })).toBeInTheDocument();
  });

  it("says when no engineer is assigned yet", async () => {
    mockEngineers();
    render(<CaseAssignment caseId={CASE_ID} />);

    expect(screen.getByText("No engineer is assigned yet.")).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: /^assign$/i })).toBeInTheDocument();
  });

  it("disables Assign until an engineer is selected", async () => {
    mockEngineers();
    render(<CaseAssignment caseId={CASE_ID} />);
    await screen.findByRole("option", { name: /maya chen/i });

    expect(assignButton()).toBeDisabled();
  });

  it("posts the chosen engineer and refreshes the case", async () => {
    mockEngineers();
    render(<CaseAssignment caseId={CASE_ID} />);
    const user = userEvent.setup();
    await screen.findByRole("option", { name: /maya chen/i });

    await user.selectOptions(screen.getByLabelText(/assign to/i), MAYA.id);
    await user.click(assignButton());

    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    const assignmentCall = fetchMock.mock.calls.find(([url]) => String(url).includes("/assign"));
    expect(assignmentCall?.[0]).toBe(`/api/cases/${CASE_ID}/assign`);
    expect(assignmentCall?.[1].method).toBe("POST");
    expect(JSON.parse(assignmentCall?.[1].body)).toEqual({ assignee_id: MAYA.id });
    expect(screen.getByRole("status")).toHaveTextContent("Assignment updated.");
  });

  it("reassigns to a different engineer", async () => {
    mockEngineers();
    render(<CaseAssignment caseId={CASE_ID} assignedEngineer={MAYA} />);
    const user = userEvent.setup();
    await screen.findByRole("option", { name: /noah williams/i });

    await user.selectOptions(screen.getByLabelText(/assign to/i), NOAH.id);
    await user.click(screen.getByRole("button", { name: /reassign/i }));

    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    const assignmentCall = fetchMock.mock.calls.find(([url]) => String(url).includes("/assign"));
    expect(JSON.parse(assignmentCall?.[1].body)).toEqual({ assignee_id: NOAH.id });
  });

  it("does not offer to reassign to the engineer already assigned", async () => {
    mockEngineers();
    render(<CaseAssignment caseId={CASE_ID} assignedEngineer={MAYA} />);
    const user = userEvent.setup();
    await screen.findByRole("option", { name: /maya chen/i });

    await user.selectOptions(screen.getByLabelText(/assign to/i), MAYA.id);

    expect(screen.getByRole("button", { name: /reassign/i })).toBeDisabled();
  });

  it("shows a failure message when the assignment is rejected", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (url === "/api/engineers") return Response.json([MAYA]);
      return new Response(JSON.stringify({ detail: "Case or engineer not found" }), { status: 404 });
    });
    render(<CaseAssignment caseId={CASE_ID} />);
    const user = userEvent.setup();
    await screen.findByRole("option", { name: /maya chen/i });

    await user.selectOptions(screen.getByLabelText(/assign to/i), MAYA.id);
    await user.click(assignButton());

    expect(await screen.findByRole("status")).toHaveTextContent("Assignment failed");
    expect(refresh).not.toHaveBeenCalled();
  });

  it("shows a message when the engineer list cannot be loaded", async () => {
    fetchMock.mockRejectedValue(new Error("connect ECONNREFUSED 10.0.0.5:8001"));
    render(<CaseAssignment caseId={CASE_ID} />);

    expect(await screen.findByRole("status")).toHaveTextContent("Could not load available engineers.");
    expect(screen.queryByText(/ECONNREFUSED/)).not.toBeInTheDocument();
  });
});
