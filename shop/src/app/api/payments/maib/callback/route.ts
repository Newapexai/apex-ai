import { isSigned, maibReady } from "@/lib/payments/maib";
import { refreshPayment } from "@/lib/orders";

/** maib reports a payment here. The message is only a hint: the amount and status are read back from the bank. */
export async function POST(request: Request) {
  if (!maibReady) return new Response("Not configured", { status: 404 });
  const body = (await request.json().catch(() => null)) as { result?: Record<string, unknown>; signature?: string } | null;
  if (!body?.result || typeof body.signature !== "string" || !isSigned(body.result, body.signature)) return new Response("Invalid signature", { status: 401 });
  await refreshPayment(String(body.result.payId));
  return new Response("OK");
}
