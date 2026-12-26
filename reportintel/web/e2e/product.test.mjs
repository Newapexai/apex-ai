// The whole product in a browser: real API, bot, worker and signer, invented blockchain and market.
// python ../backend/tests/stack.py node --test e2e/product.test.mjs
import assert from "node:assert/strict";
import { createPrivateKey, createHmac, sign } from "node:crypto";
import { mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { after, before, test } from "node:test";

const require = createRequire(import.meta.url);
let playwright;
try { playwright = require("playwright"); } catch { playwright = require(`${process.execPath.replace(/bin\/node$/, "")}lib/node_modules/playwright`); }

const URL_ = process.env.E2E_URL ?? "http://localhost:8810", SHOTS = process.env.SHOTS;
const control = async (what, body = {}) => (await fetch(`${process.env.E2E_CONTROL ?? "http://127.0.0.1:8899"}/control/${what}`, { method: "POST", body: JSON.stringify(body) })).json();
const until = async (what, f, ms = 12_000) => { const end = Date.now() + ms; for (;;) { const r = await f(); if (r) return r; if (Date.now() > end) throw new Error(`timeout: ${what}`); await new Promise((r) => setTimeout(r, 150)); } };
const plain = (s) => s.replace(/<[^>]+>/g, "");

const key = createPrivateKey({ key: Buffer.concat([Buffer.from("302e020100300506032b657004220420", "hex"), Buffer.from([...Array(32).keys()])]), format: "der", type: "pkcs8" });
let browser, state, codes = {};
const problems = [];
let broken = "";                                    // the name of the first step that failed
/** A step of a flow. After a failed step the following ones make no sense, so they end at once instead of waiting. */
const step = (t, name, run) => t.test(name, async () => { if (broken) throw new Error(`not run, because "${broken}" failed`); try { await run(); } catch (e) { broken = name; throw e; } });

/** A wallet that registers itself like Phantom does. The key stays outside of the page. */
async function wallet(context, address) {
  await context.exposeFunction("__sign", (hex) => sign(null, Buffer.from(hex, "hex"), key).toString("hex"));
  await context.exposeFunction("__send", (transaction) => control("send", { transaction }));
  await context.addInitScript((address) => {
    const A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
    const decode = (s) => { let n = 0n; for (const c of s) n = n * 58n + BigInt(A.indexOf(c)); const out = []; for (; n > 0n; n >>= 8n) out.unshift(Number(n & 255n)); for (const c of s) { if (c !== "1") break; out.unshift(0); } return new Uint8Array(out); };
    const hex = (b) => [...b].map((x) => x.toString(16).padStart(2, "0")).join(""), bytes = (h) => Uint8Array.from(h.match(/../g), (x) => parseInt(x, 16));
    const account = { address, publicKey: decode(address), chains: ["solana:mainnet"], features: ["solana:signMessage", "solana:signAndSendTransaction"] };
    const w = {
      version: "1.0.0", name: "Phantom", icon: "data:image/svg+xml;base64,", chains: ["solana:mainnet"], accounts: [account],
      features: {
        "standard:connect": { version: "1.0.0", connect: async () => ({ accounts: [account] }) }, "standard:events": { version: "1.0.0", on: () => () => {} },
        "solana:signMessage": { version: "1.0.0", signMessage: async ({ message }) => [{ signedMessage: message, signature: bytes(await window.__sign(hex(message))) }] },
        "solana:signAndSendTransaction": { version: "1.0.0", supportedTransactionVersions: ["legacy", 0], signAndSendTransaction: async ({ transaction }) => [{ signature: decode(await window.__send(btoa(String.fromCharCode(...transaction)))) }] },
      },
    };
    const register = (api) => api.register(w);
    window.dispatchEvent(new CustomEvent("wallet-standard:register-wallet", { detail: register }));
    window.addEventListener("wallet-standard:app-ready", (e) => register(e.detail));
  }, address);
}

const watch = (page) => {
  page.on("pageerror", (e) => problems.push(`${page.url()}: ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error" && !/status of (400|401|403|404)/.test(m.text())) problems.push(`${page.url()}: ${m.text()}`); });
};

/** Asks the bot for the dashboard, as a customer does, and opens the link. */
async function signIn(user, name, options = {}) {
  const before_ = (await control("messages", { user })).length;
  await control("say", { user, name, text: "/dashboard" });
  const url = await until("login link", async () => (await control("messages", { user })).slice(before_).map((m) => m.reply_markup?.inline_keyboard?.flat().find((b) => b.url?.startsWith(`${URL_}/login#`))?.url ?? /http:\S+\/login#[\w-]+/.exec(m.text ?? "")?.[0]).find(Boolean));   // Telegram accepts only https links as buttons
  const context = await browser.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1360, height: 900 }, deviceScaleFactor: SHOTS ? 2 : 1, ...options });
  if (options.wallet) await wallet(context, state.phantom);
  const page = await context.newPage();
  page.setDefaultTimeout(8_000);
  watch(page);
  await page.goto(url);
  await page.waitForURL((u) => u.pathname !== "/login");
  return page;
}
const say = async (user, text, expected) => { const n = (await control("messages", { user })).length; await control("say", { user, text }); return until(`answer to ${text}`, async () => (await control("messages", { user })).slice(n).map((m) => plain(m.text ?? "")).find((t) => t.includes(expected))); };
const press = async (user, data, expected) => { const n = (await control("messages", { user })).length; await control("say", { user, press: data }); return until(`answer to ${data}`, async () => (await control("messages", { user })).slice(n).map((m) => plain(m.text ?? "")).find((t) => t.includes(expected))); };
const shot = async (page, name) => { if (SHOTS) { mkdirSync(SHOTS, { recursive: true }); await page.waitForTimeout(400); await page.screenshot({ path: `${SHOTS}/${name}.png` }); } };
const sees = (page, text, timeout = 8_000) => page.getByText(text).first().waitFor({ timeout });

