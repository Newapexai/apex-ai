"use client";

import Link from "next/link";
import { Curve } from "@/components/charts";
import { useMe } from "@/components/session";
import { Address, Card, CoinLink, Load, Notice, Page, Stat, Stats, Table } from "@/components/ui";
import { amount, pct, price, share, signed, sol, usd } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Performance, WalletInfo, Wallets } from "@/lib/types";

function Wallet({ title, w }: { title: string; w: WalletInfo }) {
  return (
    <Card title={title} aside={<Address value={w.address} />}>
      {w.error ? <Notice tone="warn">The balance could not be read. {w.error}</Notice> : <>
        <Stats><Stat label="Total value" value={w.total == null ? "unknown" : usd(w.total)} note={w.total == null ? "no SOL price at the moment" : undefined} /><Stat label="SOL" value={sol(w.sol)} note={w.sol_price ? `1 SOL = ${price(w.sol_price)}` : undefined} /></Stats>
        {!!w.tokens?.length && <div className="mt-4"><Table min={420} head={["Token", "Amount", "Price", "Value"]}>{w.tokens.map((t) => <tr key={t.mint}><td><CoinLink symbol={t.symbol ?? "Unknown"} name={t.name} mint={t.mint} /></td><td className="num">{amount(t.amount)}</td><td className="num">{price(t.price)}</td><td className="num">{t.value == null ? "no price" : usd(t.value)}</td></tr>)}</Table></div>}</>}
    </Card>
  );
}

export default function Portfolio() {
  const { has } = useMe(), w = useApi<Wallets>("/wallets", ["order"], 60), p = useApi<Performance>(has("portfolio_analytics") ? "/performance" : null, ["order", "position"], 60);
  return (
    <Page title="Portfolio" lead="Balances come directly from the blockchain, prices from Jupiter.">
      {has("portfolio_analytics") && <Card title="Performance" aside="From booked transactions, network fees listed separately"><Load q={p}>{(d) => <>
        <Stats><Stat label="Realised result" value={signed(d.realised_sol)} /><Stat label="Closed positions" value={d.closed} note={d.win_rate == null ? undefined : `${share(d.win_rate)} with a gain`} /><Stat label="Open value" value={sol(d.open ? d.open_value_sol : 0)} note={d.open ? `cost ${sol(d.open_cost_sol)}` : undefined} /><Stat label="Network fees" value={sol(d.network_fees_sol, 5)} /><Stat label="Best / worst" value={d.best_pct == null ? "–" : `${pct(d.best_pct, 0)} / ${pct(d.worst_pct, 0)}`} /></Stats>
        {d.curve.length > 1 && <div className="mt-5"><h3 className="mb-2 text-[13px] text-dim">Realised result in SOL, added up</h3><Curve points={d.curve} /></div>}</>}</Load></Card>}
      <Load q={w}>{(d) => d.external || d.trading ? <>{d.trading && <Wallet title="Trading wallet" w={d.trading} />}{d.external && <Wallet title="Own wallet" w={d.external} />}</> : <Card><p className="text-dim">No wallet is connected. <Link className="text-accent underline" href="/wallet">Connect Phantom</Link></p></Card>}</Load>
    </Page>
  );
}
