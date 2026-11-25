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

function pageResponse(prefix: string, count: number, hasMore: boolean) {
  const pageResults = Array.from({ length: count }, (_, index) => ({
    ...results[0],
    id: `${prefix}-${index}`,
    title: `${prefix} result ${index}`,
  }));
  return Response.json(pageResults, { headers: { "X-Has-More": String(hasMore) } });
}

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

  it("moves between pages using the last submitted query", async () => {
    const user = userEvent.setup();
    authenticatedFetchMock.mockImplementation(async (input) => {
      const requestUrl = new URL(String(input), "http://localhost");
      const offset = requestUrl.searchParams.get("offset");
      if (offset === "10") return pageResponse("second", 10, true);
      if (offset === "0") return pageResponse("first", 10, true);
      return Response.json([]);
    });
    render(<KnowledgePage />);

    const input = screen.getByRole("combobox", { name: /keywords/i });
    fireEvent.change(input, { target: { value: "vpn" } });
    await user.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByText("first result 0")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Next" })).toBeEnabled();

    fireEvent.change(input, { target: { value: "draft" } });
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("second result 0")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeEnabled();

    await user.click(screen.getByRole("button", { name: "Previous" }));
    expect(await screen.findByText("first result 0")).toBeInTheDocument();

    const pageRequests = authenticatedFetchMock.mock.calls
      .map(([url]) => String(url))
      .filter((url) => url.includes("&offset="));
    expect(pageRequests).toContain("/api/knowledge/search?q=vpn&offset=0");
    expect(pageRequests).toContain("/api/knowledge/search?q=vpn&offset=10");
    expect(pageRequests).not.toContain("/api/knowledge/search?q=draft&offset=10");
  });

  it("disables Next on the last page", async () => {
    const user = userEvent.setup();
    authenticatedFetchMock.mockImplementation(async (input) => {
      const requestUrl = new URL(String(input), "http://localhost");
      const offset = requestUrl.searchParams.get("offset");
      return offset === "10"
        ? pageResponse("last", 1, false)
        : pageResponse("first", 10, true);
    });
    render(<KnowledgePage />);

    fireEvent.change(screen.getByRole("combobox", { name: /keywords/i }), {
      target: { value: "vpn" },
    });
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("first result 0")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("last result 0")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Previous" })).toBeEnabled();
  });

  it("starts a new submitted search at offset zero", async () => {
    const user = userEvent.setup();
    authenticatedFetchMock.mockImplementation(async (input) => {
      const requestUrl = new URL(String(input), "http://localhost");
      const query = requestUrl.searchParams.get("q");
      const offset = requestUrl.searchParams.get("offset");
      if (query === "old" && offset === "10") return pageResponse("old-second", 10, true);
      if (query === "new") return pageResponse("new-first", 1, false);
      return pageResponse("old-first", 10, true);
    });
    render(<KnowledgePage />);

    const input = screen.getByRole("combobox", { name: /keywords/i });
    fireEvent.change(input, { target: { value: "old" } });
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("old-first result 0")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("old-second result 0")).toBeInTheDocument();

    fireEvent.change(input, { target: { value: "new" } });
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("new-first result 0")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();

    expect(authenticatedFetchMock.mock.calls.map(([url]) => String(url))).toContain(
      "/api/knowledge/search?q=new&offset=0",
    );
  });

  it("keeps the current page and controls after Previous or Next fails, allowing retry", async () => {
    const user = userEvent.setup();
    let firstPageRequests = 0;
    let secondPageRequests = 0;
    authenticatedFetchMock.mockImplementation(async (input) => {
      const requestUrl = new URL(String(input), "http://localhost");
      const offset = requestUrl.searchParams.get("offset");
      if (offset === "0") {
        firstPageRequests += 1;
        return firstPageRequests === 2
          ? new Response(null, { status: 503 })
          : pageResponse("first", 10, true);
      }
      if (offset === "10") {
        secondPageRequests += 1;
        return secondPageRequests === 1
          ? new Response(null, { status: 503 })
          : pageResponse("second", 10, true);
      }
      return Response.json([]);
    });
    render(<KnowledgePage />);

    fireEvent.change(screen.getByRole("combobox", { name: /keywords/i }), {
      target: { value: "vpn" },
    });
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("first result 0")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Search is temporarily unavailable. Please try again.",
    );
    expect(screen.getByText("first result 0")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("second result 0")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeEnabled();

    await user.click(screen.getByRole("button", { name: "Previous" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Search is temporarily unavailable. Please try again.",
    );
    expect(screen.getByText("second result 0")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Next" })).toBeEnabled();

    await user.click(screen.getByRole("button", { name: "Previous" }));
    expect(await screen.findByText("first result 0")).toBeInTheDocument();
  });

  it("keeps Previous available when a later page succeeds with no results", async () => {
    const user = userEvent.setup();
    authenticatedFetchMock.mockImplementation(async (input) => {
      const requestUrl = new URL(String(input), "http://localhost");
      if (requestUrl.searchParams.get("offset") === "10") {
        return Response.json([], { headers: { "X-Has-More": "false" } });
      }
      return pageResponse("first", 10, true);
    });
    render(<KnowledgePage />);

    fireEvent.change(screen.getByRole("combobox", { name: /keywords/i }), {
      target: { value: "vpn" },
    });
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("first result 0")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("No matching guidance found")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Previous" }));
    expect(await screen.findByText("first result 0")).toBeInTheDocument();
  });
});
