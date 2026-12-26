import { editDistance, normalize } from "@/lib/catalog/search";
import type { Kind, Product } from "@/lib/catalog/types";
import { regions } from "@/lib/regions";

/** What the customer is looking for. Kept between messages, so "cheaper" or "with a removable battery" refines the search. */
export type Need = {
  kind?: Kind;
  brands?: string[];
  minPrice?: number;
  maxPrice?: number;
  /** Real kilometres per day. */
  daily?: number;
  maxWeight?: number;
  load?: number;
  speed?: number;
  power?: number;
  foldable?: boolean;
  removable?: boolean;
  suspension?: boolean;
  dual?: boolean;
  water?: boolean;
  stock?: boolean;
  sort?: "price" | "weight" | "power" | "range" | "speed";
};

const letters: Record<string, string> = {
  а: "a", б: "b", в: "v", г: "g", д: "d", е: "e", ё: "e", ж: "j", з: "z", и: "i", й: "i", к: "k", л: "l", м: "m", н: "n", о: "o", п: "p", р: "r",
  с: "s", т: "t", у: "u", ф: "f", х: "h", ц: "ts", ч: "ch", ш: "sh", щ: "sh", ъ: "", ы: "i", ь: "", э: "e", ю: "iu", я: "ia",
};

/** Like normalize(), but keeps the punctuation that numbers and units need. "15 000", "15.000" and "15k" become 15000. */
export function fold(message: string): string {
  return message
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[а-я]/g, (c) => letters[c] ?? c)
    .replace(/\u00a0/g, " ")
    .replace(/(\d{1,3})[ .,](\d{3})(?!\d)/g, "$1$2")
    .replace(/(\d+)[.,](\d+)/g, "$1.$2")
    .replace(/(\d+(?:\.\d+)?)\s*(?:k|mii|mie|tis(?:iach|iachi|iacha)?|thousand)\b/g, (_, n: string) => String(Math.round(Number(n) * 1000)));
}

const has = (text: string, pattern: string) => new RegExp(`\\b(?:${pattern})`).test(text);

const kindPatterns: [Kind, string][] = [
  ["scooter", "trotinet|samokat|elektrosamokat|scooter|e ?scooter"],
  ["dirtbike", "motocicl|motocross|enduro|off ?-?road|vnedorojn|dirt|pitbai|mototsikl|elektromototsikl|cross\\b|moto\\b"],
  ["ebike", "bicicl|velosiped|elektrovelosiped|bicycle|e-?bike|bike"],
];

export function findKind(text: string): Kind | undefined {
  return kindPatterns.find(([, pattern]) => has(text, pattern))?.[0];
}

export function parseNeed(message: string, eurRate: number, brands: { slug: string; name: string }[]): Need {
  const text = fold(message);
  const need: Need = {};
  const kind = findKind(text);
  if (kind) need.kind = kind;

  const found = brandsIn(message, brands);
  if (found.length) need.brands = found;

  // Money: a number with a currency, or a plain number of 1000 and more after "up to". Model years are not budgets.
  const euro = "(?:€|eur|euro|evro)\\b|€";
  const lei = "(?:lei|leu|mdl|leev|leia|lei)\\b";
  const toMdl = (value: string, unit: string) => Math.round(Number(value) * (/€|eur|evro/.test(unit) ? eurRate : 1));
  const between = new RegExp(`(\\d+)\\s*(?:${lei}|${euro})?\\s*(?:-|–|si|pana la|do|to|and|i)\\s*(\\d+)\\s*(${lei}|${euro})`).exec(text);
  if (between && Number(between[2]) > Number(between[1])) {
    need.minPrice = toMdl(between[1], between[3]);
    need.maxPrice = toMdl(between[2], between[3]);
  } else {
    const priced = new RegExp(`(\\d+(?:\\.\\d+)?)\\s*(${lei}|${euro})|(€)\\s*(\\d+)`).exec(text);
    const plain = /(?:pana la|sub|maxim|max|buget(?:ul)?(?: de| e| este)?|do|biudjet|ne doroje|under|up to|below|budget(?: of| is)?|less than|cel mult)\s*:?\s*(\d{4,6})(?!\s*(?:w|vt|km|m?ah))/.exec(text);
    const amount = priced ? toMdl(priced[1] ?? priced[4], priced[2] ?? priced[3]) : plain ? Number(plain[1]) : null;
    if (amount) {
      const start = priced ? priced.index : plain!.index;
      if (/(?:peste|de la|cel putin|ot|svishe|bolee|over|from|above|at least|more than)\s*$/.test(text.slice(0, start))) need.minPrice = amount;
      else need.maxPrice = amount;
    }
  }

  const speed = /(\d+)\s*(?:km\s*\/\s*h|km\s*\/\s*ch|kmh|km h\b|km ch\b)/.exec(text);
  if (speed) need.speed = Number(speed[1]);
  const distance = /(\d+)\s*(?:km|kilomet\w*|kilometr\w*)(?!\s*(?:\/|h\b|ch\b))/.exec(text);
  if (distance) need.daily = Number(distance[1]);

  const kilos = /(\d+)\s*(?:kg|kilogram\w*|kilo\b)/.exec(text);
  if (kilos) {
    const value = Number(kilos[1]);
    const rider = has(text, "cantaresc|greutatea mea|am \\d+ ?kg|eu am|ia veshu|moi ves|veshu|i weigh|rider|my weight|sarcin|nagruzk|load");
    if (rider || value >= 60) need.load = value;
    else need.maxWeight = value;
  }
  const watts = /(\d+(?:\.\d+)?)\s*(kw|kvt|w|vt)\b/.exec(text);
  if (watts) need.power = Math.round(Number(watts[1]) * (watts[2].startsWith("k") ? 1000 : 1));

  if (has(text, "plia|sklad(?!sk)|fold")) need.foldable = true;
  if (has(text, "detas|semn|snimaem|removab|swappab|scoate bateri")) need.removable = true;
  if (has(text, "suspens|amortiz|podvesk")) need.suspension = true;
  if (has(text, "(?:doua|2) motoare|dva motora|dvuhmotor|polni\\w* privod|dual|two motors")) need.dual = true;
  if (has(text, "ploaie|ploi|dojd|rain|impermeab|vodonepron|waterproof|zashit\\w* ot vod")) need.water = true;
  if (has(text, "in stoc|pe stoc|v nalichi|in stock|available")) need.stock = true;

  if (has(text, "ieftin|deshev|desev|nedorog|cheap|affordab|accesibil")) need.sort = "price";
  else if (has(text, "usor|usoar|usoara|legk|legch|light|lighter")) need.sort = "weight";
  else if (has(text, "putern|moshn|power|strong|deal|urcar|urcus|pante|podem|gork|hill|climb")) need.sort = "power";
  else if (has(text, "rapid|bistr|fast|quick|viteza mare")) need.sort = "speed";
  else if (has(text, "autonomie (?:mai )?mare|autonomie|dalshe|dalnii|zapas|long range|more range|farther|departe")) need.sort = "range";
  return need;
}

