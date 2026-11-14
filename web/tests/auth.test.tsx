import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthBoundary } from "../components/AuthBoundary";
import { AuthProvider } from "../components/AuthProvider";
import LoginPage from "../app/login/page";

const { beginLogin, beginLogout, getUserName, initializeKeycloak, replace, usePathname } =
  vi.hoisted(() => ({
    beginLogin: vi.fn(),
    beginLogout: vi.fn(),
    getUserName: vi.fn(),
    initializeKeycloak: vi.fn(),
    replace: vi.fn(),
    usePathname: vi.fn(() => "/"),
  }));

vi.mock("@/lib/keycloak", () => ({
  beginLogin,
  beginLogout,
  getUserName,
  initializeKeycloak,
}));

vi.mock("next/navigation", () => ({
  usePathname,
  useRouter: () => ({ replace }),
}));

function renderProtectedPage() {
  return render(
    <AuthProvider>
      <AuthBoundary>
        <h2>Protected workspace</h2>
      </AuthBoundary>
    </AuthProvider>,
  );
}

describe("authentication UI", () => {
  beforeEach(() => {
    beginLogin.mockResolvedValue(undefined);
    beginLogout.mockResolvedValue(undefined);
    getUserName.mockReturnValue("Ada Lovelace");
    initializeKeycloak.mockResolvedValue(true);
    replace.mockReset();
    usePathname.mockReturnValue("/");
    window.history.replaceState({}, "", "/");
  });

  it("starts Keycloak sign-in from the login page", async () => {
    initializeKeycloak.mockResolvedValue(false);
    usePathname.mockReturnValue("/login");

    render(
      <AuthProvider>
        <AuthBoundary>
          <LoginPage />
        </AuthBoundary>
      </AuthProvider>,
    );

    await userEvent.click(
      await screen.findByRole("button", { name: "Continue with Keycloak" }),
    );

    expect(beginLogin).toHaveBeenCalledOnce();
  });

  it("starts Keycloak sign-out from the protected page", async () => {
    usePathname.mockReturnValue("/cases/123");
    renderProtectedPage();

    await userEvent.click(await screen.findByRole("button", { name: "Sign out" }));

    expect(beginLogout).toHaveBeenCalledOnce();
  });

  it("redirects signed-out users to login", async () => {
    initializeKeycloak.mockResolvedValue(false);
    usePathname.mockReturnValue("/cases/123");

    renderProtectedPage();

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/login?returnTo=%2Fcases%2F123");
    });
    expect(screen.queryByText("Protected workspace")).not.toBeInTheDocument();
  });

  it("returns signed-in users to their requested page from login", async () => {
    usePathname.mockReturnValue("/login");
    window.history.replaceState({}, "", "/login?returnTo=%2Fcases%2F123");

    render(
      <AuthProvider>
        <AuthBoundary>
          <LoginPage />
        </AuthBoundary>
      </AuthProvider>,
    );

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/cases/123");
    });
  });

  it("shows the protected page to signed-in users", async () => {
    usePathname.mockReturnValue("/cases/123");

    renderProtectedPage();

    expect(await screen.findByText("Protected workspace")).toBeInTheDocument();
    expect(screen.getByText("Ada Lovelace")).toBeInTheDocument();
  });
});
