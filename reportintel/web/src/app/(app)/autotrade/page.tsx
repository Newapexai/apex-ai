"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ExitFields } from "@/components/exits";
import { useMe } from "@/components/session";
import { Button, Card, Field, Load, Notice, NumberField, Page, Tabs, Toggle } from "@/components/ui";
import { api } from "@/lib/api";
import { sol, when } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Trading, TradingSettings } from "@/lib/types";

type Num = Exclude<{ [K in keyof TradingSettings]: TradingSettings[K] extends number | null ? K : never }[keyof TradingSettings], undefined>;

function Form({ d, saved }: { d: Trading; saved: () => void }) {
  const { has } = useMe(), [x, setX] = useState(d.settings), [excluded, setExcluded] = useState(d.settings.excluded.join("\n")), [note, setNote] = useState("");
  useEffect(() => { setX(d.settings); setExcluded(d.settings.excluded.join("\n")); }, [d.settings]);
  const put = (c: Partial<TradingSettings>) => { setNote(""); setX({ ...x, ...c }); };
  const n = (k: Num, label: string, unit?: string, hint?: string, optional?: boolean, scale = 1) => <NumberField key={k} label={label} unit={unit} hint={hint} optional={optional} value={x[k] == null ? null : (x[k] as number) / scale} set={(v) => put({ [k]: v == null ? (optional ? null : 0) : v * scale })} />;
  const grid = "grid grid-cols-2 gap-3 md:grid-cols-3";
  return (
    <Card title="Strategy" aside="Applies to new purchases. Open positions keep their own exit rules.">
      <div className="space-y-7">
        <div><div className="mb-2 text-[13px] text-dim">Start from a preset</div><Tabs value={d.preset} set={(p) => { if (d.presets[p]) { setX(d.presets[p]); setNote("Preset loaded. Save to use it."); } }} options={[["conservative", "Conservative"], ["balanced", "Balanced"], ["aggressive", "Aggressive"], ...(d.presets[d.preset] ? [] : [["custom", "Your own"] as [string, string]])]} /></div>
        <fieldset><legend className="mb-2 font-medium">How much</legend><div className={grid}>{n("max_trade_sol", "Per purchase", "SOL", `Platform limit ${d.platform_max_trade_sol} SOL`)}{n("max_daily_sol", "In 24 hours", "SOL")}{n("max_exposure_sol", "In all open positions", "SOL")}{n("max_positions", "Open positions")}{n("max_slippage_bps", "Slippage", "%", undefined, false, 100)}{n("max_price_impact_pct", "Price impact", "%")}{n("max_priority_lamports", "Priority fee", "SOL", "Highest amount per transaction", false, 1e9)}</div></fieldset>
        <fieldset><legend className="mb-2 font-medium">Which tokens</legend><div className={grid}>{n("min_score", "Lowest AI score")}{n("max_risk", "Highest risk", "of 100")}{n("min_liquidity", "Lowest liquidity", "$")}{n("min_market_cap", "Lowest market cap", "$")}{n("min_volume_1h", "Lowest volume, 1 h", "$")}{n("min_age_min", "Lowest age", "min")}{n("max_age_min", "Highest age", "min", undefined, true)}{n("min_buy_share", "Buyers among traders", "%")}{n("max_change_1h", "Highest rise, 1 h", "%", "Does not buy what has already risen more", true)}{has("advanced_trading") && n("min_p_up", "Lowest probability of a rise", "%")}</div>
          <div className="mt-3 space-y-3"><Toggle on={x.allow_promoted} set={(v) => put({ allow_promoted: v })} label="Also buy tokens with paid promotion" /><Field label="Never buy these tokens" hint="One address per line"><textarea className="field font-mono text-[13px]" rows={2} value={excluded} onChange={(e) => setExcluded(e.target.value)} /></Field></div></fieldset>
        <fieldset><legend className="mb-3 font-medium">When to sell</legend><ExitFields value={x.exits} set={(exits) => put({ exits })} /></fieldset>
        <div className="flex flex-wrap items-center gap-3"><Button tone="primary" run={async () => { const r = await api<{ needs_signature: boolean }>("/trading", "PUT", { changes: { ...x, excluded: excluded.split(/\s+/).filter(Boolean) } }); setNote(r.needs_signature ? "Saved. The new limits are above what you signed: please sign them on the wallet page." : "Saved."); saved(); }}>Save strategy</Button><span role="status" className="text-dim">{note}</span></div>
      </div>
    </Card>
  );
}

export default function AutoTrade() {
  const { has } = useMe(), q = useApi<Trading>("/trading"), [sure, setSure] = useState(false);
  return (
    <Page title="Auto Trading" lead="Buys tokens that meet all of your conditions, and sells by your rules. A token with a critical security warning is never bought.">
      {!has("auto_trading") && <Notice>Automated trading is part of Pro and Elite. <Link className="text-accent underline" href="/subscription">Compare plans</Link></Notice>}
      <Load q={q}>{(d) => { const live = !!d.mandate_expires && new Date(d.mandate_expires) > new Date(); return <>
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-5">
            <div><div className="text-lg font-semibold">{d.emergency ? "Emergency stop is active" : d.auto ? "Automatic trading is on" : "Automatic trading is off"}</div>
              <p className="text-dim">{d.emergency ? "Nothing is bought or sold automatically, not even by a stop-loss." : live ? <>Authorised until {when(d.mandate_expires)}. At most {sol(d.settings.max_trade_sol)} per purchase.</> : <>You have not authorised trading yet. <Link className="text-accent underline" href="/wallet">Go to wallets</Link></>}</p></div>
            <div className="flex flex-wrap gap-3">
              {!d.emergency && <Button tone={d.auto ? "plain" : "primary"} disabled={!has("auto_trading") && !d.auto} run={async () => { await api("/trading/auto", "POST", { on: !d.auto }); await q.reload(); }}>{d.auto ? "Turn off" : "Turn on"}</Button>}
              {d.emergency ? <Button run={async () => { await api("/trading/emergency", "POST", { on: false }); await q.reload(); }}>End emergency stop</Button>
                : sure ? <Button tone="danger" run={async () => { await api("/trading/emergency", "POST", { on: true }); setSure(false); await q.reload(); }}>Yes, stop everything</Button> : <Button tone="danger" run={() => setSure(true)}>Emergency stop</Button>}
            </div></div>
          {sure && !d.emergency && <p className="mt-3 text-[13px] text-dim">The emergency stop ends all automatic purchases and sales. Open positions stay as they are, without a stop-loss. You can still sell by hand. <button className="underline" onClick={() => setSure(false)}>Cancel</button></p>}
          {live && d.needs_signature && <div className="mt-4"><Notice tone="warn">Your settings are above the limits you signed. <Link className="text-accent underline" href="/wallet">Sign the new limits</Link></Notice></div>}
        </Card>
        <Form d={d} saved={q.reload} /></>; }}</Load>
    </Page>
  );
}
