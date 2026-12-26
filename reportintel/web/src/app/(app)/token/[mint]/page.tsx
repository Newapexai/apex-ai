"use client";

import { useParams } from "next/navigation";
import { useState } from "react";
import { Bars, Candles } from "@/components/charts";
import { useMe } from "@/components/session";
import { BuyPanel } from "@/components/trade";
import { Address, Button, Card, Change, Coin, Field, Load, Notice, Page, Risk, Stat, Stats, Tabs } from "@/components/ui";
import { api } from "@/lib/api";
import { age, ago, count, price, share, usd, when } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Check, Token } from "@/lib/types";

const PARTS: Record<string, string> = { momentum: "Momentum", volume: "Volume", buyers: "Buyers", liquidity: "Liquidity", holders: "Holder growth", sentiment: "Market sentiment", history: "Track record of similar scores", safety: "Security" };
const SIGN: Record<Check["status"], [string, string, string]> = { ok: ["✓", "text-up", "passed"], warn: ["⚠", "text-warn", "warning"], danger: ["⛔", "text-down", "danger"], unknown: ["?", "text-faint", "no result"] };

function Chart({ mint }: { mint: string }) {
  const [interval, setInterval] = useState<"5m" | "15m" | "1h" | "4h" | "1d">("1h"), q = useApi<{ rows: number[][] }>(`/token/${mint}/candles?interval=${interval}`, [], 60);
  return <Card title="Price" aside={<Tabs value={interval} set={setInterval} options={[["5m", "5 min"], ["15m", "15 min"], ["1h", "1 h"], ["4h", "4 h"], ["1d", "1 d"]]} />}><Load q={q}>{(d) => d.rows.length ? <><Candles rows={d.rows} /><p className="mt-2 text-[12.5px] text-faint">Prices from GeckoTerminal in US dollars. Hollow candles rose, filled candles fell.</p></> : <p className="py-10 text-center text-dim">There are no trades for this period.</p>}</Load></Card>;
}

function AlertForm({ mint, now }: { mint: string; now: number | null }) {
  const [metric, setMetric] = useState("price"), [above, setAbove] = useState("true"), [value, setValue] = useState(""), [done, setDone] = useState("");
  return (
    <Card title="Alert rule" aside={now == null ? undefined : `Price now ${price(now)}`}>
      <div className="grid grid-cols-2 gap-3">
        <Field label="When"><select className="field" value={metric} onChange={(e) => setMetric(e.target.value)}><option value="price">Price ($)</option><option value="market_cap">Market cap ($)</option><option value="liquidity">Liquidity ($)</option><option value="score">AI score</option></select></Field>
        <Field label="Is"><select className="field" value={above} onChange={(e) => setAbove(e.target.value)}><option value="true">above</option><option value="false">below</option></select></Field>
        <div className="col-span-2"><Field label="Value"><input className="field num" inputMode="decimal" value={value} onChange={(e) => setValue(e.target.value)} /></Field></div>
      </div>
      <div className="mt-3 flex items-center gap-3"><Button disabled={!(Number(value.replace(",", ".")) > 0)} run={async () => { await api("/rules", "POST", { mint, metric, above: above === "true", value: Number(value.replace(",", ".")) }); setValue(""); setDone("Saved. You get one message in Telegram when it happens."); }}>Create rule</Button><span role="status" className="text-[13px] text-dim">{done}</span></div>
    </Card>
  );
}

