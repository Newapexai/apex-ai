import type { Kind, Product } from "./types";

const cyrillic: Record<string, string> = {
  а: "a", б: "b", в: "v", г: "g", д: "d", е: "e", ё: "e", ж: "j", з: "z", и: "i", й: "i", к: "k", л: "l", м: "m", н: "n", о: "o", п: "p",
  р: "r", с: "s", т: "t", у: "u", ф: "f", х: "h", ц: "ts", ч: "ch", ш: "sh", щ: "sh", ъ: "", ы: "i", ь: "", э: "e", ю: "iu", я: "ia",
};

/** Lower case, no diacritics, Cyrillic written in Latin letters, punctuation turned into spaces. */
export function normalize(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[а-я]/g, (letter) => cyrillic[letter] ?? letter)
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

const kindWords: Record<Kind, string> = {
  scooter: "trotineta trotinete scooter escooter e-scooter самокат электросамокат",
  ebike: "bicicleta biciclete bike ebike e-bike bicycle велосипед электровелосипед",
  dirtbike: "motocicleta motociclete moto offroad enduro cross dirtbike dirt bike мотоцикл электромотоцикл питбайк",
  accessory: "accesoriu accesorii accessory аксессуар",
  part: "piesa piese part parts spare запчасть запчасти",
};
/** Spellings people actually type. */
const brandWords: Record<string, string> = {
  kukirin: "kugoo kukirin kugukirin кукирин куго",
  joyor: "joyor джойор жойор",
  surron: "surron sur-ron suron сурон суррон",
  talaria: "talaria telaria талария",
  ootd: "ootd оотд",
  engwe: "engwe ingwe енгве",
};

type Entry = { product: Product; name: string[]; other: string[] };
const index = new WeakMap<Product, Entry>();

function entryFor(product: Product): Entry {
  const known = index.get(product);
  if (known) return known;
  const name = normalize(Object.values(product.name).join(" ")).split(" ");
  const compact = normalize(product.name.ro).replaceAll(" ", "");
  // "g2max" and "sur ron" should work as well as "G2 Max" and "Sur-Ron".
  const pairs = name.slice(0, -1).map((word, i) => word + name[i + 1]);
  const brand = product.brand ? `${product.brand.name} ${brandWords[product.brand.slug] ?? ""}` : "";
  const other = normalize(
    [brand, kindWords[product.kind], ...Object.values(product.category.name), ...Object.values(product.summary ?? {})].join(" "),
  ).split(" ");
  const entry = { product, name: [...new Set([...name, ...pairs, compact])], other: [...new Set(other)] };
  index.set(product, entry);
  return entry;
}

/** Edit distance with a cut-off; swapped neighbours count as one mistake. */
export function editDistance(a: string, b: string, max: number): number {
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let before: number[] = [];
  let previous = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      row[j] = Math.min(previous[j] + 1, row[j - 1] + 1, previous[j - 1] + cost);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) row[j] = Math.min(row[j], before[j - 2] + 1);
    }
    before = previous;
    previous = row;
  }
  return previous[b.length];
}

function wordScore(query: string, words: string[]): number {
  let best = 0;
  // Short words and model numbers must be typed right: "g2" is not "g4".
  const mistakes = /\d/.test(query) || query.length < 4 ? 0 : query.length < 7 ? 1 : 2;
  for (const word of words) {
    if (word === query) return 10;
    if (word.startsWith(query)) best = Math.max(best, 7);
    else if (query.length >= 3 && word.includes(query)) best = Math.max(best, 4);
    else if (mistakes && best < 3 && word.length >= 4 && editDistance(query, word, mistakes) <= mistakes) best = 3;
  }
  return best;
}

/** Every word of the query has to match somewhere; matches in the name weigh more. */
export function searchProducts(products: Product[], query: string): Product[] {
  const words = normalize(query).split(" ").filter(Boolean).slice(0, 8);
  if (words.length === 0) return products;
  const scored: { product: Product; score: number }[] = [];
  for (const product of products) {
    const entry = entryFor(product);
    let score = 0;
    let complete = true;
    for (const word of words) {
      const value = Math.max(wordScore(word, entry.name) * 2, wordScore(word, entry.other));
      if (value === 0) {
        complete = false;
        break;
      }
      score += value;
    }
    if (complete) scored.push({ product, score: score + (product.stock > 0 ? 1 : 0) });
  }
  return scored.sort((a, b) => b.score - a.score).map((s) => s.product);
}
