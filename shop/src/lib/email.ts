import "server-only";
import nodemailer from "nodemailer";
import { fill, type I18nText, isLocale, defaultLocale, pick } from "@/i18n/config";
import { getDictionary } from "@/i18n";
import { formatMdl } from "./format";
import { regionName } from "./regions";
import { getBankDetails, getSettings } from "./settings";
import { SITE_URL } from "./supabase/env";
import { serviceClient } from "./supabase/service";

export const emailReady = Boolean(process.env.SMTP_HOST && process.env.EMAIL_FROM);

const escape = (text: string) => text.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);

async function send(message: { to: string; subject: string; html: string; text: string; replyTo?: string }): Promise<boolean> {
  if (!emailReady) return false;
  try {
    const port = Number(process.env.SMTP_PORT ?? 587);
    const transport = nodemailer.createTransport({
      host: process.env.SMTP_HOST, port, secure: port === 465,
      auth: process.env.SMTP_USER ? { user: process.env.SMTP_USER, pass: process.env.SMTP_PASSWORD } : undefined,
      connectionTimeout: 10_000, socketTimeout: 15_000,
    });
    await transport.sendMail({ from: process.env.EMAIL_FROM, ...message });
    return true;
  } catch (error) {
    console.error("E-mail was not sent:", error instanceof Error ? error.message : error);
    return false;
  }
}

/** Order details in the customer's language. Returns true only when the mail server accepted the message. */
export async function sendOrderEmail(orderId: string, kind: "placed" | "status"): Promise<boolean> {
  if (!emailReady) return false;
  const { data: order } = await serviceClient().from("orders").select("*, order_items (name, variant_title, quantity, line_total)").eq("id", orderId).single();
  if (!order) return false;
  const locale = isLocale(order.locale) ? order.locale : defaultLocale;
  const t = getDictionary(locale);
  const { store } = await getSettings();
  const link = `${SITE_URL}/${locale}/order/${order.access_token}`;
  const title = kind === "placed" ? (order.is_demo ? t.order.placedDemo : t.order.placed) : t.order.statuses[order.status];
  const money = (value: number) => formatMdl(Number(value), locale);
  const place = order.delivery_method === "pickup"
    ? `${t.checkout.pickup}${store.pickup_address ? `: ${store.pickup_address}` : ""}`
    : [order.street, order.city, regionName(order.region, locale)].filter(Boolean).join(", ");
  const items = order.order_items.map((item) => {
    const variant = pick(item.variant_title as I18nText | null, locale);
    return { name: pick(item.name as I18nText, locale) + (variant ? ` (${variant})` : "") + ` × ${item.quantity}`, total: money(item.line_total) };
  });
  const totals: [string, string][] = [
    ...(Number(order.discount_total) > 0 ? [[t.cart.discount, `−${money(order.discount_total)}`] as [string, string]] : []),
    [t.cart.shipping, Number(order.shipping_total) === 0 ? t.cart.free : money(order.shipping_total)],
    [t.cart.total, money(order.total)],
  ];
  const bank = order.payment_method === "bank_transfer" && order.payment_status !== "paid" ? await getBankDetails() : null;
  const notes = [
    ...(order.is_demo ? [t.demo.order] : []),
    `${t.order.payment}: ${t.checkout.methods[order.payment_method]} (${t.order.paymentStatuses[order.payment_status]})`,
    `${t.checkout.delivery}: ${place}`,
    ...(order.tracking_number ? [`${t.order.tracking}: ${order.tracking_number}`] : []),
    ...(bank && !order.is_demo ? [`${t.order.bank}: ${bank.beneficiary}, ${bank.iban}, ${bank.bank}. ${t.order.bankText}`] : []),
  ];
  const row = (a: string, b: string, strong = false) =>
    `<tr><td style="padding:6px 0;border-bottom:1px solid #ddd">${strong ? `<b>${escape(a)}</b>` : escape(a)}</td><td style="padding:6px 0;border-bottom:1px solid #ddd;text-align:right;white-space:nowrap">${strong ? `<b>${escape(b)}</b>` : escape(b)}</td></tr>`;
  return send({
    to: order.email,
    replyTo: store.email || undefined,
    subject: `${fill(t.order.title, { number: order.number })}: ${title}`,
    text: [title, "", ...items.map((i) => `${i.name}: ${i.total}`), ...totals.map(([a, b]) => `${a}: ${b}`), "", ...notes, "", link].join("\n"),
    html: `<div style="font-family:Arial,sans-serif;max-width:560px;margin:auto;color:#111"><h1 style="font-size:22px">${escape(title)}</h1><p>${escape(fill(t.order.title, { number: order.number }))}</p><table style="width:100%;border-collapse:collapse">${items.map((i) => row(i.name, i.total)).join("")}${totals.map(([a, b], i) => row(a, b, i === totals.length - 1)).join("")}</table>${notes.map((n) => `<p>${escape(n)}</p>`).join("")}<p><a href="${escape(link)}" style="display:inline-block;background:#111;color:#fff;padding:12px 18px;text-decoration:none">${escape(t.account.view)}</a></p><p style="color:#666">${escape(store.name)}</p></div>`,
  });
}

/** Tells the shop about a new order or message. Uses the public shop address unless ORDER_EMAIL is set. */
export async function notifyShop(subject: string, text: string, replyTo?: string): Promise<boolean> {
  const to = process.env.ORDER_EMAIL || (await getSettings()).store.email;
  return to ? send({ to, subject, text, html: `<p>${escape(text).replaceAll("\n", "<br>")}</p>`, replyTo }) : false;
}
