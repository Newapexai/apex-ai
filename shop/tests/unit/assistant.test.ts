import { describe, expect, it } from "vitest";
import { getDictionary } from "@/i18n";
import type { Locale } from "@/i18n/config";
import { answer, type AssistantState } from "@/lib/assistant/engine";
import { isGrounded } from "@/lib/assistant/llm";
import { findRegion, findVehicles, parseNeed } from "@/lib/assistant/parse";
import { formatMdl } from "@/lib/format";
import { catalog, settings, zones } from "./fixture";

const ask = (message: string, locale: Locale = "ro", state: AssistantState = { need: {}, shown: [] }) => {
  const reply = answer(message, state, { catalog, zones, settings, maibReady: false, t: getDictionary(locale), locale, money: (n) => formatMdl(n, locale) });
  return { ...reply, text: reply.text.map((line) => line.replaceAll("\u00a0", " ")) };
};
const need = (message: string) => parseNeed(message, 20, catalog.brands);

describe("understanding a request", () => {
  it.each([
    ["Trotinetă până la 15000 lei, 20 km pe zi", { kind: "scooter", maxPrice: 15000, daily: 20 }],
    ["trotineta sub 15.000 lei", { kind: "scooter", maxPrice: 15000 }],
    ["o trotineta de 10 mii lei", { kind: "scooter", maxPrice: 10000 }],
    ["Самокат до 15 000 леев, 20 км в день", { kind: "scooter", maxPrice: 15000, daily: 20 }],
    ["самокат до 15 тыс леев", { kind: "scooter", maxPrice: 15000 }],
    ["e-bike under 1000 euro", { kind: "ebike", maxPrice: 20000 }],
    ["велосипед дешевле 900 €", { kind: "ebike", maxPrice: 18000, sort: "price" }],
    ["bicicletă între 10000 și 20000 lei", { kind: "ebike", minPrice: 10000, maxPrice: 20000 }],
    ["scooter that does 45 km/h", { kind: "scooter", speed: 45 }],
    ["trotinetă sub 20 kg", { kind: "scooter", maxWeight: 20 }],
    ["cântăresc 110 kg, vreau trotinetă", { kind: "scooter", load: 110 }],
    ["складной велосипед со съёмной батареей", { kind: "ebike", foldable: true, removable: true }],
    ["motocicletă de teren puternică", { kind: "dirtbike", sort: "power" }],
    ["telaria", { brands: ["talaria"] }],
    ["сур-рон", { brands: ["surron"] }],
  ])("%s", (message, expected) => expect(need(message)).toEqual(expected));

  it("does not take a model number for a budget", () => {
    expect(need("KuKirin G2 Max")).toEqual({ brands: ["kukirin"] });
  });

  it.each([
    ["G2 Max", ["kukirin-g2-max"]],
    ["compară g2max cu G4", ["kukirin-g2-max", "kukirin-g4"]],
    ["mx4 vs light bee", ["talaria-sting-r-mx4", "surron-light-bee-x"]],
    ["light scooter", []],
    ["s5 z", ["joyor-s5-z"]],
  ])("finds the models in “%s”", (message, expected) => {
    expect(findVehicles(message, catalog.products.filter((p) => p.specs.weight)).map((p) => p.slug)).toEqual(expected);
  });

  it.each([["Cât costă livrarea la Bălți?", "balti"], ["доставка в Бельцы", "balti"], ["доставка по Кишиневу", "chisinau"], ["delivery to Soroca", "soroca"], ["trotinetă ușoară", null], ["livrare Ștefan Vodă", "stefan-voda"]])(
    "finds the district in “%s”", (message, region) => expect(findRegion(message)).toBe(region),
  );
});