before(async () => { state = await control("state"); browser = await playwright.chromium.launch(); });
after(async () => { await browser?.close(); });

test("the operator sets up a second factor and generates keys", async () => {
  await control("say", { user: 999, name: "Boss", text: "/start" });
  await press(999, "accept", "Welcome");
  const page = await signIn(999, "Boss");
  await page.goto(`${URL_}/admin`);
  await page.getByRole("button", { name: "Show QR code" }).click();
  const secret = await page.locator("code").innerText();
  await shot(page, "admin-totp");
  await page.getByLabel("Six digits").fill(totp(secret));
  await page.getByRole("button", { name: "Confirm" }).click();
  await sees(page, "Business");
  await page.getByRole("tab", { name: "Keys" }).click();
  for (const plan of ["STARTER", "PRO", "ELITE"]) {
    await page.getByLabel("Plan", { exact: true }).selectOption(plan);
    await page.getByRole("button", { name: "Generate", exact: true }).click();
    codes[plan] = (await page.locator("dialog pre").innerText()).trim();
    assert.match(codes[plan], new RegExp(`^RI-${plan}-`));
    await page.getByRole("button", { name: "Close" }).click();
  }
  await sees(page, codes.ELITE.slice(-5));
  await until("the key to disappear", async () => !(await page.content()).includes(codes.ELITE), 3_000);
  await page.getByRole("tab", { name: "Plans" }).click(); await sees(page, "Save ELITE"); await shot(page, "admin-plans");
  await page.getByRole("tab", { name: "Promo codes" }).click();
  await page.getByLabel("Code", { exact: true }).fill("spring"); await page.getByRole("button", { name: "Create code" }).click(); await sees(page, "SPRING");
  await page.getByRole("tab", { name: "Logs" }).click(); await sees(page, "key.generated");
  await page.getByRole("tab", { name: "Customers" }).click(); await sees(page, "@boss");
  await page.getByRole("tab", { name: "System" }).click(); await sees(page, "Data providers"); await sees(page, "running"); await shot(page, "admin");
  await page.context().close();
});

