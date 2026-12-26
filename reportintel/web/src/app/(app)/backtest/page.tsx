"use client";

import Link from "next/link";
import { useState } from "react";
import { Curve } from "@/components/charts";
import { useMe } from "@/components/session";
import { Button, Card, Change, Field, Notice, Page, Stat, Stats, Table } from "@/components/ui";
import { api } from "@/lib/api";
import { pct, share, short, signed, sol, when } from "@/lib/format";
import type { Backtest } from "@/lib/types";

export default function BacktestPage() {
  const { has } = useMe(), [preset, setPreset] = useState(""), [days, setDays] = useState(7), [r, setR] = useState<Backtest | null>(null);
  return (
    <Page title="Backtest" lead="Runs a strategy over the prices and scores that ReportIntel recorded. A signal is filled at the next recorded price, minus slippage, pool fees and network fees.">
      {!has("backtest") ? <Card><p className="text-dim">Backtests are part of Elite. <Link className="text-accent underline" href="/subscription">Compare plans</Link></p></Card> : <>
        <Card><div className="flex flex-wrap items-end gap-4">
          <Field label="Strategy"><select className="field" value={preset} onChange={(e) => setPreset(e.target.value)}><option value="">My current settings</option><option value="conservative">Conservative</option><option value="balanced">Balanced</option><option value="aggressive">Aggressive</option></select></Field>
          <Field label="Period"><select className="field" value={days} onChange={(e) => setDays(Number(e.target.value))}>{[1, 3, 7, 14, 30, 45].map((d) => <option key={d} value={d}>{d === 1 ? "Last day" : `Last ${d} days`}</option>)}</select></Field>
          <Button tone="primary" run={async () => setR(await api("/backtest", "POST", { preset: preset || null, days }))}>Run backtest</Button></div></Card>
        {r && <Card title="Result" aside={`${r.tokens} tokens with recorded prices`}><div className="space-y-5">
          <Notice tone={r.reliable ? "info" : "warn"}>{r.note}</Notice>
          {r.trades > 0 && <><Stats><Stat label="Result" value={signed(r.result_sol)} note="with your amount per purchase" /><Stat label="Trades" value={r.trades} /><Stat label="With a gain" value={share(r.win_rate)} /><Stat label="Average" value={pct(r.average_pct)} /><Stat label="Largest drop" value={sol(-r.max_drawdown_sol)} /><Stat label="Gains / losses" value={r.profit_factor?.toFixed(2) ?? "–"} /></Stats>
            {r.curve.length > 1 && <Curve points={r.curve} />}
            <Table min={480} head={["Token", "Bought", "Sold", "Result", "Reason"]}>{[...r.last].reverse().map((x, i) => <tr key={i}><td><Link className="font-mono text-[13px] hover:text-accent" href={`/token/${x.mint}`}>{short(String(x.mint))}</Link></td><td>{when(Number(x.entry))}</td><td>{when(Number(x.exit))}</td><td><Change x={Number(x.return_pct)} /></td><td>{x.reason}</td></tr>)}</Table></>}
        </div></Card>}</>}
    </Page>
  );
}
