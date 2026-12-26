"use client";

import { useState } from "react";
import { useMe } from "@/components/session";
import { Address, Button, Card, Dialog, Field, Load, Notice, Page, Table } from "@/components/ui";
import { api } from "@/lib/api";
import { amount, day, NONE, sol, when } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { WalletInfo, Wallets } from "@/lib/types";
import { connect, signText, useWallets } from "@/lib/wallet";

/** Shows the text before the wallet asks for the signature, and then sends the signature to our server. */
function Sign({ begin, confirm, address, label, done }: { begin: () => Promise<{ text: string }>; confirm: string; address: string; label: string; done: () => void }) {
  const found = useWallets(), [text, setText] = useState("");
  if (found && !found.length) return <NoWallet />;
  if (!text) return <Button tone="primary" run={async () => setText((await begin()).text)}>{label}</Button>;
  return (
    <div className="space-y-3">
      <pre className="overflow-x-auto rounded-md border border-line bg-ink p-3 font-mono text-[12.5px] leading-relaxed whitespace-pre-wrap">{text}</pre>
      <p className="text-[13px] text-dim">Your wallet shows the same text. Signing it moves no money.</p>
      <div className="flex flex-wrap gap-2">{found?.map((w) => <Button key={w.name} tone="primary" run={async () => { const signature = await signText(w, text, address); await api(confirm, "POST", { signature }); setText(""); done(); }}>Sign with {w.name}</Button>)}<Button run={() => setText("")}>Cancel</Button></div>
    </div>
  );
}

function NoWallet() {
  const { me } = useMe();
  return <Notice>This browser has no Solana wallet. On a computer, install the <a className="text-accent underline" href="https://phantom.com/download" target="_blank" rel="noopener noreferrer">Phantom extension</a> and load this page again. On a phone, open the {me.bot ? <a className="text-accent underline" href={`https://t.me/${me.bot}`} target="_blank" rel="noopener noreferrer">bot</a> : "bot"}, choose My Wallet and press the button for Phantom.</Notice>;
}

function Connect({ done }: { done: () => void }) {
  const found = useWallets();
  if (found && !found.length) return <NoWallet />;
  return <div className="flex flex-wrap gap-2">{found?.map((w) => <Button key={w.name} tone="primary" run={async () => {
    const { address } = await connect(w), { text } = await api<{ text: string }>("/wallets/connect", "POST", { address });
    await api("/wallets/connect/confirm", "POST", { signature: await signText(w, text, address) }); done();
  }}>Connect {w.name}</Button>)}</div>;
}

function Balance({ w }: { w: WalletInfo }) {
  if (w.error) return <Notice tone="warn">The balance could not be read. {w.error}</Notice>;
  return <p><b className="num text-lg">{sol(w.sol)}</b> <span className="text-dim">and {w.tokens?.length ?? 0} tokens</span></p>;
}

function Withdraw({ w, close, done }: { w: WalletInfo; close: () => void; done: () => void }) {
  const [asset, setAsset] = useState("SOL"), [value, setValue] = useState(""), [result, setResult] = useState<{ signature: string } | null>(null);
  const token = w.tokens?.find((t) => t.mint === asset), decimals = token?.decimals ?? 9;
  const raw = () => { const m = /^(\d*)[.,]?(\d*)$/.exec(value.trim()); if (!m || (!m[1] && !m[2]) || m[2].length > decimals) throw new Error("Please enter a valid amount."); return BigInt((m[1] || "0") + m[2].padEnd(decimals, "0")).toString(); };
  return (
    <Dialog title="Withdraw from the trading wallet" close={close}>
      {result ? <Notice tone="good">Withdrawn and confirmed on the blockchain. <Address kind="tx" value={result.signature} /></Notice> : <div className="space-y-4">
        <Field label="What"><select className="field" value={asset} onChange={(e) => setAsset(e.target.value)}><option value="SOL">SOL ({sol(w.sol)})</option>{w.tokens?.map((t) => <option key={t.mint} value={t.mint}>{t.symbol ?? t.mint.slice(0, 6)} ({amount(t.amount)})</option>)}</select></Field>
        <Field label="Amount" hint="Leave empty to withdraw everything."><input className="field num" inputMode="decimal" placeholder="everything" value={value} onChange={(e) => setValue(e.target.value)} /></Field>
        <div><div className="text-[13px] text-dim">To your own wallet. No other address is possible.</div>{w.owner && <Address full value={w.owner} />}</div>
        <p className="text-[13px] text-dim">The answer comes when the blockchain has confirmed it. That can take up to a minute.</p>
        <Button tone="primary" run={async () => { setResult(await api("/withdraw", "POST", { asset, amount: value.trim() ? raw() : null })); done(); }}>Withdraw</Button></div>}
    </Dialog>
  );
}

