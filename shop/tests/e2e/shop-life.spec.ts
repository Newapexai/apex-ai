import { expect, test } from "@playwright/test";
import { addToCart, db, fillContact, hydrated, mailFor, makeUser, signIn, unique } from "./helpers";

/** The whole life of a product: created with a photo, sold, delivered, reviewed, and shown with its rating. */
test("admin sells a real product and its buyer reviews it", async ({ browser }) => {
  test.setTimeout(90_000);
  const slug = `test-scooter-${unique()}`;
  const [admin, buyer] = await Promise.all([makeUser("admin"), makeUser()]);
  const office = await (await browser.newContext()).newPage();
  const shop = await (await browser.newContext()).newPage();
  try {
    await signIn(office, admin, "/admin");
    await office.goto("/admin/products/new");
    await hydrated(office);
    await office.getByRole("textbox", { name: "Romanian" }).first().fill("Trotinetă de test");
    await office.getByRole("textbox", { name: "Web address" }).fill(slug);
    await office.getByRole("spinbutton", { name: "Price, MDL", exact: true }).fill("10000");
    await office.getByRole("combobox", { name: "State" }).selectOption("active");
    await office.getByRole("textbox", { name: "SKU" }).fill(slug.toUpperCase());
    await office.getByRole("spinbutton", { name: "First stock" }).fill("3");
    await office.getByRole("spinbutton", { name: "Range, km" }).fill("45");
    // Without a photo it may not go on sale.
    await office.getByRole("button", { name: "Create product" }).click();
    await expect(office.getByText("Add a photo before")).toBeVisible();
    await office.locator('input[type="file"]').setInputFiles("public/hero/og.jpg");
    await expect(office.getByRole("button", { name: "Remove file 1" })).toBeVisible();
    await office.getByRole("button", { name: "Create product" }).click();
    await office.waitForURL(/\/admin\/products\/[0-9a-f-]{36}/);

    // Visible in the shop at once, without a sample badge, and with structured data for search engines.
    await shop.goto(`/ro/product/${slug}`);
    await expect(shop.getByRole("heading", { level: 1 })).toHaveText("Trotinetă de test");
    await expect(shop.getByText("45").first()).toBeVisible();
    const data = await shop.locator('script[type="application/ld+json"]').allTextContents();
    expect(data.join()).toContain('"price":');
    expect(data.join()).not.toContain("aggregateRating");

    await signIn(shop, buyer);
    await addToCart(shop, slug);
    await shop.goto("/ro/checkout");
    await fillContact(shop, buyer.email);
    await shop.getByRole("radio", { name: /Ridicare/ }).check();
    await shop.getByRole("checkbox").check();
    await expect(shop.getByRole("button", { name: "Plasează comanda" })).toBeEnabled();
    await shop.getByRole("radio", { name: /Plată la ridicare/ }).check();
    await shop.getByRole("button", { name: "Plasează comanda" }).click();
    await shop.waitForURL("**/ro/order/**");
    await expect(shop.getByText("Am primit comanda")).toBeVisible();
    const { data: order } = await db.from("orders").select("id, number, is_demo").eq("user_id", buyer.id).single();
    expect(order!.is_demo).toBe(false);
    await mailFor(buyer.email);

    // The shop hands it over, records the cash and tells the customer.
    await office.goto(`/admin/orders/${order!.id}`);
    await hydrated(office);
    await office.getByRole("combobox", { name: "Status" }).selectOption("delivered");
    await office.getByRole("textbox", { name: "Note" }).last().fill("Mulțumim!");
    await office.getByRole("button", { name: "Update order" }).click();
    await expect(office.getByText("Delivered").first()).toBeVisible();
    await office.getByRole("combobox", { name: "What happened" }).selectOption("paid");
    await office.getByRole("button", { name: "Record" }).click();
    await expect(office.getByText("Recorded")).toBeVisible();
    await expect.poll(async () => (await db.from("orders").select("status, payment_status").eq("id", order!.id).single()).data).toEqual({ status: "delivered", payment_status: "paid" });

    await shop.goto("/ro/account");
    await hydrated(shop);
    await shop.getByRole("button", { name: /Scrie/ }).click();
    await shop.getByRole("radio", { name: "4 din 5" }).check({ force: true });
    await shop.getByRole("textbox", { name: "Cum este produsul în folosire?" }).fill("Merge bine pe drumuri proaste, frânele sunt puternice.");
    await shop.getByRole("button", { name: "Trimite recenzia" }).click();
    await expect.poll(async () => (await db.from("reviews").select("status, author_name").eq("user_id", buyer.id).maybeSingle()).data).toEqual({ status: "pending", author_name: "Ion R." });

    // Not public before someone has read it.
    await shop.goto(`/ro/product/${slug}`);
    await expect(shop.getByText("Merge bine pe drumuri proaste")).toHaveCount(0);
    await office.goto("/admin/reviews");
    await hydrated(office);
    const entry = office.getByRole("listitem").filter({ hasText: "Merge bine pe drumuri proaste" });
    await entry.getByRole("textbox").fill("Drum bun!");
    await entry.getByRole("button", { name: "Save" }).click();
    await expect(entry).toHaveCount(0);
    await shop.goto(`/ro/product/${slug}`);
    await expect(shop.getByText("Merge bine pe drumuri proaste")).toBeVisible();
    await expect(shop.getByText("Drum bun!")).toBeVisible();
    expect((await shop.locator('script[type="application/ld+json"]').allTextContents()).join()).toContain("aggregateRating");
  } finally {
    await db.from("orders").delete().eq("user_id", buyer.id);
    await db.from("products").delete().eq("slug", slug);
    await Promise.all([admin, buyer].map((u) => db.auth.admin.deleteUser(u.id)));
  }
});

test("customers and visitors stay out of the admin", async ({ page }) => {
  await page.goto("/admin/orders");
  await page.waitForURL("**/ro/login**");
  const customer = await makeUser();
  await signIn(page, customer);
  await page.goto("/admin/settings");
  await expect(page.getByRole("heading", { name: "No access" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Orders" })).toHaveCount(0);
  await db.auth.admin.deleteUser(customer.id);
});

test("staff manage orders but not settings", async ({ page }) => {
  const staff = await makeUser("staff");
  await signIn(page, staff, "/admin");
  await page.goto("/admin/settings");
  await hydrated(page);
  await page.getByRole("textbox", { name: "Shop name" }).fill("Hacked");
  await page.getByRole("button", { name: "Save" }).first().click();
  await expect(page.getByText("Only an admin can change this.")).toBeVisible();
  const { data } = await db.from("store_settings").select("value").eq("key", "store").single();
  expect(data!.value.name).not.toBe("Hacked");
  await db.auth.admin.deleteUser(staff.id);
});
