"use client";

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

export async function api<T = unknown>(path: string, method: "GET" | "POST" | "PUT" | "DELETE" = "GET", body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api${path}`, { method, headers: body === undefined ? undefined : { "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body), cache: "no-store" });
  } catch {
    throw new ApiError("The server cannot be reached. Please check your connection.", 0);
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    if (r.status === 401 && location.pathname !== "/login") location.assign("/login");
    throw new ApiError((data as { error?: string } | null)?.error ?? `The server answered with an error (${r.status}).`, r.status);
  }
  return data as T;
}

export const message = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");
