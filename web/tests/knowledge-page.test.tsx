import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { authenticatedFetch } from "@/lib/authenticated-fetch";
import KnowledgePage from "../app/knowledge/page";

vi.mock("@/lib/authenticated-fetch", () => ({
  authenticatedFetch: vi.fn(),
}));

const results = [
  {
    id: "document-1",
    type: "past_case",
    title: "VPN connection recovery",
    snippet: "Restart the <mark>VPN</mark> service.",
    content: "Restart the VPN service.\nThen verify the user's connection.",
    chunk: "Restart the VPN service.",
    source_ref: "case-123",
    score: 0.82,
  },
];

const resultDetail = {
  id: "document-1",
  type: "past_case",
  title: "VPN connection recovery",
  content: "Full details loaded from the selected document.\nThen verify the user's connection.",
  source_ref: "case-123",
};

const authenticatedFetchMock = vi.mocked(authenticatedFetch);

beforeEach(() => {
  authenticatedFetchMock.mockReset();
  authenticatedFetchMock.mockResolvedValue(Response.json(results));
});

describe("Knowledge search results", () => {
  it("shows source information and opens the full result", async () => {
    const user = userEvent.setup();
    authenticatedFetchMock
      .mockResolvedValueOnce(Response.json(results))
      .mockResolvedValueOnce(Response.json(resultDetail));
    render(<KnowledgePage />);

    fireEvent.change(screen.getByRole("combobox", { name: /keywords/i }), {
      target: { value: "V" },
    });
    await user.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByText("Previous case")).toBeInTheDocument();
    expect(screen.getByText(/Restart the/)).toBeInTheDocument();
    expect(screen.getByText("Source reference: case-123")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Open result" }));

    const detailHeading = screen.getByRole("heading", { name: "VPN connection recovery" });
    expect(detailHeading).toHaveFocus();
    expect(screen.getByText(/Then verify the user's connection\./)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Back to search results" })).toBeInTheDocument();
    expect(authenticatedFetchMock).toHaveBeenLastCalledWith(
      "/api/knowledge/documents/document-1",
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );
  });

  it("opens by keyboard and returns to the same results without another request", async () => {
    const user = userEvent.setup();
    authenticatedFetchMock
      .mockResolvedValueOnce(Response.json(results))
      .mockResolvedValueOnce(Response.json(resultDetail));
    render(<KnowledgePage />);

    fireEvent.change(screen.getByRole("combobox", { name: /keywords/i }), {
      target: { value: "V" },
    });
    await user.click(screen.getByRole("button", { name: "Search" }));
    const opener = await screen.findByRole("button", { name: "Open result" });

    opener.focus();
    await user.keyboard("{Enter}");
    expect(screen.getByRole("heading", { name: "VPN connection recovery" })).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Back to search results" }));

    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Open result" })).toHaveFocus(),
    );
    expect(screen.getByRole("combobox", { name: /keywords/i })).toHaveValue("V");
    expect(screen.getByText("VPN connection recovery")).toBeInTheDocument();
    expect(authenticatedFetchMock).toHaveBeenCalledTimes(2);
    expect(authenticatedFetchMock.mock.calls.filter(([url]) => String(url).includes("/search"))).toHaveLength(1);
  });

  it("keeps a return path and shows an error when the detail endpoint returns not found", async () => {
    const user = userEvent.setup();
    authenticatedFetchMock
      .mockResolvedValueOnce(Response.json(results))
      .mockResolvedValueOnce(Response.json({ detail: "Knowledge result not found" }, { status: 404 }));
    render(<KnowledgePage />);

    fireEvent.change(screen.getByRole("combobox", { name: /keywords/i }), {
      target: { value: "V" },
    });
    await user.click(screen.getByRole("button", { name: "Search" }));
    await user.click(await screen.findByRole("button", { name: "Open result" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "This knowledge result is no longer available.",
    );
    await user.click(screen.getByRole("button", { name: "Back to search results" }));
    expect(await screen.findByRole("button", { name: "Open result" })).toHaveFocus();
    expect(authenticatedFetchMock.mock.calls.filter(([url]) => String(url).includes("/search"))).toHaveLength(1);
  });

  it("does not offer to open a result with no content", async () => {
    const user = userEvent.setup();
    authenticatedFetchMock.mockResolvedValueOnce(Response.json([
      { ...results[0], content: "" },
    ]));
    render(<KnowledgePage />);

    fireEvent.change(screen.getByRole("combobox", { name: /keywords/i }), {
      target: { value: "V" },
    });
    await user.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByText("VPN connection recovery")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Open result" })).not.toBeInTheDocument();
  });
});
