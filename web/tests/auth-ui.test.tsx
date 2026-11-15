import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import LoginPage from "../app/login/page";
import { AppShell } from "../components/AppShell";

const { login, logout, useAuth, usePathname } = vi.hoisted(() => {
  const login = vi.fn();
  const logout = vi.fn();
  return {
    login,
    logout,
    useAuth: vi.fn(() => ({ login, logout, userName: "Test user" })),
    usePathname: vi.fn(() => "/"),
  };
});
vi.mock("next/navigation", () => ({ usePathname }));
vi.mock("@/components/AuthProvider", () => ({ useAuth }));

describe("current authentication controls", () => {
  beforeEach(() => {
    usePathname.mockReturnValue("/");
    login.mockReset();
    logout.mockReset();
  });

  it("calls the sign-in handler", async () => {
    render(<LoginPage />);

    await userEvent.setup().click(screen.getByRole("button", { name: "Continue with Keycloak" }));

    expect(login).toHaveBeenCalledOnce();
  });

  it("calls the sign-out handler", async () => {
    render(
      <AppShell>
        <p>Workspace content</p>
      </AppShell>,
    );

    await userEvent.setup().click(screen.getByRole("button", { name: "Sign out" }));

    expect(logout).toHaveBeenCalledOnce();
  });
});
