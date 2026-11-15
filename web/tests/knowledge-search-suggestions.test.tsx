import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import KnowledgePage from "../app/knowledge/page";
import { authenticatedFetch } from "../lib/authenticated-fetch";

vi.mock("../lib/authenticated-fetch", () => ({ authenticatedFetch: vi.fn() }));

beforeEach(() => vi.resetAllMocks());

it("offers knowledge titles as the user types", async () => {
  vi.mocked(authenticatedFetch).mockResolvedValue(Response.json([
    { id: "doc-1", title: "VPN troubleshooting" },
    { id: "doc-2", title: "VPN troubleshooting" },
    { id: "doc-3", title: "VPN connection guide" },
  ]));
  render(<KnowledgePage />);
  const user = userEvent.setup();
  const input = screen.getByRole("combobox", { name: /keywords/i });

  await user.type(input, "vpn");
  await waitFor(() => {
    expect(document.querySelector('#knowledge-suggestions option[value="VPN troubleshooting"]')).toBeInTheDocument();
  });

  expect(input).toHaveAttribute("list", "knowledge-suggestions");
  expect(document.querySelectorAll("#knowledge-suggestions option")).toHaveLength(2);
  expect(authenticatedFetch).toHaveBeenCalledWith(
    "/api/knowledge/search?q=vpn",
    expect.objectContaining({ signal: expect.any(AbortSignal) }),
  );
});

it("shows a clear message when knowledge suggestions are unavailable", async () => {
  vi.mocked(authenticatedFetch).mockResolvedValue(new Response(null, { status: 503 }));
  render(<KnowledgePage />);
  const user = userEvent.setup();

  await user.type(screen.getByRole("combobox", { name: /keywords/i }), "vpn");
  expect(await screen.findByText("Suggestions are temporarily unavailable.")).toBeInTheDocument();
});
