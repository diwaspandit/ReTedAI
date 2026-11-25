"use client";

import { useState } from "react";

import { useAuth } from "@/components/AuthProvider";

export default function LoginPage() {
  const { login } = useAuth();
  const [error, setError] = useState("");
  const [isSigningIn, setIsSigningIn] = useState(false);

  async function signIn() {
    setError("");
    setIsSigningIn(true);
    try {
      await login();
    } catch {
      setError("Sign-in could not be started. Please try again.");
      setIsSigningIn(false);
    }
  }

  return (
    <main className="authPage">
      <section className="panel" aria-labelledby="login-heading">
        <p className="eyebrow">Retedai IT Support Platform</p>
        <h1 id="login-heading">Sign in to your workspace</h1>
        <p className="muted">Continue securely with your organization’s sign-in service.</p>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="button" onClick={signIn} disabled={isSigningIn}>
          {isSigningIn ? "Connecting…" : "Continue with Keycloak"}
        </button>
      </section>
    </main>
  );
}
