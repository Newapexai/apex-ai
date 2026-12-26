import type { Dictionary } from "@/i18n";
import { fill, type Locale, pick, plural } from "@/i18n/config";
import { accessoriesFor } from "@/lib/catalog/related";
import { normalize, searchProducts } from "@/lib/catalog/search";
import { type SpecKey, specRow } from "@/lib/catalog/specs";
import { type Catalog, isVehicle, type Product, realRange, strongestPower } from "@/lib/catalog/types";
import { toSearchParams, noFilters } from "@/lib/catalog/filter";
import { formatNumber } from "@/lib/format";
import { regionName } from "@/lib/regions";
import type { Settings } from "@/lib/settings-schema";
import { shippingPrice, type Zone, zoneFor } from "@/lib/shipping";
import { findKind, findRegion, findVehicles, fold, type Need, parseNeed } from "./parse";
import { assistantTexts } from "./texts";

/** Sent back by the browser with the next message, so follow-up questions work without storing conversations. */
export type AssistantState = { need: Need; shown: string[] };
export type AssistantReply = {
  text: string[];
  slugs: string[];
  links: { href: string; label: string }[];
  suggestions: string[];
  state: AssistantState;
};
export type AssistantContext = {
  catalog: Catalog;
  zones: Zone[];
  settings: Pick<Settings, "store" | "commerce">;
  maibReady: boolean;
  t: Dictionary;
  locale: Locale;
  money: (mdl: number) => string;
};

const has = (text: string, pattern: string) => new RegExp(`\\b(?:${pattern})`).test(text);
const drop = (need: Need, key: keyof Need): Need => ({ ...need, [key]: undefined });

const checks: { [K in keyof Need]?: (p: Product, need: Need) => boolean } = {
  kind: (p, n) => p.kind === n.kind,
  brands: (p, n) => n.brands!.includes(p.brand?.slug ?? ""),
  minPrice: (p, n) => p.price >= n.minPrice!,
  maxPrice: (p, n) => p.price <= n.maxPrice!,
  daily: (p, n) => p.specs.range !== null && realRange(p.specs.range) >= n.daily!,
  maxWeight: (p, n) => p.specs.weight !== null && p.specs.weight <= n.maxWeight!,
  load: (p, n) => p.specs.maxLoad !== null && p.specs.maxLoad >= n.load!,
  speed: (p, n) => (p.specs.speed ?? 0) >= n.speed!,
  power: (p, n) => (strongestPower(p.specs) ?? 0) >= n.power!,
  foldable: (p) => p.specs.foldable === true,
  removable: (p) => p.specs.removable === true,
  suspension: (p) => p.specs.suspension !== null && p.specs.suspension !== "none",
  dual: (p) => p.specs.motorLayout === "dual_hub",
  water: (p) => p.specs.water !== null,
  stock: (p) => p.stock > 0,
};

export function matching(products: Product[], need: Need): Product[] {
  const active = (Object.keys(checks) as (keyof Need)[]).filter((key) => need[key] !== undefined && need[key] !== false);
  const value: Record<NonNullable<Need["sort"]>, (p: Product) => number> = {
    price: (p) => p.price,
    weight: (p) => p.specs.weight ?? Infinity,
    power: (p) => -(strongestPower(p.specs) ?? 0),
    range: (p) => -(p.specs.range ?? 0),
    speed: (p) => -(p.specs.speed ?? 0),
  };
  const order = value[need.sort ?? "price"];
  const preferred = (p: Product) => (need.sort || need.daily ? 0 : Number(p.isStaffPick || p.isFeatured));
  return products
    .filter((p) => (need.kind ? true : isVehicle(p.kind)) && active.every((key) => checks[key]!(p, need)))
    .sort((a, b) => Number(b.stock > 0) - Number(a.stock > 0) || preferred(b) - preferred(a) || order(a) - order(b));
}

