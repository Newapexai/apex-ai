"use client";

import { useState } from "react";
import { age, ago, count, price, usd } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Row } from "@/lib/types";
import { useMe } from "./session";
import { Button, Card, Change, CoinLink, Load, NumberField, Risk, Score, Table } from "./ui";

export function TokenTable({ rows, by }: { rows: Row[]; by?: "age" }) {
  return (
    <Table min={920} head={["Token", "AI score", "Risk", "Price", "1 h", "24 h", "Market cap", "Liquidity", "Vol. 1 h", "Holders", "Age"]}>
      {rows.map((t) => (
        <tr key={t.mint} className="hover:bg-raised/60">
          <td><span className="flex max-w-44 flex-wrap items-center gap-x-2 gap-y-1"><CoinLink {...t} />{t.promoted && <span className="ml-10 rounded border border-line px-1.5 text-[11px] whitespace-nowrap text-warn" title="Somebody paid to promote this token">paid promotion</span>}</span></td>
          <td><Score x={t.score} /></td><td><Risk risk={t.risk} level={t.level} /></td><td className="num">{price(t.price)}</td><td><Change x={t.change_1h} /></td><td><Change x={t.change_24h} /></td>
          <td>{usd(t.market_cap)}</td><td>{usd(t.liquidity)}</td><td>{usd(t.volume_1h)}</td><td>{count(t.holders)}</td><td className={by === "age" ? "font-medium" : ""}>{age(t.pool_created_at)}</td>
        </tr>
      ))}
    </Table>
  );
}

const FILTERS: [string, string, string?][] = [["min_score", "Lowest AI score"], ["max_risk", "Highest risk"], ["min_liquidity", "Lowest liquidity", "$"], ["min_market_cap", "Lowest market cap", "$"], ["max_market_cap", "Highest market cap", "$"], ["min_volume_1h", "Lowest volume, 1 h", "$"], ["min_change_1h", "Lowest change, 1 h", "%"], ["min_holders", "Fewest holders"], ["max_age_h", "Highest age", "hours"]];

export function TokenList({ kind, sortable, empty }: { kind: "scanner" | "trending" | "new" | "opportunities"; sortable?: boolean; empty: string }) {
  const { has } = useMe(), [sort, setSort] = useState("score"), [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<Record<string, number | null>>({}), [filters, setFilters] = useState<Record<string, number | null>>({});
  const used = Object.entries(filters).filter(([, v]) => v != null);
  const query = new URLSearchParams([["sort", sort], ...used.map(([k, v]) => [k, String(v)])]);
  const q = useApi<{ rows: Row[]; scan: Record<string, string> }>(`/market/${kind}?${query}`, ["scan"], 90);
  const at = q.data?.scan.at;
  return (
    <Card title={<span className="flex flex-wrap items-center gap-3">
      {has("filters") ? <Button small run={() => setOpen(!open)}>{used.length ? `Filters (${used.length})` : "Filters"}</Button> : <span className="text-[13px] font-normal text-faint">Filters are part of Pro and Elite.</span>}
      {sortable && <select aria-label="Sort by" className="rounded-md border border-line bg-ink px-2 py-1 text-[13px] font-normal" value={sort} onChange={(e) => setSort(e.target.value)}>{[["score", "Highest AI score"], ["volume", "Highest volume, 1 h"], ["liquidity", "Highest liquidity"], ["change", "Highest change, 1 h"], ["new", "Newest pool"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>}
    </span>} aside={at ? `Last scan ${ago(at)} · ${q.data?.scan.found ?? "?"} tokens found` : undefined}>
      {open && <form className="mb-4 rounded-md border border-line p-4" onSubmit={(e) => { e.preventDefault(); setFilters(draft); }}>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">{FILTERS.map(([id, label, unit]) => <NumberField key={id} label={label} unit={unit} optional value={draft[id] ?? null} set={(v) => setDraft({ ...draft, [id]: v })} />)}</div>
        <div className="mt-4 flex gap-2"><button className="rounded-md bg-accent-deep px-3.5 py-1.5 font-medium text-white">Apply</button><Button run={() => { setDraft({}); setFilters({}); }}>Clear</Button></div></form>}
      <Load q={q}>{(d) => d.rows.length ? <TokenTable rows={d.rows} by={kind === "new" ? "age" : undefined} /> : <p className="py-8 text-center text-dim">{used.length ? "No token meets these filters right now." : empty}</p>}</Load>
    </Card>
  );
}
