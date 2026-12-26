"use server";

import { z } from "zod";
import { notifyShop } from "@/lib/email";
import { withinLimit } from "@/lib/request";
import { SITE_URL } from "@/lib/supabase/env";
import { serviceClient } from "@/lib/supabase/service";

export type ContactState = { sentTo?: string; error?: "invalid" | "rate_limited" | "server" };

const input = z.object({
  name: z.string().trim().min(2).max(120),
  email: z.string().trim().toLowerCase().max(254).pipe(z.email()),
  phone: z.string().trim().max(32),
  message: z.string().trim().min(5).max(4000),
  website: z.string().max(200),
});

export async function sendMessage(_: ContactState, form: FormData): Promise<ContactState> {
  const parsed = input.safeParse(Object.fromEntries(form));
  if (!parsed.success) return { error: "invalid" };
  const { website, ...message } = parsed.data;
  // People never see this field, programs fill it in.
  if (website) return { error: "invalid" };
  try {
    if (!(await withinLimit("contact", 5, 3600))) return { error: "rate_limited" };
    const { error } = await serviceClient().from("contact_messages").insert(message);
    if (error) throw new Error(error.message);
  } catch (error) {
    console.error("sendMessage:", error instanceof Error ? error.message : error);
    return { error: "server" };
  }
  await notifyShop(`Message from ${message.name}`, `${message.message}\n\n${message.name}, ${message.email}${message.phone && `, ${message.phone}`}\n${SITE_URL}/admin/messages`, message.email);
  return { sentTo: message.email };
}
