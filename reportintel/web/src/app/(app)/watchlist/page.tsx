"use client";

import { TokenTable } from "@/components/tokens";
import { useMe } from "@/components/session";
import { Button, Card, CoinLink, Load, Page, Table } from "@/components/ui";
import { api } from "@/lib/api";
import { price, usd, when } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Row, Rule } from "@/lib/types";

const METRIC: Record<string, string> = { price: "Price", market_cap: "Market cap", liquidity: "Liquidity", score: "AI score" };

export default function Watchlist() {
  const { me, has } = useMe(), q = useApi<{ tokens: Row[]; rules: Rule[] }>("/watchlist", ["scan"], 90);
  return (
    <Page title="Watchlists" lead="Watched tokens are updated with every scan, even when no list mentions them any more.">
      <Load q={q}>{(d) => <>
        <Card title="Tokens" aside={`${d.tokens.length} of ${me.subscription.limits.watchlist ?? 0}`}>{d.tokens.length ? <><TokenTable rows={d.tokens} /><div className="mt-3 flex flex-wrap gap-2">{d.tokens.map((t) => <Button key={t.mint} small run={async () => { await api(`/watchlist/${t.mint}`, "DELETE"); await q.reload(); }}>Remove {t.symbol}</Button>)}</div></> : <p className="text-dim">Nothing here yet. Find a token above and press Watch.</p>}</Card>
        <Card title="Alert rules" aside={has("custom_alerts") ? `${d.rules.filter((r) => r.active).length} active` : undefined}>{!has("custom_alerts") ? <p className="text-dim">Custom alert rules are part of Pro and Elite.</p> : d.rules.length ? (
          <Table min={520} head={["Token", "Rule", "Status", ""]}>{d.rules.map((r) => <tr key={r.id}><td><CoinLink symbol={r.symbol} mint={r.mint} /></td><td>{METRIC[r.metric] ?? r.metric} {r.above ? "above" : "below"} {r.metric === "score" ? r.value : r.metric === "price" ? price(r.value) : usd(r.value)}</td><td>{r.fired_at ? `Reached ${when(r.fired_at)}` : "Waiting"}</td><td><Button small run={async () => { await api(`/rules/${r.id}`, "DELETE"); await q.reload(); }}>Delete</Button></td></tr>)}</Table>) : <p className="text-dim">No rules yet. You create one on the page of a token.</p>}</Card>
      </>}</Load>
    </Page>
  );
}
