"use client";

import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api";
import { amount, pct, sol } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Order, Preview, Trading, Wallets } from "@/lib/types";
import { sendTransaction, useWallets } from "@/lib/wallet";
import { useMe } from "./session";
import { Address, Button, Card, Dialog, Notice, NumberField, Tabs } from "./ui";

/** Says exactly what is known. "Confirmed" appears only for transactions that the blockchain has confirmed. */
export function OrderResult({ order }: { order: Order | null }) {
  if (!order) return <Notice>The transaction is on its way. The result appears here and in Telegram as soon as the blockchain has confirmed it.</Notice>;
  if (order.status === "confirmed") return <Notice tone="good">{order.side === "buy" ? "Bought" : "Sold"} {order.symbol} for {sol(order.sol)}, network fee {sol(order.fee_sol, 6)}. Confirmed on the blockchain. {order.signature && <Address kind="tx" value={order.signature} />}</Notice>;
  if (["failed", "expired", "rejected"].includes(order.status)) return <Notice tone="danger">Not carried out: {order.error ?? order.status}. {order.signature && <Address kind="tx" value={order.signature} />}</Notice>;
  return <Notice>The transaction was sent and is not confirmed yet.</Notice>;
}

const Line = ({ label, children }: { label: string; children: React.ReactNode }) => <div className="flex justify-between gap-4 py-1"><dt className="text-dim">{label}</dt><dd className="num text-right">{children}</dd></div>;

export function BuyPanel({ mint, symbol, blockers }: { mint: string; symbol: string; blockers: string[] }) {
  const { has } = useMe(), [from, setFrom] = useState<"trading" | "own">("trading"), [value, setValue] = useState<number | null>(0.05);
  const [preview, setPreview] = useState<Preview | null>(null), [accept, setAccept] = useState(false), [result, setResult] = useState<{ order: Order | null } | null>(null);
  const trading = useApi<Trading>(has("auto_trading") ? "/trading" : null);
  if (!has("auto_trading")) return <Card title={`Buy ${symbol}`}><p className="text-dim">Trading is part of Pro and Elite. <Link href="/subscription" className="text-accent underline">Compare plans</Link></p></Card>;
  const max = trading.data?.settings.max_trade_sol;
  return (
    <Card title={`Buy ${symbol}`}>
      <div className="space-y-4">
        <Tabs value={from} set={(v) => { setFrom(v); setResult(null); }} options={[["trading", "Trading wallet"], ["own", "Own wallet"]]} />
        <NumberField label="Amount" unit="SOL" value={value} set={setValue} hint={from === "trading" ? <>Your maximum per purchase is {sol(max)}. <Link className="underline" href="/autotrade">Change</Link></> : "You confirm the transaction in Phantom."} />
        <div className="flex flex-wrap gap-1.5">{[0.05, 0.1, 0.25, 0.5].filter((x) => from === "own" || !max || x <= max).map((x) => <button key={x} className="num rounded border border-line px-2 py-0.5 text-[13px] text-dim hover:text-text" onClick={() => setValue(x)}>{x}</button>)}</div>
        {blockers.length > 0 && <label className="flex items-start gap-2.5 text-down"><input type="checkbox" className="mt-1" checked={accept} onChange={(e) => setAccept(e.target.checked)} /><span>I have seen the critical warnings and want to buy anyway.</span></label>}
        {from === "trading" ? <Button tone="primary" className="w-full" disabled={!value || (blockers.length > 0 && !accept)} run={async () => { setResult(null); setPreview(await api<Preview>("/trade/preview", "POST", { mint, sol: value })); }}>Preview purchase</Button>
          : <OwnWallet side="buy" mint={mint} raw={value ? String(Math.round(value * 1e9)) : null} disabled={blockers.length > 0 && !accept} label="Prepare for wallet" />}
        {result && <OrderResult order={result.order} />}
      </div>
      {preview && <Dialog title={`Buy ${preview.symbol}?`} close={() => setPreview(null)}>
        <dl className="divide-y divide-line/60">
          <Line label="You pay">{sol(preview.sol)}</Line><Line label="You receive about">{amount(preview.tokens)} {preview.symbol}</Line><Line label={`At least, with ${preview.slippage_pct}% slippage`}>{amount(preview.min_tokens)} {preview.symbol}</Line>
          <Line label="Price impact">{preview.impact_pct == null ? "unknown" : pct(-Math.abs(preview.impact_pct), 2)}</Line><Line label="Priority fee, at most">{sol(preview.max_priority_sol, 6)}</Line><Line label="Route">{[preview.route].flat().join(", ") || "–"}</Line><Line label="Risk of the token">{preview.risk ?? "unknown"} of 100</Line>
        </dl>
        {preview.impact_pct != null && Math.abs(preview.impact_pct) > preview.max_impact_pct && <div className="mt-3"><Notice tone="warn">The price impact is above your limit of {preview.max_impact_pct}%. The purchase will be refused.</Notice></div>}
        <p className="my-4 text-[13px] text-dim">This is a real purchase with real money. The preview is valid for 90 seconds. ReportIntel adds no fee.</p>
        <div className="flex gap-2"><Button tone="primary" run={async () => { const r = await api<{ order: Order | null }>("/trade/buy", "POST", { id: preview.id, accept_danger: accept }); setPreview(null); setResult(r); }}>Buy for {sol(preview.sol)}</Button><Button run={() => setPreview(null)}>Cancel</Button></div>
      </Dialog>}
    </Card>
  );
}

/** The platform prepares a swap for the connected wallet. Only the wallet itself can sign and send it. */
export function OwnWallet({ side, mint, raw, disabled, label }: { side: "buy" | "sell"; mint: string; raw: string | null; disabled?: boolean; label: string }) {
  const wallets = useApi<Wallets>("/wallets"), found = useWallets();
  const [plan, setPlan] = useState<{ id: string; transaction: string; impact_pct: number | null; route: string[] } | null>(null), [result, setResult] = useState<{ order: Order | null } | null>(null);
  const mine = wallets.data?.external;
  if (wallets.data && !mine) return <p className="text-dim">No own wallet is connected. <Link href="/wallet" className="text-accent underline">Connect Phantom</Link></p>;
  if (found && !found.length) return <Notice>This browser has no Solana wallet. Install the Phantom extension, or open this page in the Phantom app.</Notice>;
  return (
    <div className="space-y-3">
      {!plan ? <Button tone="primary" className="w-full" disabled={disabled || !raw || !mine} run={async () => { setResult(null); setPlan(await api("/trade/phantom", "POST", { side, mint, amount: raw })); }}>{label}</Button> : <>
        <p className="text-[13px] text-dim">Price impact {plan.impact_pct == null ? "unknown" : pct(-Math.abs(plan.impact_pct), 2)}, via {plan.route.join(", ") || "Jupiter"}. Check the amounts in your wallet before you confirm.</p>
        <div className="flex flex-wrap gap-2">{found?.map((w) => <Button key={w.name} tone="primary" run={async () => { const signature = await sendTransaction(w, plan.transaction, mine!.address); const id = plan.id; setPlan(null); setResult(await api(`/trade/phantom/${id}`, "POST", { signature })); }}>Confirm in {w.name}</Button>)}<Button run={() => setPlan(null)}>Cancel</Button></div></>}
      {result && <OrderResult order={result.order} />}
    </div>
  );
}