export function answer(message: string, state: AssistantState, ctx: AssistantContext): AssistantReply {
  const { catalog, zones, settings, t, locale, money } = ctx;
  const a = assistantTexts[locale];
  const text = fold(message);
  const vehicles = catalog.products.filter((p) => isVehicle(p.kind));
  const nameOf = (p: Product) => pick(p.name, locale);
  const named = findVehicles(message, vehicles);
  const shown = state.shown.map((slug) => vehicles.find((p) => p.slug === slug)).filter((p): p is Product => !!p);
  const wanted = parseNeed(message, settings.commerce.eur_rate, catalog.brands);
  const demo = settings.commerce.demo_mode;

  const reply = (lines: string[], extra: Partial<AssistantReply> = {}): AssistantReply => ({
    text: lines.filter(Boolean), slugs: [], links: [], suggestions: [], state, ...extra,
  });
  const about = named[0] ?? (shown.length === 1 ? shown[0] : undefined);
  const productFollowUps = [a.followUps.delivery, a.followUps.accessories, a.followUps.warranty];
  const focus = (p: Product): AssistantState => ({ need: { ...state.need, kind: p.kind }, shown: [p.slug] });

  // 1. Two models side by side.
  const wantsComparison = has(text, "compar|sravn|versus|vs\\b|diferent|raznits|difference|better|mai bun|luchshe");
  const pair = named.length >= 2 ? named : wantsComparison && named.length === 1 && shown.length ? [named[0], ...shown.filter((p) => p !== named[0])] : wantsComparison && !named.length ? shown : [];
  if (pair.length >= 2 && (wantsComparison || named.length >= 2)) {
    const [x, y] = pair;
    const wins = (p: Product, other: Product) => {
      const list: string[] = [];
      const add = (key: "price" | "range" | "power" | "weight" | "speed", mine: number | null, theirs: number | null, lower: boolean) => {
        if (mine === null || theirs === null) return;
        const gap = lower ? theirs - mine : mine - theirs;
        if (gap > 0) list.push(fill(a[key], { n: key === "price" ? money(gap) : formatNumber(gap, locale, 1) }));
      };
      add("price", p.price, other.price, true);
      add("range", p.specs.range, other.specs.range, false);
      add("speed", p.specs.speed, other.specs.speed, false);
      add("power", strongestPower(p.specs), strongestPower(other.specs), false);
      add("weight", p.specs.weight, other.specs.weight, true);
      return list.length ? fill(a.wins, { name: nameOf(p), list: list.join(", ") }) : "";
    };
    const chosen = pair.slice(0, 4);
    return reply([fill(a.compareIntro, { a: nameOf(x), b: nameOf(y) }), wins(x, y), wins(y, x), a.sameNote], {
      slugs: chosen.map((p) => p.slug),
      links: [{ href: `/compare?p=${chosen.map((p) => p.slug).join(",")}`, label: a.compareLink }],
      suggestions: [a.followUps.delivery, a.followUps.accessories],
      state: { need: state.need, shown: chosen.map((p) => p.slug) },
    });
  }

  // 2. Questions about the shop.
  const region = findRegion(message);
  if (has(text, "unde e(?:ste)? comanda|starea comenz|urmar\\w* comand|gde (?:moi )?zakaz|otsled|status zakaza|track|where is my order|order status")) {
    return reply([a.track], { links: [{ href: "/track", label: a.trackLink }] });
  }
  if (has(text, "retur|vozvrat|vernut|return|refund|rambur|inapoi")) {
    return reply([a.returns], { links: [{ href: "/returns", label: a.returnsLink }] });
  }
  if (has(text, "garan|warrant|guarant")) {
    const line = about ? fill(about.warrantyMonths ? a.warrantyProduct : a.warrantyUnknown, { name: nameOf(about), n: about.warrantyMonths ?? "" }) : a.warranty;
    return reply([line], { links: [{ href: "/warranty", label: a.warrantyLink }] });
  }
  if (has(text, "permis|drum\\w* public|amend|inmatricul|voditelsk|vod\\w* prava|prava\\b|doroga\\w* obsh|pdd|shtraf|licen[cs]e|legal|public road|registrat")) return reply([a.road]);
  if (has(text, "copil|copii|reben|detei|dlia deti|child|kid\\b|kids\\b|son\\b|daughter")) {
    return reply([a.kids], { links: [{ href: "/contact", label: a.contactLink }] });
  }
  if (has(text, "livr|dostav|deliver|shipping|curier|kurer|courier") || (region && !wanted.kind && !named.length && !wanted.maxPrice)) {
    const link = { href: "/shipping", label: t.footer.shipping };
    if (!region) {
      const cheapest = zones.length ? Math.min(...zones.map((z) => z.basePrice)) : null;
      return reply([cheapest === null ? a.contactForm : fill(a.deliveryAsk, { price: money(cheapest) })], { links: [link], suggestions: ["Chișinău", "Bălți", "Cahul"].map((n) => regionName(normalize(n), locale)) });
    }
    const zone = zoneFor(zones, region);
    const place = regionName(region, locale);
    if (!zone) return reply([fill(a.deliveryNone, { region: place })], { links: [{ href: "/contact", label: a.contactLink }] });
    const price = shippingPrice(zone, about?.shippingWeight ?? zone.includedKg, about?.price ?? 0);
    const days = plural(a.days, zone.etaMax, locale);
    return reply(
      [
        fill(about ? a.deliveryProduct : a.delivery, { region: place, name: about ? nameOf(about) : "", price: price === 0 ? t.cart.free.toLowerCase() : money(price), kg: formatNumber(zone.includedKg, locale), days }),
        zone.freeOver !== null && price > 0 ? fill(a.deliveryFree, { n: money(zone.freeOver) }) : "",
        demo ? a.demo : "",
      ],
      { links: [link] },
    );
  }
  if (has(text, "plat(?:a|esc|i|ti)|achit|card|numerar|cash|oplat|kart|nalichn|perevod|transfer|payment|pay\\b|rate\\b|credit|rassroch|instal|v kredit")) {
    const c = settings.commerce;
    const methods = [c.cod_enabled && a.methods.cod, c.pickup_enabled && a.methods.pickup, c.bank_transfer_enabled && a.methods.bank, c.maib_enabled && ctx.maibReady && a.methods.card].filter(Boolean);
    return reply([has(text, "in rate|rate\\b|credit|rassroch|instal|v kredit") ? a.noCredit : "", methods.length ? fill(a.payment, { list: methods.join(", ") }) : a.paymentNone]);
  }
  if (has(text, "adres|program|orar|ridic|samovivoz|zabrat|grafik|pick ?up|collect|opening|address|showroom|magazinul e|unde sunteti|gde vi")) {
    const { store, commerce } = settings;
    const details = [store.phone, store.email, store.address, pick(store.hours, locale)].filter(Boolean).join(", ");
    return reply([commerce.pickup_enabled ? fill(a.pickup, { address: store.pickup_address ? `, ${store.pickup_address}` : "" }) : "", details ? fill(a.contact, { details }) : a.contactForm], {
      links: [{ href: "/contact", label: a.contactLink }],
    });
  }
  if (has(text, "contact|telefon|sun(?:a|at)\\b|operator|email|e-mail|sviaz|pozvon|call you|phone|human|om real|chelovek")) {
    const { store } = settings;
    const details = [store.phone, store.email].filter(Boolean).join(", ");
    return reply([details ? fill(a.contact, { details }) : a.contactForm], { links: [{ href: "/contact", label: a.contactLink }] });
  }

  // 3. Accessories and parts, for a named model or in general.
  const accessoryWords = "accesor|aksessuar|accessor|piese|piesa|zapchast|spare|casca|casti|shlem|helmet|manus|perchatk|glove|lacat|zamok|lock\\b|pompa|nasos|pump|suport|derjatel|holder|mount|geanta|sumk|bag\\b|anvelop|cauciuc|shin[aiu]|pokrishk|tyre|tire\\b|camer[ae]\\b|kamer|tube|placut|kolodk|brake pad|incarcator|zariadk|zariadn|charger|aripa|krilo|fender|scarit|podnojk|foot ?peg";
  if (has(text, accessoryWords)) {
    const extras = catalog.products.filter((p) => !isVehicle(p.kind));
    const general = has(text, "accesor|aksessuar|accessor|piese|piesa|zapchast|spare|se potriv|podhod|fit");
    // Look for the thing itself ("casca", "tyre") among products that fit the vehicle, or among all of them.
    const pool = about ? accessoriesFor(catalog, about) : extras;
    const terms = text.split(/[^a-z0-9]+/).filter((w) => w.length >= 4 && new RegExp(`^(?:${accessoryWords})`).test(w) && !/^(?:accesor|aksessuar|accessor|piese|piesa|zapchast|spare)/.test(w));
    const specific = terms.length ? pool.filter((p) => searchProducts([p], terms.map((w) => w.slice(0, 5)).join(" ")).length || terms.some((w) => normalize(Object.values(p.name).join(" ")).includes(w.slice(0, 5)))) : [];
    const list = (specific.length ? specific : general || about ? pool : extras).slice(0, 4);
    if (!list.length) return reply([about ? fill(a.accessoriesNone, { name: nameOf(about) }) : a.help], { links: [{ href: "/contact", label: a.contactLink }] });
    return reply([about ? fill(a.accessoriesFor, { name: nameOf(about) }) : a.accessoriesFound], {
      slugs: list.map((p) => p.slug), state: about ? focus(about) : state,
      links: about ? [] : [{ href: "/shop/accessories", label: t.nav.accessories }, { href: "/shop/spare-parts", label: t.nav.parts }],
    });
  }

  // 4. A question about one model, by name or about the one just shown.
  const specQuestions: [SpecKey, string][] = [
    ["range", "autonomi|cati km|zapas hoda|daleko|skolko (?:km|kilomet)|proed|range|how far"], ["speed", "vitez|skorost|bistr|speed|fast"],
    ["charge", "incarc|zariaj|zariad|charg"], ["weight", "cantar|greutat|ves\\b|vesit|weigh|heavy|greu\\b"], ["battery", "bater|akkumul|akb|battery"],
    ["max_load", "sarcin|nagruzk|max load|carry"], ["brakes", "fran|tormoz|brake"], ["suspension", "suspens|amortiz|podvesk"],
    ["water", "ploaie|apa\\b|dojd|vod[aiu]\\b|rain|water"], ["tire", "roti|roata|koles|wheel"], ["foldable", "plia|sklad|fold"], ["motor_power", "motor|puter|moshn|power|watt"],
  ];
  const asked = specQuestions.filter(([, pattern]) => has(text, pattern)).map(([key]) => key);
  const isQuestionAboutShown = !named.length && about && asked.length > 0 && !wanted.kind && !wanted.maxPrice && !wanted.daily && !has(text, "mai |bolee|bolshe|more|er\\b");
  const subject = named[0] ?? (isQuestionAboutShown ? about : undefined);
  if (subject) {
    const name = nameOf(subject);
    const lines = asked.slice(0, 3).map((key) => {
      if (key === "range" && subject.specs.range) return fill(a.specRange, { name, claimed: subject.specs.range, real: realRange(subject.specs.range) });
      const row = specRow(key === "motor_power" && subject.specs.motorPower === null ? "peak_power" : key, subject.specs, locale, t);
      return row.value === null ? fill(a.specUnknown, { name, label: row.label.toLowerCase() }) : fill(a.spec, { name, label: row.label.toLowerCase(), value: row.value });
    });
    const asksPrice = has(text, "cat costa|pret|tsen[aiu]|skolko stoit|stoit|price|cost|how much");
    const asksStock = has(text, "stoc|nalich|stock|available|disponib");
    if (asksPrice || !lines.length) lines.push(fill(subject.hasPriceRange ? a.priceFrom : a.priceIs, { name, price: money(subject.price) }));
    if (asksStock || subject.stock === 0 || !lines.length) lines.push(fill(subject.stock > 0 ? a.stockYes : a.stockNo, { name }));
    if (!asked.length && !asksPrice && !asksStock) lines.unshift(fill(a.about, { name, summary: pick(subject.summary, locale) }));
    if (demo && (asksPrice || asksStock || !asked.length)) lines.push(a.demo);
    return reply(lines, { slugs: [subject.slug], suggestions: productFollowUps, state: focus(subject) });
  }

  // 5. Choosing a vehicle, possibly refining the previous search.
  const compared = shown.length > 0;
  const refines = has(text, "mai |mai$|deshevle|legche|moshnee|dalshe|bistree|bolshe|menshe|cheaper|lighter|stronger|faster|more|less|smaller|farther|powerful");
  const isFollowUp = Object.keys(wanted).length > 0 && !(wanted.kind && wanted.kind !== state.need.kind);
  const need: Need = isFollowUp ? { ...state.need, ...wanted } : { ...wanted };
  if (compared && refines) {
    const least = (value: (p: Product) => number | null) => Math.min(...shown.map((p) => value(p) ?? Infinity));
    const most = (value: (p: Product) => number | null) => Math.max(...shown.map((p) => value(p) ?? 0));
    need.kind ??= shown[0].kind;
    if (wanted.sort === "price" && !wanted.maxPrice) need.maxPrice = least((p) => p.price) - 1;
    if (wanted.sort === "weight" && !wanted.maxWeight && Number.isFinite(least((p) => p.specs.weight))) need.maxWeight = least((p) => p.specs.weight) - 0.1;
    if (wanted.sort === "power" && !wanted.power) need.power = most((p) => strongestPower(p.specs)) + 1;
    if (wanted.sort === "speed" && !wanted.speed) need.speed = most((p) => p.specs.speed) + 1;
    if (wanted.sort === "range" && !wanted.daily) need.daily = realRange(most((p) => p.specs.range)) + 1;
  }

  const criteria = (n: Need) => {
    const c = a.criteria;
    const brandName = (slug: string) => catalog.brands.find((b) => b.slug === slug)?.name ?? slug;
    const list: [keyof Need, string][] = [];
    if (n.kind) list.push(["kind", c[n.kind]]);
    if (n.brands) list.push(["brands", fill(c.brand, { n: n.brands.map(brandName).join(", ") })]);
    if (n.minPrice) list.push(["minPrice", fill(c.minPrice, { n: money(n.minPrice) })]);
    if (n.maxPrice) list.push(["maxPrice", fill(c.maxPrice, { n: money(n.maxPrice) })]);
    if (n.daily) list.push(["daily", fill(c.daily, { n: n.daily })]);
    if (n.maxWeight) list.push(["maxWeight", fill(c.maxWeight, { n: formatNumber(n.maxWeight, locale) })]);
    if (n.load) list.push(["load", fill(c.load, { n: n.load })]);
    if (n.speed) list.push(["speed", fill(c.speed, { n: n.speed })]);
    if (n.power) list.push(["power", fill(c.power, { n: formatNumber(n.power, locale) })]);
    for (const key of ["foldable", "removable", "suspension", "dual", "water", "stock"] as const) if (n[key]) list.push([key, c[key]]);
    return list;
  };

  if (Object.keys(wanted).length > 0) {
    const list = criteria(need);
    const all = criteria(need).map(([, label]) => label).join(", ");
    const shopLink = () => {
      const category = need.kind && catalog.categories.find((c) => c.kind === need.kind);
      const query = toSearchParams({
        ...noFilters, brands: need.brands ?? [], minPrice: need.minPrice ?? null, maxPrice: need.maxPrice ?? null, minRange: need.daily ? Math.ceil(need.daily / 0.6) : null,
        maxWeight: need.maxWeight ?? null, minSpeed: need.speed ?? null, minPower: need.power ?? null, foldable: !!need.foldable, removable: !!need.removable, dualMotor: !!need.dual, inStock: !!need.stock,
      });
      return { href: `/shop${category ? `/${category.slug}` : ""}${query ? `?${query}` : ""}`, label: a.openShop };
    };
    const refine = [a.followUps.cheaper, a.followUps.lighter, a.followUps.farther, a.followUps.stronger];
    const present = (products: Product[], line: string, used: Need) =>
      reply([line, used.daily ? a.rangeNote : "", demo ? a.demo : ""], {
        slugs: products.slice(0, 3).map((p) => p.slug), links: products.length > 3 ? [shopLink()] : [], suggestions: refine,
        state: { need: used, shown: products.slice(0, 3).map((p) => p.slug) },
      });

    const results = matching(catalog.products, need);
    if (results.length) return present(results, all ? plural(a.found, results.length, locale).replaceAll("{criteria}", all) : a.foundAny, need);

    // Nothing fits: give up one requirement at a time, the least important first, and say which one.
    for (const key of ["water", "suspension", "load", "maxWeight", "foldable", "removable", "dual", "speed", "power", "brands", "daily", "minPrice", "maxPrice", "stock"] as const) {
      if (need[key] === undefined) continue;
      const looser = drop(need, key);
      const near = matching(catalog.products, key === "maxPrice" ? { ...looser, sort: "price" } : looser);
      if (near.length) return present(near, fill(a.relaxed, { criteria: all, dropped: list.find(([k]) => k === key)?.[1] ?? "" }), looser);
    }
    return reply([fill(a.none, { criteria: all })], { suggestions: t.assistant.examples.slice(0, 2) });
  }

  // 6. Small talk, then a plain catalogue search, then an honest "I did not understand".
  if (/^\W*(?:salut|buna|noroc|servus|privet|zdravst|dobr\w+ (?:den|vecher|utro)|hello|hi\b|hey|good (?:morning|day|evening))/.test(text)) return reply([a.hello], { suggestions: t.assistant.examples.slice(0, 3) });
  if (/^\W*(?:mersi|multumesc|spasibo|blagodar|thanks|thank you|ok\b|bine\b)/.test(text)) return reply([a.thanks]);
  const found = searchProducts(catalog.products, message).slice(0, 3);
  if (found.length) return reply([a.foundAny], { slugs: found.map((p) => p.slug), state: { need: { kind: findKind(text) ?? found[0].kind }, shown: found.filter((p) => isVehicle(p.kind)).map((p) => p.slug) } });
  return reply([a.help], { suggestions: t.assistant.examples });
}