export default function TokenPage() {
  const { mint } = useParams<{ mint: string }>(), { has } = useMe(), q = useApi<Token>(`/token/${mint}`, ["scan"], 90), [text, setText] = useState("");
  return (
    <Load q={q}>{(t) => { const a = t.analysis, s = t.security, m = t.market, n = (k: string) => (typeof m[k] === "number" ? (m[k] as number) : null); return (
      <Page title={<Coin big symbol={t.symbol} name={t.name} mint={t.mint} />} aside={<div className="flex flex-wrap items-center gap-3"><Address kind="token" value={t.mint} />
        <Button small run={async () => { await api(`/watchlist/${t.mint}`, t.watched ? "DELETE" : "PUT"); q.reload(); }}>{t.watched ? "★ On watchlist" : "☆ Watch"}</Button></div>}>
        {s && s.blockers.length > 0 && <Notice tone="danger"><strong>Critical warning.</strong> {s.blockers.join(" ")} Automatic trading never buys this token.</Notice>}
        <Card><Stats>
          <Stat label="Price" value={price(m.price)} note={<Change x={n("change_1h")} />} /><Stat label="Market cap" value={usd(m.market_cap)} note={n("fdv") ? `fully diluted ${usd(n("fdv"))}` : undefined} />
          <Stat label="Liquidity" value={usd(m.liquidity)} /><Stat label="Volume 1 h" value={usd(n("volume_1h"))} note={`24 h ${usd(n("volume_24h"))}`} /><Stat label="Holders" value={count(m.holders)} /><Stat label="Pool age" value={age(t.pool_created_at)} note={t.launchpad ?? undefined} />
        </Stats></Card>
        <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_21rem]">
          <div className="min-w-0 space-y-5">
            <Chart mint={t.mint} />
            <Card title="AI analysis" aside={a ? `Computed ${ago(a.at)} · ${a.model}` : undefined}>
              {!a ? <p className="text-dim">There is not enough data for an analysis.</p> : <div className="space-y-5">
                <Stats><Stat label="AI score" value={`${a.score.toFixed(0)} / 100`} note={a.capped_by ? `capped: ${a.capped_by}` : undefined} /><Stat label="Confidence" value={share(a.confidence)} note="how complete the data is" />
                  {a.p_up != null && <><Stat label={`Rises at least 5% in ${a.horizon_min} min`} value={share(a.p_up)} /><Stat label={`Falls at least 5% in ${a.horizon_min} min`} value={share(a.p_down)} /></>}</Stats>
                {a.p_up == null && <p className="text-[13px] text-faint">Probabilities, scenarios and the full security report are part of Pro and Elite.</p>}
                <Bars rows={Object.entries(PARTS).map(([k, label]) => ({ label, value: a.parts[k] ?? null }))} />
                <div className="grid gap-5 md:grid-cols-2">
                  <div><h3 className="mb-1.5 font-medium">In favour</h3><ul className="space-y-1 text-dim">{a.signals.length ? a.signals.map((x) => <li key={x}>+ {x}</li>) : <li>Nothing stands out.</li>}</ul></div>
                  <div><h3 className="mb-1.5 font-medium">Against</h3><ul className="space-y-1 text-dim">{a.risks.length ? a.risks.map((x) => <li key={x}>− {x}</li>) : <li>Nothing measured. That is no all-clear.</li>}</ul></div>
                </div>
                {a.scenarios && <div><h3 className="mb-1.5 font-medium">Price range in {a.horizon_min} minutes</h3><p className="text-dim">Two out of three times between <b className="num text-text">{price(a.scenarios.down)}</b> and <b className="num text-text">{price(a.scenarios.up)}</b>, nine out of ten times between <b className="num text-text">{price(a.scenarios.strong_down)}</b> and <b className="num text-text">{price(a.scenarios.strong_up)}</b>, if the volatility stays as it is. Meme coins often move further. {a.volatility_measured ? "" : "The volatility is an estimate, because there are too few recorded prices."}</p></div>}
                <div>{text ? <p className="whitespace-pre-line">{text}</p> : <Button small run={async () => setText((await api<{ text: string }>(`/token/${t.mint}/explain`)).text)}>Explain in words</Button>}</div>
              </div>}
            </Card>
            <Card title="Security" aside={s ? <Risk risk={s.risk} level={s.level} /> : undefined}>
              {!s ? <p className="text-dim">There is no security check for this token yet.</p> : <>
                <ul className="divide-y divide-line/60">{s.checks.map((c) => <li key={c.id} className="grid grid-cols-[1.5rem_1fr] gap-x-2 py-2.5"><span className={SIGN[c.status][1]} title={SIGN[c.status][2]}><span aria-hidden>{SIGN[c.status][0]}</span><span className="sr-only">{SIGN[c.status][2]}</span></span><div><span className="font-medium">{c.label}</span><p className="text-dim">{c.detail}</p></div></li>)}</ul>
                <p className="mt-3 text-[13px] text-faint">{s.unknown > 0 && `${s.unknown} checks had no result. `}Checked {when(s.checked_at)}. No check can prove that a token is safe.{s.limited && " Starter shows the most important findings only."}</p></>}
            </Card>
          </div>
          <div className="min-w-0 space-y-5"><BuyPanel mint={t.mint} symbol={t.symbol} blockers={s?.blockers ?? []} />{has("custom_alerts") && <AlertForm mint={t.mint} now={m.price} />}
            <Card title="Data"><p className="text-dim">Market data from {t.sources.join(", ") || "unknown"}, last confirmed {ago(t.last_seen)}. Security data from the Solana blockchain.</p></Card></div>
        </div>
      </Page>); }}</Load>
  );
}
