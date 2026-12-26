"use client";

import { useState } from "react";
import { ExitFields } from "@/components/exits";
import { OrderResult, OwnWallet } from "@/components/trade";
import { Button, Card, Change, CoinLink, Dialog, Load, Notice, Page, Table, Tabs } from "@/components/ui";
import { api } from "@/lib/api";
import { age, ago, amount, signed, sol, when } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Order, Position } from "@/lib/types";

function Sell({ p, close, done }: { p: Position; close: () => void; done: () => void }) {
  const [share, setShare] = useState(100), [key] = useState(() => crypto.randomUUID()), [result, setResult] = useState<{ order: Order | null } | null>(null);
  const raw = String((BigInt(p.tokens_raw) * BigInt(share)) / 100n);
  return (
    <Dialog title={`Sell ${p.symbol}`} close={() => { close(); done(); }}>
      {result ? <OrderResult order={result.order} /> : <div className="space-y-4">
        <div className="flex flex-wrap gap-2">{[25, 50, 75, 100].map((x) => <button key={x} aria-pressed={share === x} onClick={() => setShare(x)} className={`num rounded-md border px-3 py-1.5 ${share === x ? "border-accent bg-raised" : "border-line text-dim"}`}>{x}%</button>)}</div>
        <p>Sell {amount((p.tokens * share) / 100)} {p.symbol}{p.value_sol != null && <>, worth about <b className="num">{sol((p.value_sol * share) / 100)}</b> at the last price ({ago(p.value_at)})</>}. The price at the moment of the sale decides.</p>
        {p.in_own_wallet ? <OwnWallet side="sell" mint={p.mint} raw={raw} label="Prepare for wallet" /> : <Button tone="danger" run={async () => setResult(await api("/trade/sell", "POST", { position: p.id, pct: share, key }))}>Sell {share}% now</Button>}
      </div>}
    </Dialog>
  );
}

function Edit({ p, close, done }: { p: Position; close: () => void; done: () => void }) {
  const [x, setX] = useState(p.exits);
  return <Dialog title={`Exit rules for ${p.symbol}`} close={close}><ExitFields value={x} set={setX} /><div className="mt-5"><Button tone="primary" run={async () => { await api(`/positions/${p.id}/exits`, "PUT", x); done(); close(); }}>Save rules</Button></div></Dialog>;
}

const rules = (x: Position["exits"]) => [...x.take_profit.map((s) => `+${s.gain_pct}% sell ${s.sell_pct}%`), x.stop_loss_pct && `stop −${x.stop_loss_pct}%`, x.trailing_pct && `trailing ${x.trailing_pct}%`, x.max_hold_min && `max. ${Math.round(x.max_hold_min / 60)} h`].filter(Boolean).join(" · ");

export default function Positions() {
  const [tab, setTab] = useState<"open" | "closed">("open"), q = useApi<Position[]>(`/positions?status=${tab}`, ["position", "order"], 20);
  const [sell, setSell] = useState<Position | null>(null), [edit, setEdit] = useState<Position | null>(null), [all, setAll] = useState(false), [note, setNote] = useState("");
  return (
    <Page title="Trading Positions" lead="Values use the latest market price. A sale brings less, because of price impact and pool fees."
      aside={<div className="flex flex-wrap gap-2"><Tabs value={tab} set={setTab} options={[["open", "Open"], ["closed", "Closed"]]} />{tab === "open" && !!q.data?.length && <Button tone="danger" run={() => setAll(true)}>Sell everything</Button>}</div>}>
      {note && <Notice>{note}</Notice>}
      <Card><Load q={q} empty={tab === "open" ? "You have no open position." : "No position has been closed yet."}>{(rows) => tab === "open" ? (
        <Table min={860} head={["Token", "Amount", "Invested", "Value now", "Result", "Highest", "Held", ""]}>{rows.map((p) => (
          <tr key={p.id}><td><CoinLink symbol={p.symbol} mint={p.mint} /><div className="mt-1 text-[12.5px] text-faint">{p.in_own_wallet ? "In your own wallet: exits are messages only, you sign the sale" : rules(p.exits) || "No automatic exit"}</div></td>
            <td className="num">{amount(p.tokens)}</td><td className="num">{sol(p.cost_sol)}</td><td className="num">{sol(p.value_sol)}{p.proceeds_sol > 0 && <div className="text-[12.5px] text-faint">+ {sol(p.proceeds_sol)} received</div>}</td><td><Change x={p.gain_pct} /></td><td><Change x={p.peak_gain_pct} /></td><td>{age(p.opened_at)}</td>
            <td><span className="inline-flex gap-2"><Button small run={() => setEdit(p)}>Exits</Button><Button small run={() => setSell(p)}>Sell</Button></span></td></tr>))}</Table>
      ) : (
        <Table min={640} head={["Token", "Invested", "Received", "Result", "Reason", "Closed"]}>{rows.map((p) => <tr key={p.id}><td><CoinLink symbol={p.symbol} mint={p.mint} /></td><td className="num">{sol(p.cost_sol)}</td><td className="num">{sol(p.proceeds_sol)}</td><td className={`num ${(p.result_sol ?? 0) > 0 ? "text-up" : "text-down"}`}>{signed(p.result_sol)}</td><td>{p.close_reason ?? "–"}</td><td>{when(p.closed_at)}</td></tr>)}</Table>
      )}</Load></Card>
      {sell && <Sell p={sell} close={() => setSell(null)} done={q.reload} />}
      {edit && <Edit p={edit} close={() => setEdit(null)} done={q.reload} />}
      {all && <Dialog title="Sell all positions?" close={() => setAll(false)}><p className="mb-4 text-dim">Every open position in the trading wallet is sold at the current price. This cannot be undone. Positions in your own wallet are not touched.</p><Button tone="danger" run={async () => { await api("/trade/sell-all", "POST"); setAll(false); setNote("The sales were started. Results appear here as the blockchain confirms them."); q.reload(); }}>Sell everything now</Button></Dialog>}
    </Page>
  );
}