describe("answers", () => {
  it("recommends only what fits the budget and the real range", () => {
    const reply = ask("Trotinetă până la 15000 lei, 30 km pe zi");
    expect(reply.slugs.sort()).toEqual(["joyor-s5-z", "kukirin-g2-max"]);
    expect(reply.text.join(" ")).toContain("60%");
  });
  it("refines the previous search", () => {
    const first = ask("Trotinetă până la 25000 lei");
    const cheaper = ask("Mai ieftin", "ro", { need: { kind: "scooter" }, shown: ["kukirin-g2-max", "joyor-s5-z"] });
    expect(first.slugs.length).toBeGreaterThan(1);
    expect(cheaper.slugs).toEqual(["kukirin-s1-max"]);
    const lighter = ask("Легче", "ru", { need: { kind: "scooter" }, shown: ["kukirin-g2-max"] });
    expect(lighter.slugs[0]).toBe("kukirin-s1-max");
  });
  it("says which requirement it had to drop", () => {
    const reply = ask("dirt bike under 20000 lei", "en");
    expect(reply.slugs[0]).toBe("talaria-sting-r-mx4");
    expect(reply.text[0]).toContain("up to 20 000 MDL");
  });
  it("compares two models with real differences", () => {
    const reply = ask("Compară G2 Max și G4");
    expect(reply.links[0].href).toBe("/compare?p=kukirin-g2-max,kukirin-g4");
    expect(reply.text.join("\n")).toContain("KuKirin G2 Max: preț mai mic cu 8 000 MDL, autonomie mai mare cu 5 km, mai ușor cu 7 kg");
    expect(reply.text.join("\n")).toContain("KuKirin G4: viteză mai mare cu 15 km/h, putere mai mare cu 1 000 W");
  });
  it("answers a question about one model, and says when the maker gives no figure", () => {
    expect(ask("what is the real range of the G2 Max?", "en").text[0]).toBe("KuKirin G2 Max: the claimed range is 80 km. In real conditions I would count on about 48 km.");
    expect(ask("cât se încarcă G2 Max").text[0]).toBe("KuKirin G2 Max: producătorul nu publică „timp de încărcare”.");
    expect(ask("ce greutate are?", "ro", { need: {}, shown: ["kukirin-g4"] }).text[0]).toContain("38 kg");
  });
  it("prices delivery by district and weight", () => {
    expect(ask("Cât costă livrarea la Bălți?").text[0]).toContain("150 MDL");
    expect(ask("Cât costă livrarea?", "ro", { need: {}, shown: ["kukirin-g4"] }).text[0]).toContain("80 MDL");
    expect(ask("Bălți", "ro", { need: {}, shown: ["kukirin-g4"] }).text[0]).toContain("315 MDL");
  });
  it("knows accessories and parts", () => {
    expect(ask("ce accesorii se potrivesc pentru G2 Max").slugs).toEqual(["kukirin-g2-max-tyre", "ootd-helmet"]);
    expect(ask("шлем", "ru").slugs).toEqual(["ootd-helmet"]);
    expect(ask("Which accessories fit?", "en", { need: {}, shown: ["kukirin-g4"] }).slugs).toContain("kukirin-g4-charger");
  });
  it("covers shop questions in all three languages", () => {
    expect(ask("Как вернуть товар?", "ru").links[0].href).toBe("/returns");
    expect(ask("ce garanție au produsele?").links[0].href).toBe("/warranty");
    expect(ask("can I pay by card?", "en").text.join(" ")).toContain("cash on delivery");
    expect(ask("where is my order", "en").links[0].href).toBe("/track");
    expect(ask("нужны ли права?", "ru").text[0]).toContain("юридических");
  });
  it("does not pretend to understand", () => {
    const reply = ask("qwrtp zzkx");
    expect(reply.slugs).toEqual([]);
    expect(reply.text[0]).toContain("Nu am înțeles");
  });
  it("every built-in example gets a real answer", () => {
    for (const locale of ["ro", "ru", "en"] as const) {
      for (const example of getDictionary(locale).assistant.examples) {
        const reply = ask(example, locale);
        expect(reply.slugs.length + reply.links.length, `${locale}: ${example}`).toBeGreaterThan(0);
      }
    }
  });
});

describe("wording by an external model", () => {
  it("is refused when it contains a figure that was not given to it", () => {
    expect(isGrounded("Costă 13 900 MDL și merge 48 km.", "preț 13900, 48 km")).toBe(true);
    expect(isGrounded("Costă 9 900 MDL.", "preț 13900, 48 km")).toBe(false);
  });
});
