"use client";

import Link from "next/link";
import { useMe } from "@/components/session";
import { Card, Change, CoinLink, Load, Page, Stat, Stats, Table } from "@/components/ui";
import { price, share, when } from "@/lib/format";
import { useApi } from "@/lib/live";
import type { Prediction } from "@/lib/types";

interface Data { rows: Prediction[]; track: { resolved: number; up_share: number | null; brier_up: number | null; buckets: { from: number; to: number; count: number; up: number; down: number; median_change: number | null }[] }; model: { name: string; metrics: Record<string, number> | null } }
const RESULT: Record<string, string> = { up: "Rose", down: "Fell", flat: "Little change", gone: "Market gone", unknown: "Not measured" };

export default function Predictions() {
  const { has } = useMe(), q = useApi<Data>(has("advanced_analysis") ? "/predictions" : null, ["scan"], 120);
  return (
    <Page title="Prediction History" lead="Every prediction is stored when it is made and measured 60 minutes later. The database refuses changes, and each entry carries a hash of the one before.">
      {!has("advanced_analysis") ? <Card><p className="text-dim">The prediction history is part of Pro and Elite. <Link className="text-accent underline" href="/subscription">Compare plans</Link></p></Card> : <Load q={q}>{(d) => <>
        <Card title="How often were they right?" aside="Last 30 days"><div className="space-y-5">
          <Stats><Stat label="Measured predictions" value={d.track.resolved} /><Stat label="Rose at least 5%, all scores" value={share(d.track.up_share)} note="the rate to beat" /><Stat label="Brier score" value={d.track.brier_up?.toFixed(3) ?? "–"} note="0 is perfect" /><Stat label="Model" value={d.model.name} note={d.model.metrics ? "trained and tested on later data" : "fixed formula until enough data exists"} /></Stats>
          {d.track.resolved > 0 ? <Table min={480} head={["AI score", "Predictions", "Rose at least 5%", "Fell at least 5%", "Median change"]}>{d.track.buckets.map((b) => <tr key={b.from}><td className="num">{b.from} to {b.to}</td><td>{b.count}</td><td>{b.count ? share(b.up / b.count) : "–"}</td><td>{b.count ? share(b.down / b.count) : "–"}</td><td><Change x={b.median_change == null ? null : b.median_change * 100} /></td></tr>)}</Table> : <p className="text-dim">No prediction has been measured yet. The first results appear about an hour after the scanner started.</p>}
          {d.track.resolved > 0 && d.track.resolved < 300 && <p className="text-[13px] text-faint">Fewer than 300 predictions say little. Differences can be chance.</p>}</div></Card>
        <Card title="Latest predictions">{d.rows.length ? <Table min={860} head={["Token", "Score", "Rises", "Falls", "Price then", "Result", "Change", "Made", "Hash"]}>{d.rows.map((p) => <tr key={p.id}><td><CoinLink symbol={p.symbol} mint={p.mint} /></td><td className="num">{p.score.toFixed(0)}</td><td className="num">{share(p.p_up)}</td><td className="num">{share(p.p_down)}</td><td className="num">{price(p.price)}</td><td>{p.result ? RESULT[p.result] ?? p.result : `due ${when(p.due_at)}`}</td><td><Change x={p.change == null ? null : p.change * 100} /></td><td className="whitespace-nowrap">{when(p.created_at)}</td><td className="font-mono text-[12.5px] text-faint" title={p.hash}>{p.hash.slice(0, 8)}</td></tr>)}</Table> : <p className="text-dim">No predictions yet.</p>}</Card>
      </>}</Load>}
    </Page>
  );
}
