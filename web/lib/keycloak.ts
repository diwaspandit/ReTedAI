"use client";

import Keycloak from "keycloak-js";

const keycloak = new Keycloak({
  url: process.env.NEXT_PUBLIC_KEYCLOAK_URL ?? "http://localhost:8180",
  realm: process.env.NEXT_PUBLIC_KEYCLOAK_REALM ?? "retedai",
  clientId: process.env.NEXT_PUBLIC_KEYCLOAK_CLIENT_ID ?? "retedai-web",
});

let initialization: Promise<boolean> | undefined;

export function initializeKeycloak(): Promise<boolean> {
  initialization ??= keycloak.init({
    onLoad: "check-sso",
    pkceMethod: "S256",
    checkLoginIframe: false,
  });
  return initialization;
}

export async function getAccessToken(): Promise<string> {
  if (!keycloak.authenticated) {
    throw new Error("Sign in is required to continue.");
  }

  await keycloak.updateToken(30);
  if (!keycloak.token) {
    throw new Error("Your sign-in has expired. Please sign in again.");
  }
  return keycloak.token;
}

export function beginLogin(): Promise<void> {
  return keycloak.login({ redirectUri: window.location.href });
}

export function beginLogout(): Promise<void> {
  return keycloak.logout({ redirectUri: `${window.location.origin}/login` });
}

export function getUserName(): string {
  const claims = keycloak.tokenParsed;
  return claims?.name ?? claims?.preferred_username ?? "Signed in";
}
