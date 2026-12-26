import { createClient } from "@supabase/supabase-js";
import { expect, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";

const env = Object.fromEntries(
  readFileSync(".env.local", "utf8").split("\n").filter((l) => /^[A-Z]/.test(l)).map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1).replace(/^"|"$/g, "")]),
);
if (!/127\.0\.0\.1|localhost/.test(env.NEXT_PUBLIC_SUPABASE_URL)) throw new Error("The end-to-end tests write orders and users. They run only against a local Supabase.");
export const db = createClient(env.NEXT_PUBLIC_SUPABASE_URL, env.SUPABASE_SECRET_KEY, { auth: { persistSession: false } });

export const unique = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;

/** Waits until React has taken over the server's HTML, so a click is not lost. A person is never that fast. */
export const hydrated = (page: Page) =>
  page.waitForFunction(() => [...document.querySelectorAll("main button, main form")].some((e) => Object.keys(e).some((k) => k.startsWith("__reactProps"))));

export async function addToCart(page: Page, slug: string, locale = "ro") {
  await page.goto(`/${locale}/product/${slug}`);
  await hydrated(page);
  await page.getByRole("button", { name: /Adaugă în coș|Add to cart|В корзину/ }).first().click();
  await expect(page.getByRole("status").filter({ hasText: /adăugat|added|добавлен/i })).toBeVisible();
}

/* Next keeps earlier pages hidden in the DOM. Roles skip them; labels do not. */
export async function fillContact(page: Page, email: string) {
  await page.getByRole("textbox", { name: "Nume și prenume" }).fill("Ana Popescu");
  await page.getByRole("textbox", { name: "E-mail" }).fill(email);
  await page.getByRole("textbox", { name: "Telefon" }).fill("069 123 456");
}

/** The newest message for an address from the local mail catcher. */
export async function mailFor(email: string): Promise<{ subject: string; html: string }> {
  let found: { subject: string; html: string } | null = null;
  await expect.poll(async () => {
    const list = await (await fetch(`http://127.0.0.1:54324/api/v1/search?query=${encodeURIComponent(`to:${email}`)}`)).json();
    if (!list.messages?.length) return false;
    const message = await (await fetch(`http://127.0.0.1:54324/api/v1/message/${list.messages[0].ID}`)).json();
    found = { subject: message.Subject, html: message.HTML };
    return true;
  }, { timeout: 15_000 }).toBe(true);
  return found!;
}

export async function makeUser(role: "customer" | "staff" | "admin" = "customer") {
  const email = `${role}-${unique()}@example.com`;
  const password = `Pass-${unique()}`;
  const { data, error } = await db.auth.admin.createUser({ email, password, email_confirm: true, user_metadata: { full_name: "Ion Rusu", locale: "ro" } });
  if (error) throw error;
  if (role !== "customer") {
    const { error: failed } = await db.from("profiles").update({ role }).eq("id", data.user.id);
    if (failed) throw failed;
  }
  return { id: data.user.id, email, password };
}

export async function signIn(page: Page, user: { email: string; password: string }, next = "") {
  await page.goto(`/ro/login${next && `?next=${next}`}`);
  await hydrated(page);
  await page.getByRole("textbox", { name: "E-mail" }).fill(user.email);
  await page.getByLabel("Parolă").fill(user.password);
  await page.getByRole("button", { name: "Intră în cont" }).click();
  await page.waitForURL((url) => !url.pathname.includes("login"));
}
