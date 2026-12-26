import "server-only";
import { emailReady } from "./email";
import { maibReady } from "./payments/maib";
import { getBankDetails, getSettings, getZones } from "./settings";
import { SITE_URL } from "./supabase/env";
import { serviceClient } from "./supabase/service";

export type Step = { done: boolean; title: string; text: string; href?: string };

/** What still separates this site from a shop that may take real orders. Steps nobody can check by program say so. */
export async function launchSteps(): Promise<{ checked: Step[]; byHand: Omit<Step, "done">[] }> {
  const db = serviceClient();
  const count = { count: "exact", head: true } as const;
  const [{ store, commerce }, zones, bank, demo, active, noPhoto] = await Promise.all([
    getSettings(), getZones(), getBankDetails(), db.from("products").select("id", count).eq("is_demo", true), db.from("products").select("id", count).eq("status", "active").eq("is_demo", false),
    db.from("products").select("id, product_media (id)").eq("status", "active").eq("is_demo", false),
  ]);
  const withoutPhotos = noPhoto.data?.filter((p) => !p.product_media.length).length ?? 0;
  const payment = commerce.cod_enabled || commerce.pickup_enabled || (commerce.bank_transfer_enabled && bank) || (commerce.maib_enabled && maibReady);
  return {
    checked: [
      { done: !demo.count, title: "Sample products are removed", text: demo.count ? `${demo.count} sample products are still in the shop. Remove them with their orders in Settings once your own are in.` : "Only your own products are listed.", href: "/admin/settings#demo" },
      { done: (active.count ?? 0) > 0 && !withoutPhotos, title: "Your products are for sale", text: `${active.count ?? 0} active products${withoutPhotos ? `, ${withoutPhotos} without photos` : ""}.`, href: "/admin/products" },
      { done: Boolean(store.phone && store.email && store.address), title: "Contact details", text: "Phone, e-mail and address appear in the footer and on the contact page.", href: "/admin/settings#store" },
      { done: Boolean(store.legal_name && store.idno), title: "Company name and IDNO", text: "An online shop has to name the company behind it. The bank asks for this too.", href: "/admin/settings#store" },
      { done: !commerce.pickup_enabled || Boolean(store.pickup_address), title: "Pickup address", text: "Customers who choose pickup need to know where to go.", href: "/admin/settings#store" },
      { done: zones.length > 0, title: "Delivery zones", text: "The amounts that came with the site are examples. Compare them with your courier's price list.", href: "/admin/settings#zones" },
      { done: Boolean(payment), title: "At least one payment method", text: "Cash, pickup, bank transfer or card.", href: "/admin/settings#payments" },
      { done: !commerce.bank_transfer_enabled || Boolean(bank), title: "Bank details for transfers", text: "Shown on orders paid by transfer.", href: "/admin/settings#bank" },
      { done: !commerce.maib_enabled || maibReady, title: "maib keys", text: maibReady ? "The keys are set on the server." : "Set MAIB_PROJECT_ID, MAIB_PROJECT_SECRET and MAIB_SIGNATURE_KEY on the server to take cards." },
      { done: emailReady, title: "Outgoing e-mail", text: "Set SMTP_HOST and EMAIL_FROM on the server, or customers get no order confirmation." },
      { done: SITE_URL.startsWith("https://") && !SITE_URL.includes("localhost"), title: "Public address", text: `NEXT_PUBLIC_SITE_URL is ${SITE_URL}. Links in e-mails and search engines use it.` },
    ],
    byHand: [
      { title: "Photo rights", text: "The product photos come from the manufacturers and dealers. Ask your supplier for their dealer photo kit or for permission; each photo's source is in the product editor." },
      { title: "Legal texts", text: "Have a lawyer read Terms, Privacy, Returns and Warranty. They are a starting point written without one.", href: "/admin/content" },
      { title: "maib and card logos", text: "maib requires its own, Visa's and Mastercard's logos on the site before card payments go live. The bank supplies the files." },
      { title: "A test order", text: "Place one real order per payment method and cancel or refund it." },
    ],
  };
}
