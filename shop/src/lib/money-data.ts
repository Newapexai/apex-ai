/** ISO 13616 check digits: letters become numbers and the whole must leave 1 when divided by 97. */
export function validIban(iban: string): boolean {
  if (!/^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$/.test(iban)) return false;
  const digits = (iban.slice(4) + iban.slice(0, 4)).replace(/[A-Z]/g, (c) => String(c.charCodeAt(0) - 55));
  return [...digits].reduce((rest, d) => (rest * 10 + Number(d)) % 97, 0) === 1;
}

/** Lei for one euro from the National Bank's XML: <CharCode>EUR</CharCode><Nominal>1</Nominal>…<Value>19.8765</Value>. */
export function parseBnm(xml: string): number | null {
  const euro = xml.split(/<Valute\b/).find((part) => /<CharCode>\s*EUR\s*<\/CharCode>/.test(part));
  const read = (tag: string) => Number(euro?.match(new RegExp(`<${tag}>\\s*([\\d.,]+)\\s*</${tag}>`))?.[1].replace(",", "."));
  const rate = read("Value") / read("Nominal");
  return Number.isFinite(rate) && rate > 1 && rate < 100 ? Math.round(rate * 10_000) / 10_000 : null;
}
