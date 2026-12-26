"use server";

import { refresh, updateTag } from "next/cache";
import { z } from "zod";
import { explain, failed, requireStaff, type Result, saved } from "@/lib/admin";
import { emailReady, sendOrderEmail } from "@/lib/email";
import { refreshPayment } from "@/lib/orders";
import { Constants } from "@/lib/supabase/database.types";

const statuses = z.enum(Constants.public.Enums.order_status);

export async function setOrderStatus(id: string, _: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const input = z.object({ status: statuses, note: z.string().trim().max(1000), tracking: z.string().trim().max(100), show: z.literal("on").optional(), mail: z.literal("on").optional() }).safeParse(Object.fromEntries(form));
  if (!input.success) return failed("Check the note and the tracking number.");
  const { status, note, tracking, show, mail } = input.data;
  const { error } = await db.rpc("set_order_status", { p_order: id, p_status: status, p_note: note, p_public: show === "on", p_tracking: tracking });
  if (error) return explain(error);
  if (status === "cancelled" || status === "returned") updateTag("catalog");
  const sent = mail === "on" ? await sendOrderEmail(id, "status") : null;
  refresh();
  if (sent === false) return failed(emailReady ? "Saved, but the e-mail was not sent. See the server log." : "Saved, but no e-mail was sent: outgoing mail is not set up.");
  return saved();
}

export async function recordPayment(id: string, _: Result, form: FormData): Promise<Result> {
  const { db } = await requireStaff();
  const input = z.object({ method: z.enum(Constants.public.Enums.payment_method), status: z.enum(["paid", "refunded"]), amount: z.coerce.number().positive().max(10_000_000), note: z.string().trim().max(500) }).safeParse(Object.fromEntries(form));
  if (!input.success) return failed("Enter the amount received or returned.");
  const v = input.data;
  const { error } = await db.rpc("record_payment", { p_order: id, p_method: v.method, p_status: v.status, p_amount: v.amount, p_note: v.note });
  if (error) return explain(error);
  refresh();
  return saved();
}

export async function askBank(payId: string): Promise<Result> {
  await requireStaff();
  const changed = await refreshPayment(payId);
  refresh();
  return changed ? saved() : failed("The bank has no new status for this payment.");
}
