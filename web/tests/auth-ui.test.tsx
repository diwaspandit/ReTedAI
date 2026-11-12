import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import LoginPage from "../app/login/page";
import { AppShell } from "../components/AppShell";

const { usePathname } = vi.hoisted(() => ({ usePathname: vi.fn(() => "/") }));
vi.mock("next/navigation", () => ({ usePathname }));

describe("current authentication controls", () => {
  beforeEach(() => {
    usePathname.mockReturnValue("/");
  });

  it("shows the sign-in control as unavailable", () => {
    render(<LoginPage />);

    expect(screen.getByRole("button", { name: "Continue with Keycloak" })).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent(
      "Sign-in will be enabled when authentication integration is connected.",
    );
  });

  it("shows the sign-out control as unavailable", () => {
    render(
      <AppShell>
        <p>Workspace content</p>
      </AppShell>,
    );

    expect(screen.getByRole("button", { name: "Sign out" })).toBeDisabled();
  });
});
