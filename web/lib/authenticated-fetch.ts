"use client";

import { getAccessToken } from "@/lib/keycloak";

export async function authenticatedFetch(
  input: RequestInfo | URL,
  init: RequestInit = {},
): Promise<Response> {
  const token = await getAccessToken();
  const headers = new Headers(init.headers);
  headers.set("authorization", "Bearer " + token);
  return fetch(input, { ...init, headers });
}
