import { expect, test } from "@playwright/test";
import { addToCart, db, fillContact, hydrated, mailFor, makeUser, signIn, unique } from "./helpers";

const place = /Trimite|Plasează/;

test("guest orders with courier delivery and cash on delivery", async ({ page }) => {
  const email = `guest-${unique()}@example.com`;
  await addToCart(page, "ootd-n26");
  await page.goto("/ro/cart");
  await expect(page.getByRole("heading", { name: "OOTD N26" })).toBeVisible();
  await page.getByRole("link", { name: /Finalizează|comandă/i }).first().click();
  await page.waitForURL("**/ro/checkout");

  // Sending an empty form names what is missing and moves to the first mistake.
  await page.getByRole("button", { name: place }).click();
  await expect(page.getByRole("textbox", { name: "Nume și prenume" })).toBeFocused();
  await fillContact(page, email);
  await page.getByRole("combobox", { name: "Raion sau municipiu" }).selectOption({ label: "Bălți" });
  await page.getByRole("textbox", { name: "Localitate" }).fill("Bălți");
  await page.getByRole("textbox", { name: /Stradă/ }).fill("str. Independenței 1");
  await page.getByRole("radio", { name: /Numerar/ }).check();
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: place }).click();

  await page.waitForURL("**/ro/order/**");
  const { data: order } = await db.from("orders").select("*, order_items (*)").eq("email", email).single();
  expect(order.is_demo).toBe(true);
  expect(order.payment_method).toBe("cash_on_delivery");
  expect(Number(order.total)).toBe(Number(order.subtotal) + Number(order.shipping_total));
  await expect(page.getByRole("heading", { level: 1 })).toContainText(order.number);
  // A sample order must never look like a real purchase.
  await expect(page.getByText("Aceasta este o comandă demonstrativă").first()).toBeVisible();
  expect(await page.evaluate(() => localStorage.getItem("shop.cart"))).toBe("[]");
  const mail = await mailFor(email);
  expect(mail.subject).toContain(order.number);
  expect(mail.html).toContain(order.access_token);

  // The same order through the tracking page, and not with a wrong e-mail.
  await page.goto("/ro/track");
  await hydrated(page);
  await page.getByRole("textbox", { name: /Numărul comenzii/ }).fill(order.number.toLowerCase());
  await page.getByRole("textbox", { name: "E-mail" }).fill("someone@example.com");
  await page.getByRole("main").getByRole("button").first().click();
  await expect(page.getByText("Nu am găsit nicio comandă")).toBeVisible();
  await page.getByRole("textbox", { name: /Numărul comenzii/ }).fill(order.number);
  await page.getByRole("textbox", { name: "E-mail" }).fill(email);
  await page.getByRole("main").getByRole("button").first().click();
  await page.waitForURL(`**/ro/order/${order.access_token}`);
});

test("customer picks up in Chișinău with a discount code, then cancels", async ({ page }) => {
  const user = await makeUser();
  const code = `T${unique()}`.toUpperCase();
  await db.from("discounts").insert({ code, type: "percent", value: 10 }).throwOnError();
  await addToCart(page, "joyor-s5-z");
  await signIn(page, user, "/checkout");
  await page.waitForURL("**/ro/checkout");
  await expect(page.getByRole("textbox", { name: "E-mail" })).toHaveValue(user.email);
  await page.getByRole("textbox", { name: "Telefon" }).fill("+373 69 123 456");
  await page.getByRole("radio", { name: /Ridicare/ }).check();
  await page.getByRole("textbox", { name: /Cod/ }).fill("NOPE");
  await page.getByRole("button", { name: "Aplică" }).click();
  await expect(page.getByText(/^NOPE:/)).toBeVisible();
  await page.getByRole("textbox", { name: /Cod/ }).fill(code.toLowerCase());
  await page.getByRole("button", { name: "Aplică" }).click();
  await expect(page.getByText(new RegExp(code))).toBeVisible();
  await page.getByRole("checkbox").check();
  await expect(page.getByRole("button", { name: place })).toBeEnabled();
  const stockBefore = await db.from("product_variants").select("stock, products!inner (slug)").eq("products.slug", "joyor-s5-z").limit(1).single();
  await page.getByRole("radio", { name: /la ridicare/i }).last().check();
  await page.getByRole("button", { name: place }).click();
  await page.waitForURL("**/ro/order/**");
  const { data: order } = await db.from("orders").select("*").eq("user_id", user.id).single();
  expect(order.delivery_method).toBe("pickup");
  expect(Number(order.shipping_total)).toBe(0);
  expect(Number(order.discount_total)).toBeCloseTo(Number(order.subtotal) * 0.1, 2);

  page.on("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: /Anulează/ }).click();
  await expect(page.getByText("Anulată").first()).toBeVisible();
  const stockAfter = await db.from("product_variants").select("stock, products!inner (slug)").eq("products.slug", "joyor-s5-z").limit(1).single();
  expect(stockAfter.data!.stock).toBe(stockBefore.data!.stock);
});

test("a price that changed in the meantime is shown before ordering", async ({ page }) => {
  await addToCart(page, "talaria-xxx");
  await page.goto("/ro/checkout");
  await page.getByRole("radio", { name: /Ridicare/ }).check();
  await fillContact(page, `price-${unique()}@example.com`);
  await page.getByRole("radio", { name: /la ridicare/i }).last().check();
  await page.getByRole("checkbox").check();
  await expect(page.getByRole("button", { name: place })).toBeEnabled();
  const { data: product } = await db.from("products").select("id, price").eq("slug", "talaria-xxx").single();
  await db.from("products").update({ price: Number(product!.price) + 500 }).eq("id", product!.id).throwOnError();
  try {
    await page.getByRole("button", { name: place }).click();
    await expect(page.getByRole("alert").filter({ hasText: "Totalul s-a schimbat" })).toBeVisible();
    await expect(page).toHaveURL(/checkout/);
  } finally {
    await db.from("products").update({ price: product!.price }).eq("id", product!.id);
  }
});
