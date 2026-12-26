import "server-only";
import { createHash, timingSafeEqual } from "node:crypto";

/**
 * maib e-commerce checkout (https://docs.maibmerchants.md). The customer pays on the bank's page; the bank then calls
 * /api/payments/maib/callback. The result is trusted only after the signature matches and pay-info confirms it.
 */
const BASE = process.env.MAIB_API_URL ?? "https://api.maibmerchants.md";
export const maibReady = Boolean(process.env.MAIB_PROJECT_ID && process.env.MAIB_PROJECT_SECRET && process.env.MAIB_SIGNATURE_KEY);

type Envelope<T> = { ok: boolean; result?: T; errors?: { errorCode: string; errorMessage: string }[] };

async function call<T>(path: string, init: { method: "GET" | "POST"; token?: string; body?: unknown }): Promise<T> {
  const response = await fetch(`${BASE}/v1/${path}`, {
    method: init.method,
    // maib rejects GET requests that carry a content type.
    headers: { ...(init.body ? { "Content-Type": "application/json" } : {}), ...(init.token ? { Authorization: `Bearer ${init.token}` } : {}) },
    body: init.body ? JSON.stringify(init.body) : undefined,
    signal: AbortSignal.timeout(15_000),
    cache: "no-store",
  });
  const data = (await response.json().catch(() => null)) as Envelope<T> | null;
  if (!data?.ok || !data.result) {
    const reason = data?.errors?.map((e) => `${e.errorCode} ${e.errorMessage}`).join("; ") ?? `HTTP ${response.status}`;
    throw new Error(`maib ${path.split("/")[0]}: ${reason}`);
  }
  return data.result;
}

let cached: { token: string; until: number } | null = null;

async function accessToken(): Promise<string> {
  if (cached && cached.until > Date.now()) return cached.token;
  const result = await call<{ accessToken: string; expiresIn: number }>("generate-token", {
    method: "POST",
    body: { projectId: process.env.MAIB_PROJECT_ID, projectSecret: process.env.MAIB_PROJECT_SECRET },
  });
  cached = { token: result.accessToken, until: Date.now() + (result.expiresIn - 30) * 1000 };
  return result.accessToken;
}

export type MaibOrder = {
  number: string; amount: number; locale: "ro" | "ru" | "en"; name: string; email: string; phone: string; ip: string;
  callbackUrl: string; okUrl: string; failUrl: string;
};

export async function startPayment(order: MaibOrder): Promise<{ payId: string; payUrl: string }> {
  return call("pay", {
    method: "POST",
    token: await accessToken(),
    body: {
      amount: order.amount,
      currency: "MDL",
      // The field holds 15 characters, so an IPv6 address does not fit.
      clientIp: /^\d{1,3}(\.\d{1,3}){3}$/.test(order.ip) ? order.ip : "0.0.0.0",
      language: order.locale,
      description: `Order ${order.number}`,
      clientName: order.name.slice(0, 128),
      email: order.email.length <= 40 ? order.email : undefined,
      phone: order.phone.slice(0, 40),
      orderId: order.number,
      callbackUrl: order.callbackUrl,
      okUrl: order.okUrl,
      failUrl: order.failUrl,
    },
  });
}

export type MaibInfo = { payId: string; orderId?: string; status: string; amount: number; currency: string };

export const paymentInfo = async (payId: string) =>
  call<MaibInfo>(`pay-info/${encodeURIComponent(payId)}`, { method: "GET", token: await accessToken() });

export function mapStatus(status: string): "paid" | "failed" | "pending" | "refunded" {
  if (status === "OK") return "paid";
  if (status === "REVERSED") return "refunded";
  if (status === "CREATED" || status === "PENDING") return "pending";
  return "failed";
}

/** Values of `result` in key order (nested objects too), then the signature key, joined with ":"; SHA-256 in base64. */
export function signatureFor(result: Record<string, unknown>, key: string): string {
  const values = (record: Record<string, unknown>): string[] =>
    Object.keys(record)
      .sort()
      .flatMap((name) => {
        const value = record[name];
        return value !== null && typeof value === "object" ? values(value as Record<string, unknown>) : [String(value ?? "")];
      });
  return createHash("sha256").update([...values(result), key].join(":")).digest("base64");
}

export function isSigned(result: Record<string, unknown>, signature: string): boolean {
  const expected = Buffer.from(signatureFor(result, process.env.MAIB_SIGNATURE_KEY ?? ""));
  const received = Buffer.from(signature);
  return expected.length === received.length && timingSafeEqual(expected, received);
}