function Activity({ kind }: { kind: "external" | "trading" }) {
  const q = useApi<{ signature: string; ok: boolean; time: number | null }[]>(`/wallets/${kind}/activity`, ["order"]);
  return <Load q={q} empty="No transactions yet.">{(rows) => <Table min={360} head={["Transaction", "Result", "Time"]}>{rows.slice(0, 15).map((r) => <tr key={r.signature}><td><Address kind="tx" value={r.signature} /></td><td>{r.ok ? "Successful" : <span className="text-down">Failed</span>}</td><td>{r.time ? when(r.time) : NONE}</td></tr>)}</Table>}</Load>;
}

export default function WalletPage() {
  const { has } = useMe(), q = useApi<Wallets>("/wallets", ["order"], 60), [days, setDays] = useState(30), [out, setOut] = useState(false);
  return (
    <Page title="Wallets" lead="ReportIntel never needs your recovery phrase or a private key. If anybody asks for one in our name, it is fraud.">
      <Load q={q}>{(d) => { const { external: e, trading: t, mandate: m } = d, live = !!d.mandate_expires && new Date(d.mandate_expires) > new Date(); return <>
        <Card title="1. Your own wallet" aside={e ? `Connected since ${day(e.since)}` : "Read access only"}>
          {!e ? <div className="space-y-3"><p className="max-w-[65ch] text-dim">Connect Phantom to see your balance and to own a trading wallet. A signed text proves that the wallet is yours. Nothing can be spent with it.</p><Connect done={q.reload} /></div>
            : <div className="space-y-4"><Address full value={e.address} /><Balance w={e} /><details><summary className="text-dim">Recent activity</summary><div className="mt-2"><Activity kind="external" /></div></details><Button small run={async () => { await api("/wallets/external", "DELETE"); q.reload(); }}>Disconnect</Button></div>}
        </Card>
        <Card title="2. Trading wallet" aside={t ? `Created ${day(t.since)}` : undefined}>
          {t ? <div className="space-y-4"><div><div className="text-[13px] text-dim">Send SOL to this address to fund it</div><Address full value={t.address} /></div><Balance w={t} />
            {t.owner && <p className="text-dim">Withdrawals go only to <Address value={t.owner} /></p>}
            <details><summary className="text-dim">Recent activity</summary><div className="mt-2"><Activity kind="trading" /></div></details><Button run={() => setOut(true)}>Withdraw</Button></div>
            : !has("auto_trading") ? <p className="text-dim">A trading wallet is part of Pro and Elite.</p>
            : <div className="space-y-3"><p className="max-w-[65ch] text-dim">A separate wallet for trading. Its key lies encrypted with our signing service, which signs only swaps within your limits and withdrawals to your own wallet. Put in only what you can lose.</p>
              {e ? <Sign label="Create trading wallet" address={e.address} begin={() => api("/wallets/trading", "POST")} confirm="/wallets/trading/confirm" done={q.reload} /> : <p>Connect your own wallet first.</p>}</div>}
        </Card>
        {t && <Card title="3. Authorisation to trade" aside={live ? `Valid until ${when(d.mandate_expires)}` : "Not active"}>
          <div className="space-y-4">
            {live && m && <dl className="grid max-w-md grid-cols-[1fr_auto] gap-y-1"><dt className="text-dim">Maximum per purchase</dt><dd className="num">{sol(m.max_trade_lamports / 1e9)}</dd><dt className="text-dim">Maximum in 24 hours</dt><dd className="num">{sol(m.max_day_lamports / 1e9)}</dd><dt className="text-dim">Maximum slippage</dt><dd className="num">{m.max_slippage_bps / 100}%</dd></dl>}
            {live && d.needs_signature && <Notice tone="warn">Your settings are above the limits you signed. Purchases above them are refused until you sign the new limits.</Notice>}
            {has("auto_trading") ? <><Field label="Valid for"><select className="field max-w-48" value={days} onChange={(x) => setDays(Number(x.target.value))}>{[7, 30, 60, 90].map((x) => <option key={x} value={x}>{x} days</option>)}</select></Field>
              <Sign key={days} label={live ? "Sign the current limits again" : "Authorise trading"} address={t.owner!} begin={() => api("/mandate", "POST", { days })} confirm="/mandate/confirm" done={q.reload} /></> : <p className="text-dim">Without an active Pro or Elite subscription nothing new is bought. Sales work as long as the authorisation is valid.</p>}
            {live && <Button small tone="danger" run={async () => { await api("/mandate", "DELETE"); q.reload(); }}>End authorisation</Button>}
            <p className="text-[13px] text-faint">The limits come from your <a className="underline" href="/autotrade">trading settings</a>. After the authorisation ends, nothing is bought or sold any more, not even by a stop-loss. Withdrawals keep working.</p>
          </div></Card>}
        {out && t && <Withdraw w={t} close={() => setOut(false)} done={q.reload} />}
      </>; }}</Load>
    </Page>
  );
}