const brandAliases: Record<string, string[]> = {
  kukirin: ["kukirin", "kugoo", "kugo"], joyor: ["joyor", "joior", "djoior"], surron: ["surron", "suron"], talaria: ["talaria", "telaria"], ootd: ["ootd"], engwe: ["engwe", "engve"],
};
export function brandsIn(message: string, brands: { slug: string; name: string }[]): string[] {
  const words = normalize(message).split(" ");
  const joined = [...words, ...words.slice(0, -1).map((w, i) => w + words[i + 1])];
  return brands
    .filter(({ slug, name }) =>
      [normalize(name).replaceAll(" ", ""), ...(brandAliases[slug] ?? [])].some((alias) =>
        joined.some((word) => word === alias || (alias.length >= 6 && word.length >= 5 && editDistance(word, alias, 1) <= 1)),
      ),
    )
    .map((b) => b.slug);
}

const generic = new Set(["max", "pro", "plus", "light", "ultra", "boost", "mini", "electric", "new", "bee", "sting", "hp"]);

/** Vehicles named in the message, longest names first, so "G2 Max" is not also read as "G2". */
export function findVehicles(message: string, vehicles: Product[]): Product[] {
  let text = ` ${normalize(message)} `;
  const names = vehicles.map((product) => {
    const brand = new Set(normalize(product.brand?.name ?? "").split(" "));
    return { product, words: normalize(product.name.ro).split(" ").filter((w) => !brand.has(w) && w !== normalize(product.brand?.name ?? "").replaceAll(" ", "")) };
  });
  const count = new Map<string, number>();
  const pairs = (words: string[]) => words.slice(0, -1).map((w, i) => `${w} ${words[i + 1]}`);
  for (const { words } of names) for (const key of new Set([...words, ...pairs(words)])) count.set(key, (count.get(key) ?? 0) + 1);

  const phrases = names
    .flatMap(({ product, words }) => {
      const short = [
        ...pairs(words).filter((p) => count.get(p) === 1),
        // One word is enough when it is a model code or a name that only this vehicle has.
        ...words.filter((w) => count.get(w) === 1 && w.length >= 2 && (/[a-z]\d|\d[a-z]/.test(w) || (w.length >= 3 && !generic.has(w) && !/^\d+$/.test(w)))),
      ];
      return [words.join(" "), ...short].flatMap((phrase) => [
        { product, phrase },
        ...(phrase.includes(" ") ? [{ product, phrase: phrase.replaceAll(" ", "") }] : []),
      ]);
    })
    .sort((a, b) => b.phrase.length - a.phrase.length);

  const hits: { product: Product; at: number }[] = [];
  for (const { product, phrase } of phrases) {
    if (hits.some((h) => h.product === product)) continue;
    const at = text.indexOf(` ${phrase} `);
    if (at < 0) continue;
    hits.push({ product, at });
    text = `${text.slice(0, at + 1)}${"_".repeat(phrase.length)}${text.slice(at + 1 + phrase.length)}`;
  }
  return hits.sort((a, b) => a.at - b.at).map((h) => h.product);
}

/** Finds a district even with an ending ("la Bălți", "в Бельцы", "в Кишиневе"). */
export function findRegion(message: string): string | null {
  const words = normalize(message).split(" ").filter((w) => w.length >= 4);
  let best: { key: string; score: number } | null = null;
  for (const [key, names] of Object.entries(regions)) {
    for (const name of [...Object.values(names).map(normalize), key.replaceAll("-", " ")]) {
      const parts = name.split(" ").filter((p) => p.length >= 4);
      const main = parts[0];
      if (!main) continue;
      const hit = words.some((w) => w === main || (main.length >= 5 && w.startsWith(main.slice(0, -1)) && w.length <= main.length + 2) || (main.length >= 6 && editDistance(w, main, 1) <= 1));
      if (hit && (!best || main.length > best.score)) best = { key, score: main.length };
    }
  }
  return best?.key ?? null;
}
