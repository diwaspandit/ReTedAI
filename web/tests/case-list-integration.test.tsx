import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import CasesPage from "../app/page";
import { CaseList } from "../components/CaseList";

vi.mock("@/lib/keycloak", () => ({
  getAccessToken: vi.fn().mockResolvedValue("test-token"),
}));

const cases = [
  { id: "case-1", title: "VPN issue", description: "Connection drops during calls", status: "open", created_at: "2026-09-28T12:00:00Z" },
  { id: "case-2", title: "Printer issue", description: "Paper feed repaired", status: "resolved", created_at: "2026-09-27T12:00:00Z" },
];

const fetchMock = vi.fn<typeof fetch>();

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => vi.unstubAllGlobals());

it("loads the existing API and connects description search, status filters, sorting, and detail links", async () => {
  fetchMock.mockResolvedValue(Response.json(cases));
  render(<CasesPage />);
  await screen.findByText("Connection drops during calls");
  const user = userEvent.setup();

  expect(fetchMock).toHaveBeenCalledWith(
    "/api/cases",
    expect.objectContaining({ headers: expect.any(Headers) }),
  );
  expect(screen.getByRole("link", { name: "Open VPN issue" })).toHaveAttribute("href", "/cases/case-1");
  await user.selectOptions(screen.getByLabelText("Sort by"), "oldest");
  expect(screen.getAllByRole("article")[0]).toHaveTextContent("Printer issue");
  await user.type(screen.getByLabelText("Search cases"), "drops");
  expect(document.querySelector('#case-suggestions option[value="VPN issue"]')).toBeInTheDocument();
  expect(screen.queryByText("Printer issue")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Clear search" }));
  await user.click(screen.getByRole("tab", { name: /resolved/i }));
  expect(screen.queryByText("VPN issue")).not.toBeInTheDocument();
  await user.type(screen.getByLabelText("Search cases"), "nothing matches");
  expect(screen.getByText("No matching cases")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Reset filters" }));
  expect(screen.getAllByRole("article")).toHaveLength(2);
});

it("distinguishes a valid empty list from a service failure", async () => {
  fetchMock.mockResolvedValue(Response.json([]));
  render(<CasesPage />);
  expect(await screen.findByText("No cases yet")).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

it.each([
  ["HTTP failure", () => Promise.resolve(new Response("internal details", { status: 500 }))],
  ["network failure", () => Promise.reject(new Error("private internal address"))],
  ["invalid JSON", () => Promise.resolve(new Response("not JSON"))],
  ["invalid case data", () => Promise.resolve(Response.json([{ id: null }]))],
] as const)("shows a safe error for %s", async (_name, response) => {
  fetchMock.mockImplementation(response);
  render(<CasesPage />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Could not load cases");
  expect(screen.queryByText("No cases yet")).not.toBeInTheDocument();
  expect(screen.getByRole("alert")).not.toHaveTextContent(/internal|private/);
});

const rankedCases = [
  { id: "case-3", title: "Database outage", description: "Checkout is failing", status: "open", priority: "critical", assigned_engineer: { id: "maya-chen", name: "Maya Chen" }, created_at: "2026-09-29T12:00:00Z" },
  { id: "case-4", title: "Printer jam", description: "Tray two is stuck", status: "open", priority: "low", assigned_engineer: null, created_at: "2026-09-26T12:00:00Z" },
];

it("shows each case's priority and assignee, or Unassigned when nobody owns it", async () => {
  fetchMock.mockResolvedValue(Response.json(rankedCases));
  render(<CasesPage />);
  await screen.findByText("Database outage");

  const [outage, jam] = screen.getAllByRole("article");
  expect(outage).toHaveTextContent("critical");
  expect(outage).toHaveTextContent("Assigned to Maya Chen");
  expect(jam).toHaveTextContent("low");
  expect(jam).toHaveTextContent("Unassigned");
});

it("filters by priority and combines with the status filter", async () => {
  fetchMock.mockResolvedValue(Response.json(rankedCases));
  render(<CasesPage />);
  await screen.findByText("Database outage");
  const user = userEvent.setup();

  await user.selectOptions(screen.getByLabelText("Priority"), "critical");
  expect(screen.getAllByRole("article")).toHaveLength(1);
  expect(screen.getByText("Database outage")).toBeInTheDocument();
  expect(screen.queryByText("Printer jam")).not.toBeInTheDocument();

  await user.click(screen.getByRole("tab", { name: /resolved/i }));
  expect(screen.getByText("No matching cases")).toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "Reset filters" }));
  expect(screen.getAllByRole("article")).toHaveLength(2);
});

it("pages through ten cases and resets to the first page when search, filters, or sorting change", async () => {
  const manyCases = Array.from({ length: 22 }, (_, index) => {
    const number = index + 1;
    return {
      id: `case-${number}`,
      title: `Case ${number}`,
      description: `Details for case ${number}`,
      status: "open",
      priority: number % 2 === 0 ? "low" : "high",
      assigned_engineer: null,
      created_at: new Date(Date.UTC(2026, 8, number)).toISOString(),
    };
  });
  fetchMock.mockResolvedValue(Response.json(manyCases));
  render(<CasesPage />);
  await screen.findByText("Case 22");
  const user = userEvent.setup();

  expect(screen.getAllByRole("article")).toHaveLength(10);
  expect(screen.getByText("Page 1 of 3")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
  await user.click(screen.getByRole("button", { name: "Next" }));
  expect(screen.getByText("Page 2 of 3")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Case 12" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Case 2" })).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Next" }));
  expect(screen.getAllByRole("article")).toHaveLength(2);
  expect(screen.getByText("Page 3 of 3")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
  await user.click(screen.getByRole("button", { name: "Previous" }));
  expect(screen.getByText("Page 2 of 3")).toBeInTheDocument();
  expect(screen.getAllByRole("article")).toHaveLength(10);
  expect(screen.getByRole("link", { name: "Case 12" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Case 3" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Case 2" })).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Next" }));
  expect(screen.getByText("Page 3 of 3")).toBeInTheDocument();
  expect(screen.getAllByRole("article")).toHaveLength(2);

  await user.type(screen.getByLabelText("Search cases"), "Case 1");
  expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Case 19" })).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Next" }));
  expect(screen.getByRole("link", { name: "Case 1" })).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Clear search" }));
  await user.click(screen.getByRole("button", { name: "Next" }));

  await user.selectOptions(screen.getByLabelText("Priority"), "low");
  expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Next" }));
  await user.selectOptions(screen.getByLabelText("Sort by"), "oldest");
  expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
  expect(screen.getAllByRole("article")[0]).toHaveTextContent("Case 2");
});

it("falls back to the last page when the case list shrinks", async () => {
  const manyCases = Array.from({ length: 22 }, (_, index) => {
    const number = index + 1;
    return {
      id: `case-${number}`,
      title: `Case ${number}`,
      description: `Details for case ${number}`,
      status: "open",
      priority: "low",
      assigned_engineer: null,
      created_at: new Date(Date.UTC(2026, 8, number)).toISOString(),
    };
  });
  const { rerender } = render(<CaseList cases={manyCases} />);
  const user = userEvent.setup();

  await user.click(screen.getByRole("button", { name: "Next" }));
  await user.click(screen.getByRole("button", { name: "Next" }));
  expect(screen.getByText("Page 3 of 3")).toBeInTheDocument();

  rerender(<CaseList cases={manyCases.slice(0, 15)} />);

  expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();
  expect(screen.getAllByRole("article")).toHaveLength(5);
  expect(screen.getByRole("link", { name: "Case 5" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Case 1" })).toBeInTheDocument();
});
