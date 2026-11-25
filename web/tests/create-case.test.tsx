/**
 * User Story 1 (SCRUM-6): create a support case. Form tests for SCRUM-61 / SCRUM-67.
 *
 * `it.fails` marks behaviour that is agreed but not built yet. Those tests pass
 * today because the feature is missing; the day it lands they go red, which is
 * the signal to turn them into a normal `it`.
 */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import NewCasePage from "../app/cases/new/page";

const { push } = vi.hoisted(() => ({ push: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/lib/keycloak", () => ({
  getAccessToken: vi.fn().mockResolvedValue("test-token"),
}));

const TITLE = "VPN disconnects every 10 minutes";
const DESCRIPTION = "Remote staff lose VPN on home Wi-Fi since Monday's client update.";
const CASE_ID = "3f1d9b6e-0f7c-4a51-9a2e-1c0b8f6d2a44";

let fetchMock: ReturnType<typeof vi.fn>;

function reply(status: number, body: unknown = {}) {
  return { ok: status >= 200 && status < 300, status, json: async () => body };
}

beforeEach(() => {
  // Default to a server error so an unmocked call fails loudly instead of
  // throwing an unhandled rejection somewhere else in the suite.
  fetchMock = vi.fn().mockResolvedValue(reply(500));
  vi.stubGlobal("fetch", fetchMock);
  push.mockReset();
});

afterEach(() => vi.unstubAllGlobals());

const submitButton = () => screen.getByRole("button", { name: /create case/i });

async function fillValidForm() {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText(/case title/i), TITLE);
  await user.type(screen.getByLabelText(/what is happening/i), DESCRIPTION);
  return user;
}

describe("Create case form (User Story 1)", () => {
  it("AC1: renders the title, description, priority and a Create case button", () => {
    render(<NewCasePage />);

    expect(screen.getByLabelText(/case title/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/what is happening/i)).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /low/i })).toBeChecked();
    expect(screen.getByRole("radio", { name: /medium/i })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /high/i })).toBeInTheDocument();
    expect(submitButton()).toBeInTheDocument();
  });

  it("AC1: sends the case to POST /api/cases", async () => {
    fetchMock.mockResolvedValue(reply(201, { id: CASE_ID }));
    render(<NewCasePage />);
    const user = await fillValidForm();
    await user.click(screen.getByRole("radio", { name: /high/i }));

    await user.click(submitButton());

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const [url, init] = fetchMock.mock.calls[0];
    // Must stay relative: Kong matches /api/* in Compose, and app/api/ is the
    // direct-port fallback. An absolute URL would bypass both.
    expect(url).toBe("/api/cases");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ title: TITLE, description: DESCRIPTION, priority: "high" });
  });

  it("AC2: an empty form is not submitted", async () => {
    render(<NewCasePage />);
    const user = userEvent.setup();

    await user.click(submitButton());

    expect(fetchMock).not.toHaveBeenCalled();
    expect(push).not.toHaveBeenCalled();
  });

  it("AC4/AC5: a successful create opens the new case", async () => {
    fetchMock.mockResolvedValue(reply(201, { id: CASE_ID }));
    render(<NewCasePage />);
    const user = await fillValidForm();

    await user.click(submitButton());

    await waitFor(() => expect(push).toHaveBeenCalledWith(`/cases/${CASE_ID}`));
  });

  it.fails("AC5 (not built yet): shows a confirmation containing the case ID", async () => {
    fetchMock.mockResolvedValue(reply(201, { id: CASE_ID }));
    render(<NewCasePage />);
    const user = await fillValidForm();

    await user.click(submitButton());

    expect(await screen.findByRole("status")).toHaveTextContent(CASE_ID);
  });

  it("shows an error and keeps the user's input when the server fails", async () => {
    render(<NewCasePage />);
    const user = await fillValidForm();

    await user.click(submitButton());

    expect(await screen.findByRole("alert")).toHaveTextContent(/create the case/i);
    expect(screen.getByLabelText(/case title/i)).toHaveValue(TITLE);
    expect(screen.getByLabelText(/what is happening/i)).toHaveValue(DESCRIPTION);
    expect(push).not.toHaveBeenCalled();
  });

  it("disables the button while the request is in flight", async () => {
    fetchMock.mockReturnValue(new Promise(() => {}));
    render(<NewCasePage />);
    const user = await fillValidForm();

    await user.click(submitButton());

    expect(await screen.findByRole("button", { name: /creating case/i })).toBeDisabled();
  });
});
