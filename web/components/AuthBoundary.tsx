"use client";

import { useEffect, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";

import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";

function returnPath(): string {
  const requested = new URLSearchParams(window.location.search).get("returnTo");
  if (!requested?.startsWith("/")) return "/";
  const destination = new URL(requested, window.location.origin);
  return destination.origin === window.location.origin
    ? `${destination.pathname}${destination.search}${destination.hash}`
    : "/";
}

export function AuthBoundary({ children }: { children: ReactNode }) {
  const { state, error } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const isLogin = pathname === "/login";

  useEffect(() => {
    if (state === "authenticated" && isLogin) {
      router.replace(returnPath());
    } else if (state === "anonymous" && !isLogin) {
      router.replace(`/login?returnTo=${encodeURIComponent(pathname)}`);
    }
  }, [isLogin, pathname, router, state]);

  if (state === "loading") {
    return <main aria-live="polite">Checking your sign-in…</main>;
  }
  if (state === "error") {
    return (
      <main role="alert">
        {error} <button type="button" onClick={() => window.location.reload()}>Retry</button>
      </main>
    );
  }
  if (isLogin) {
    return state === "authenticated" ? null : children;
  }
  if (state !== "authenticated") return null;
  return <AppShell>{children}</AppShell>;
}
