"use client";

import Link from "next/link";
import { TokenTable } from "@/components/tokens";
import { Card, Change, CoinLink, Load, Notice, Page, Stat, Stats, Table } from "@/components/ui";
import { ago, count, signed, sol } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Performance, Position, Row } from "@/lib/types";

interface Data { scan: Record<string, string>; narratives: { word: string; tokens: number; volume?: number; change?: number | null }[]; best: Row[]; counts: Record<string, number>; performance: Performance; positions: Position[] }

export default function Overview() {
  const q = useApi<Data>("/overview", ["scan", "order", "position"], 60);
  return (
    <Page title="Overview">
      <Load q={q}>{(d) => { const p = d.performance; return <>
        <Card><Stats>
          <Stat label="Realised result" value={signed(p.realised_sol)} note={`${p.closed} closed ${p.closed === 1 ? "position" : "positions"}`} />
          <Stat label="Open positions" value={p.open} note={p.open ? `cost ${sol(p.open_cost_sol)}` : "nothing invested"} />
          <Stat label="Value of open positions" value={sol(p.open ? p.open_value_sol : 0)} note="at the market price, before costs" />
          <Stat label="Tokens in the last scan" value={count(d.scan.found == null ? null : Number(d.scan.found))} note={d.scan.at ? `${ago(d.scan.at)}` : "no scan yet"} />
        </Stats></Card>
        {!d.scan.at && <Notice tone="warn">The scanner has not delivered anything yet. It may be starting, or no data provider can be reached.</Notice>}
        <Card title="Open positions" aside={<Link className="hover:text-text" href="/positions">All positions</Link>}>
          {d.positions.length ? <Table min={420} head={["Token", "Invested", "Value now", "Result"]}>{d.positions.map((x) => <tr key={x.id}><td><CoinLink symbol={x.symbol} mint={x.mint} /></td><td className="num">{sol(x.cost_sol)}</td><td className="num">{sol(x.value_sol)}</td><td><Change x={x.gain_pct} /></td></tr>)}</Table>
            : <p className="text-dim">No open position. Buy a token on its page, or turn on <Link className="text-accent underline" href="/autotrade">automatic trading</Link>.</p>}
        </Card>
        {d.best.length > 0 && <Card title="Highest AI scores" aside={<Link className="hover:text-text" href="/scanner">Open scanner</Link>}><TokenTable rows={d.best} /></Card>}
        {d.narratives.length > 0 && <Card title="Themes" aside="Words that several active tokens share in their name"><ul className="flex flex-wrap gap-2">{d.narratives.map((n) => <li key={n.word} className="rounded-md border border-line px-3 py-1.5">{n.word} <span className="num text-dim">{n.tokens} tokens</span></li>)}</ul></Card>}
      </>; }}</Load>
    </Page>
  );
}