const firstToSold = async (t) => {
  const user = 1001;
  await control("say", { user, name: "Ada", text: "/start" });
  await press(user, "accept", "Welcome");
  await say(user, `/activate ${codes.ELITE}`, "Subscription activated");
  const page = await signIn(user, "Ada", { wallet: true });
  await sees(page, "Highest AI scores", 20_000);
  assert.equal(new URL(page.url()).hash, "");
  await shot(page, "overview-empty");

  await step(t, "connect Phantom, create a trading wallet, sign the limits", async () => {
    await page.getByRole("link", { name: "Wallets" }).click();
    await page.getByRole("button", { name: "Connect Phantom" }).click();
    await page.getByRole("button", { name: "Create trading wallet" }).click();
    await sees(page, "Withdrawals from it can go only to the owner address");
    await page.getByRole("button", { name: "Sign with Phantom" }).click();
    await page.getByRole("button", { name: "Authorise trading" }).click();
    await sees(page, "Maximum per purchase: 0.05 SOL");
    await shot(page, "wallet-sign");
    await page.getByRole("button", { name: "Sign with Phantom" }).click();
    await sees(page, "End authorisation");
    const address = await page.evaluate(async () => (await (await fetch("/api/wallets")).json()).trading.address);
    await control("fund", { address, lamports: 2_000_000_000 }); await control("fund", { address: state.phantom, lamports: 1_000_000_000 });
    await page.reload(); await sees(page, "2 SOL"); await shot(page, "wallet");
  });

  await step(t, "analyse a token and buy it", async () => {
    await page.getByRole("searchbox", { name: "Find a token" }).fill("ORBIT");
    await page.getByRole("button", { name: /ORBIT/ }).click();
    await sees(page, "In favour"); await page.locator("canvas").first().waitFor();
    await sees(page, "Mint authority");
    await shot(page, "token");
    if (SHOTS) await page.screenshot({ path: `${SHOTS}/token-full.png`, fullPage: true });
    await page.getByRole("button", { name: "Preview purchase" }).click();
    await sees(page, "This is a real purchase"); await shot(page, "buy");
    await page.getByRole("button", { name: /^Buy for/ }).click();
    await sees(page, "Confirmed on the blockchain", 20_000);
    await page.getByRole("button", { name: "☆ Watch" }).click(); await sees(page, "★ On watchlist");
    await page.getByLabel("Value").fill("0,5"); await page.getByRole("button", { name: "Create rule" }).click(); await sees(page, "Saved. You get one message");
    await until("message about the purchase", async () => (await control("messages", { user })).some((m) => /Bought \$ORBIT/.test(plain(m.text ?? ""))));
  });

  await step(t, "a dangerous token warns and needs a confirmation", async () => {
    await page.goto(`${URL_}/token/${state.mints.TRAPX}`);
    await sees(page, "Critical warning.");
    assert.ok(await page.getByRole("button", { name: "Preview purchase" }).isDisabled());
    await shot(page, "token-danger");
  });

  await step(t, "the price moves live, exit rules can be changed, half is sold", async () => {
    await page.goto(`${URL_}/positions`); await sees(page, "ORBIT");
    await control("market", { mint: state.mints.ORBIT, price: 0.0184 * 1.2 });
    await until("live gain", async () => /▲ \+1\d\.\d%/.test(await page.locator("table").innerText()));
    await shot(page, "positions");
    await page.getByRole("button", { name: "Exits" }).click(); await page.getByLabel("Stop-loss").fill("12"); await shot(page, "exits");
    await page.getByRole("button", { name: "Save rules" }).click(); await sees(page, "stop −12%");
    await page.getByRole("button", { name: "Sell", exact: true }).click(); await page.getByRole("button", { name: "50%" }).click();
    await page.getByRole("button", { name: "Sell 50% now" }).click(); await sees(page, "Confirmed on the blockchain", 20_000);
    await page.getByRole("button", { name: "Close" }).click();
  });

  await step(t, "the stop-loss sells the rest without anybody", async () => {
    await control("market", { mint: state.mints.ORBIT, price: 0.0184 * 0.8 });
    await page.getByRole("tab", { name: "Closed" }).click();
    await sees(page, /Stop-loss/, 20_000); await shot(page, "closed");
    await page.goto(`${URL_}/history`); await until("three confirmed trades", async () => (await page.getByRole("cell", { name: "Confirmed", exact: true }).count()) === 3); await shot(page, "history");
  });

  await step(t, "automatic trading buys on its own", async () => {
    await control("market", { mint: state.mints.PEPPER, holders: 26_000, buyers: 1800, sellers: 500, v1h: 700_000, liquidity: 700_000, mcap: 3_500_000, change_1h: 30 });
    await page.goto(`${URL_}/autotrade`);
    await page.getByRole("tab", { name: "Aggressive" }).click(); await sees(page, "Preset loaded");
    await page.getByLabel("Per purchase").fill("0.04"); await page.getByLabel("In 24 hours").fill("0.15"); await page.getByLabel("Slippage").fill("1.5");
    await page.getByRole("button", { name: "Save strategy" }).click(); await page.getByText("Saved.", { exact: true }).waitFor();
    await page.getByRole("button", { name: "Turn on", exact: true }).click(); await sees(page, "Automatic trading is on"); await shot(page, "autotrade");
    await until("automatic purchase", async () => (await control("messages", { user })).some((m) => /Bought \$(PEPPER|LUMEN|ORBIT)[\s\S]*AI score/.test(plain(m.text ?? ""))), 25_000);
    await page.goto(URL_); await sees(page, "Value of open positions"); await sees(page, "Highest AI scores"); await shot(page, "overview");
  });

  await step(t, "emergency stop", async () => {
    await page.goto(`${URL_}/autotrade`);
    await page.getByRole("button", { name: "Emergency stop" }).click(); await page.getByRole("button", { name: "Yes, stop everything" }).click(); await sees(page, "Emergency stop is active");
    await say(user, "/autotrade", "mergency");
  });

  await step(t, "a trade with the own wallet is signed there", async () => {
    await page.goto(`${URL_}/token/${state.mints.LUMEN}`);
    await page.getByRole("tab", { name: "Own wallet" }).click();
    await page.getByRole("button", { name: "Prepare for wallet" }).click(); await page.getByRole("button", { name: "Confirm in Phantom" }).click();
    await sees(page, "Confirmed on the blockchain", 20_000);
  });

  const tab = async () => { const p = await page.context().newPage(); p.setDefaultTimeout(8_000); watch(p); return p; };
  await Promise.all([
    step(t, "withdraw, and end the authorisation", async () => {
    const page = await tab();
    await page.goto(`${URL_}/wallet`);
    await page.getByRole("button", { name: "Withdraw" }).click(); await page.getByLabel("Amount").fill("0,5");
    await page.locator("dialog").getByRole("button", { name: "Withdraw" }).click(); await sees(page, "Withdrawn and confirmed", 20_000);
    await page.getByRole("button", { name: "Close" }).click();
    await page.getByRole("button", { name: "End authorisation" }).click(); await sees(page, "Not active");
  }),
    step(t, "all other pages work", async () => {
    const page = await tab();
    for (const [path, text] of [["/scanner", "Last scan"], ["/trending", "Holders"], ["/opportunities", "Last scan"], ["/watchlist", "Waiting"], ["/predictions", "Latest predictions"], ["/portfolio", "Closed positions"], ["/subscription", "Your plan"], ["/settings", "Notifications in Telegram"], ["/legal", "What you can lose"], ["/backtest", "Run backtest"]]) {
      await page.goto(URL_ + path); await sees(page, text); await shot(page, path.slice(1));
    }
    await page.getByRole("button", { name: "Run backtest" }).click(); await sees(page, "nothing certain about the future");
    await page.goto(`${URL_}/scanner`); await page.getByRole("button", { name: "Filters" }).click(); await page.getByLabel("Lowest liquidity").fill("1000000"); await page.getByRole("button", { name: "Apply" }).click();
    await until("filtered list", async () => (await page.locator("tbody tr").count()) === 1); await sees(page, "LUMEN");
  }),
    step(t, "on a phone nothing overflows", async () => {
    const page = await tab();
    await page.setViewportSize({ width: 390, height: 844 });
    for (const path of ["/", "/scanner", `/token/${state.mints.LUMEN}`, "/autotrade", "/positions", "/wallet", "/portfolio", "/predictions", "/subscription", "/history", "/settings"]) {
      await page.goto(URL_ + path); await page.locator("h1").waitFor(); await page.waitForTimeout(150);
      assert.ok((await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0, `${path} is wider than the screen`);
      if (["/", "/autotrade"].includes(path) || path.startsWith("/token")) await shot(page, `phone-${path.split("/")[1] || "overview"}`);
    }
    await page.goto(URL_); await page.getByRole("button", { name: "Menu" }).click(); await page.getByRole("link", { name: "Trade History" }).click(); await page.getByRole("heading", { name: "Trade History" }).waitFor();
  }),
  ]);

  await step(t, "signing out ends the session", async () => {
    await page.goto(`${URL_}/settings`); await page.getByRole("button", { name: "Sign out", exact: true }).click(); await sees(page, "Sign in with Telegram"); await shot(page, "login");
    await page.goto(`${URL_}/portfolio`); await sees(page, "Sign in with Telegram");
  });
};

const paysOnline = async () => {
  const user = 1002;
  await control("say", { user, name: "Lin", text: "/start" }); await press(user, "accept", "Welcome");
  const page = await signIn(user, "Lin");
  await page.goto(`${URL_}/subscription`);
  await sees(page, "You have no subscription yet.");
  await page.route("https://checkout.stripe.test/**", (r) => r.fulfill({ body: "Stripe" }));
  await page.getByLabel("Promotional code").fill("spring"); await page.getByRole("button", { name: "Buy Pro" }).click(); await page.waitForURL("https://checkout.stripe.test/**");
  const id = page.url().split("/").pop(), hook = (n) => { const body = JSON.stringify({ id: `evt_${n}`, type: "checkout.session.completed", data: { object: { id, payment_status: "paid" } } }), t = Math.floor(Date.now() / 1000);
    return fetch(`${URL_}/api/stripe/webhook`, { method: "POST", body, headers: { "stripe-signature": `t=${t},v1=${createHmac("sha256", "whsec_test").update(`${t}.${body}`).digest("hex")}` } }).then((r) => r.json()); };
  assert.deepEqual(await hook(1), { result: "not paid" });
  await control("pay", { id });
  assert.deepEqual(await hook(2), { result: "activated" });
  await page.goto(`${URL_}/subscription?paid=1`); await sees(page, "Your plan", 20_000);
  await until("message about the payment", async () => (await control("messages", { user })).some((m) => /Payment confirmed/.test(m.text ?? "")));
  await page.context().close();
};

test("two customers at the same time", { concurrency: true }, async (t) => {
  if (!codes.ELITE) throw new Error("not run, because there are no keys");
  await Promise.all([t.test("from the first message to a sold position", firstToSold), t.test("a customer without a subscription pays online", paysOnline)]);
});

test("no page reported an error", () => assert.deepEqual(problems, []));

function totp(secret) {
  const bits = [...secret.replace(/=+$/, "")].map((c) => "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(c).toString(2).padStart(5, "0")).join("");
  const k = Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2))), c = Buffer.alloc(8); c.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)));
  const h = createHmac("sha1", k).update(c).digest(), o = h[19] & 15;
  return String((h.readUInt32BE(o) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}
