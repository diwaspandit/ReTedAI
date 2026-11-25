"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";
import { useAuth } from "@/components/AuthProvider";

const navigation = [
  { href: "/", label: "Cases", icon: "grid" },
  { href: "/cases/new", label: "New case", icon: "plus" },
  { href: "/knowledge", label: "Knowledge Base", icon: "book" },
] as const;

function pageHeading(pathname: string) {
  if (pathname === "/knowledge") {
    return {
      title: "Knowledge Base",
      subtitle: "Search runbooks and previous support cases",
    };
  }
  if (pathname === "/cases/new") {
    return {
      title: "New case",
      subtitle: "Capture an issue for the support team",
    };
  }
  if (pathname.startsWith("/cases/")) {
    return {
      title: "Case details",
      subtitle: "Review, assign, and investigate this support case",
    };
  }
  return {
    title: "Cases",
    subtitle: "Queue, assignment, and approvals for the support team",
  };
}

function NavIcon({ name }: { name: (typeof navigation)[number]["icon"] }) {
  if (name === "plus") {
    return <span className="navIcon navIconPlus" aria-hidden="true">+</span>;
  }
  if (name === "book") {
    return <span className="navIcon navIconBook" aria-hidden="true">▤</span>;
  }
  return <span className="navIcon navIconGrid" aria-hidden="true"><i /><i /><i /><i /></span>;
}

function PlatformIcon({ name }: { name: "team" | "health" | "notifications" }) {
  const paths = {
    team: (
      <>
        <circle cx="9" cy="8" r="3" />
        <path d="M3.5 19v-1a5.5 5.5 0 0 1 11 0v1z" />
        <path d="M16 5.4a3 3 0 0 1 0 5.8M17 14a4.5 4.5 0 0 1 3.5 4.4v.6h-3" />
      </>
    ),
    health: <path d="M3 12h4l2.5-6 4.5 12 2.5-6H21" />,
    notifications: (
      <>
        <path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" />
        <path d="M10 21h4" />
      </>
    ),
  };

  return (
    <span className="navIcon navIconSvg" aria-hidden="true">
      <svg viewBox="0 0 24 24">{paths[name]}</svg>
    </span>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { userName, logout } = useAuth();
  const [logoutError, setLogoutError] = useState("");
  if (pathname === "/login") return children;
  const heading = pageHeading(pathname);

  async function signOut() {
    setLogoutError("");
    try {
      await logout();
    } catch {
      setLogoutError("Sign out could not be completed. Please try again.");
    }
  }

  return (
    <div className="appShell">
      <aside className="sidebar">
        <Link className="brandBlock" href="/" aria-label="Retedai IT Support Platform home">
          <span className="brandMark" aria-hidden="true"><i /><i /><i /></span>
          <span className="brandName">Retedai</span>
          <span className="brandCaption">IT SUPPORT PLATFORM</span>
        </Link>

        <nav className="primaryNav" aria-label="Primary navigation">
          <p className="navSectionLabel">Workspace</p>
          {navigation.map((item) => {
            const active = item.href === "/"
              ? pathname === "/" || (pathname.startsWith("/cases/") && pathname !== "/cases/new")
              : pathname === item.href;
            return (
              <Link
                aria-current={active ? "page" : undefined}
                className={active ? "navLink active" : "navLink"}
                href={item.href}
                key={item.href}
              >
                <NavIcon name={item.icon} />
                <span>{item.label}</span>
              </Link>
            );
          })}
          <p className="navSectionLabel navSectionLabelPlatform">Platform</p>
          <span className="navLink navLinkUnavailable" aria-disabled="true" title="Not available yet">
            <PlatformIcon name="team" />
            <span>Team &amp; Routing</span>
            <span className="comingSoon">Soon</span>
          </span>
          <span className="navLink navLinkUnavailable" aria-disabled="true" title="Not available yet">
            <PlatformIcon name="health" />
            <span>Platform Health</span>
            <span className="comingSoon">Soon</span>
          </span>
          <span className="navLink navLinkUnavailable" aria-disabled="true" title="Not available yet">
            <PlatformIcon name="notifications" />
            <span>Notifications</span>
            <span className="comingSoon">Soon</span>
          </span>
        </nav>

        <div className="sidebarFooter">
          <span className="workspaceAvatar" aria-hidden="true">R</span>
          <span><strong>Support workspace</strong><small>IT support team</small></span>
        </div>
      </aside>

      <div className="appMain">
        <header className="topBar">
          <div>
            <p className="topBarEyebrow">Retedai workspace</p>
            <h1>{heading.title}</h1>
            <p className="topBarSubtitle">{heading.subtitle}</p>
          </div>
          <div className="topBarActions">
            <span className="muted">{userName}</span>
            <button
              type="button"
              className="buttonQuiet"
              onClick={() => void signOut()}
            >
              Sign out
            </button>
          </div>
        </header>
        {logoutError && <p className="error" role="alert">{logoutError}</p>}
        <main>{children}</main>
      </div>
    </div>
  );
}
