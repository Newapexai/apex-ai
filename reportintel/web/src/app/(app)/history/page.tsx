"use client";

import { useMe } from "@/components/session";
import { Address, Card, CoinLink, Load, Page, Table } from "@/components/ui";
import { pct, sol, when } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Order } from "@/lib/types";

const STATUS: Record<string, [string, string]> = { confirmed: ["Confirmed", "text-up"], failed: ["Failed", "text-down"], expired: ["Not carried out", "text-warn"], rejected: ["Refused", "text-warn"], created: ["Prepared", "text-dim"], signed: ["Signed", "text-dim"], submitted: ["Sent, waiting", "text-dim"] };

export default function History() {
  const { has } = useMe(), q = useApi<Order[]>("/history", ["order"], 60);
  return (
    <Page title="Trade History" lead="Amounts and fees are read from the confirmed transaction on the blockchain." aside={has("reports") ? <a href="/api/report.csv" download className="rounded-md border border-line bg-raised px-3.5 py-1.5 font-medium hover:border-faint">Download CSV</a> : undefined}>
      <Card><Load q={q} empty="You have not traded yet.">{(rows) => (
        <Table min={860} head={["Token", "Side", "Amount", "Network fee", "Impact", "Reason", "Status", "Time", "Transaction"]}>{rows.map((o) => { const [label, tone] = STATUS[o.status] ?? [o.status, "text-dim"]; return (
          <tr key={o.id}><td><CoinLink symbol={o.symbol} mint={o.mint} /></td><td>{o.side === "buy" ? "Buy" : "Sell"}</td><td className="num">{sol(o.sol)}</td><td className="num">{sol(o.fee_sol, 6)}</td><td className="num">{o.impact_pct == null ? "–" : pct(-Math.abs(o.impact_pct), 2)}</td>
            <td className="max-w-52"><span className="line-clamp-2">{o.reason}</span></td><td className={tone}>{label}{o.error && <div className="max-w-52 text-[12.5px] text-faint">{o.error}</div>}</td><td className="whitespace-nowrap">{when(o.confirmed_at ?? o.created_at)}</td><td>{o.signature ? <Address kind="tx" value={o.signature} /> : "–"}</td></tr>); })}</Table>)}</Load></Card>
    </Page>
  );
}
