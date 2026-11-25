/**
 * Frontend tests for the case edit form (SCRUM-21 Task 5).
 *
 * The form sends PATCH /api/cases/{id}, which Kong or the Next.js fallback route
 * forwards to the case service. The network is mocked here.
 */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CaseEditForm } from "../components/CaseEditForm";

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

describe("Case edit form (SCRUM-21 Task 5)", () => {
  it("starts with the current case values", () => {
    render(<CaseEditForm {...initial} />);

    expect(screen.getByLabelText(/title/i)).toHaveValue(initial.initialTitle);
    expect(screen.getByLabelText(/description/i)).toHaveValue(initial.initialDescription);
    expect(screen.getByLabelText(/priority/i)).toHaveValue("high");
    expect(screen.getByLabelText(/status/i)).toHaveValue("open");
  });

  it("sends a successful title update and refreshes the page", async () => {
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();
    const title = screen.getByLabelText(/title/i);
    await user.clear(title);
    await user.type(title, "Corrected VPN title");

    await user.click(saveButton());

    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe(`/api/cases/${CASE_ID}`);
    expect(init.method).toBe("PATCH");
    expect(JSON.parse(init.body)).toEqual({
      title: "Corrected VPN title",
      description: initial.initialDescription,
      priority: "high",
      status: "open",
    });
    expect(screen.getByRole("status")).toHaveTextContent("Case updated.");
  });

  it("sends changed description, priority and status", async () => {
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();
    await user.clear(screen.getByLabelText(/description/i));
    await user.type(screen.getByLabelText(/description/i), "A corrected description for the case.");
    await user.selectOptions(screen.getByLabelText(/priority/i), "critical");
    await user.selectOptions(screen.getByLabelText(/status/i), "resolved");
    // Resolving requires a confirmed resolution (SCRUM-78); see case-resolution.test.tsx
    // for the rule itself.
    await user.type(screen.getByLabelText(/final resolution/i), "Replaced the VPN client build.");

    await user.click(saveButton());

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      title: initial.initialTitle,
      description: "A corrected description for the case.",
      priority: "critical",
      status: "resolved",
      resolution: "Replaced the VPN client build.",
    });
  });

  it("trims surrounding spaces before sending", async () => {
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();
    const title = screen.getByLabelText(/title/i);
    await user.clear(title);
    await user.type(title, "   Spaced title   ");

    await user.click(saveButton());

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(JSON.parse(fetchMock.mock.calls[0][1].body).title).toBe("Spaced title");
  });

  it("rejects a too-short title or description without sending a request", async () => {
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();
    await user.clear(screen.getByLabelText(/title/i));
    await user.type(screen.getByLabelText(/title/i), "ab");

    await user.click(saveButton());

    expect(screen.getByRole("status")).toHaveTextContent(/title must be at least 3 characters/i);
    expect(fetchMock).not.toHaveBeenCalled();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("shows the server's validation message and keeps the entered values", async () => {
    fetchMock.mockResolvedValue(
      Response.json({ detail: [{ loc: ["body", "priority"], msg: "Input should be 'low', 'medium', 'high' or 'critical'" }] }, { status: 422 }),
    );
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();
    await user.clear(screen.getByLabelText(/title/i));
    await user.type(screen.getByLabelText(/title/i), "Kept title");

    await user.click(saveButton());

    expect(await screen.findByRole("status")).toHaveTextContent("Input should be");
    expect(screen.getByLabelText(/title/i)).toHaveValue("Kept title");
    expect(refresh).not.toHaveBeenCalled();
  });

  it("shows a safe message when the case service cannot be reached", async () => {
    fetchMock.mockRejectedValue(new Error("connect ECONNREFUSED 10.0.0.5:8001"));
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();

    await user.click(saveButton());

    expect(await screen.findByRole("status")).toHaveTextContent("The case service is unavailable");
    expect(screen.queryByText(/ECONNREFUSED/)).not.toBeInTheDocument();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("disables the save button while the request is in flight", async () => {
    fetchMock.mockReturnValue(new Promise(() => {}));
    render(<CaseEditForm {...initial} />);
    const user = userEvent.setup();

    await user.click(saveButton());

    expect(await screen.findByRole("button", { name: /saving/i })).toBeDisabled();
  });
});
