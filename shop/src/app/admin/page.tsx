import type { Metadata } from "next";
import Link from "next/link";
import { BarList, type Point, RevenueChart } from "@/components/admin/charts";
import { AdminHead, FilterLinks, Panel } from "@/components/admin/layout";
import { OrderTag } from "@/components/admin/tags";
import { en, name, requireStaff } from "@/lib/admin";
import { formatMdl } from "@/lib/format";
import { launchSteps } from "@/lib/launch";
import type { Enums } from "@/lib/supabase/database.types";

export const metadata: Metadata = { title: "Overview" };

type Overview = {
  revenue: number; paid: number; orders: number; units: number; cancelled: number; days: { day: string; revenue: number; orders: number }[];
  by_kind: { kind: Enums<"product_kind"> | null; revenue: number }[]; by_payment: { method: Enums<"payment_method">; orders: number }[];
  top_products: { product_id: string | null; name: unknown; units: number; revenue: number }[];
};
const ranges = [["7", "7 days"], ["30", "30 days"], ["90", "90 days"], ["365", "12 months"]] as const;
const DAY = 86_400_000;
const isoDay = (date: Date) => new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Chisinau" }).format(date);
const dayText = (day: string, options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", ...options }).format(new Date(`${day}T00:00:00Z`));

function toPoints(days: Overview["days"], monthly: boolean): Point[] {
  if (!monthly) return days.map((d) => ({ label: dayText(d.day, { day: "numeric", month: "short" }), long: dayText(d.day, { weekday: "short", day: "numeric", month: "long" }), revenue: Number(d.revenue), orders: d.orders }));
  const months = new Map<string, Point>();
  for (const d of days) {
    const key = d.day.slice(0, 7);
    const point = months.get(key) ?? { label: dayText(d.day, { month: "short" }), long: dayText(d.day, { month: "long", year: "numeric" }), revenue: 0, orders: 0 };
    point.revenue += Number(d.revenue);
    point.orders += d.orders;
    months.set(key, point);
  }
  return [...months.values()];
}

export default async function OverviewPage({ searchParams }: PageProps<"/admin">) {
  const { db } = await requireStaff();
  const query = await searchParams;
  const range = ranges.find(([days]) => days === query.days)?.[0] ?? "30";
  const demo = query.demo === "1";
  const days = Number(range);
  const now = new Date();
  const from = new Date(now.getTime() - (days - 1) * DAY);
  const call = (start: Date, end: Date) => db.rpc("sales_overview", { p_from: isoDay(start), p_to: isoDay(end), p_include_demo: demo });
  const [current, before, latest, stock, launch] = await Promise.all([
    call(from, now),
    call(new Date(from.getTime() - days * DAY), new Date(from.getTime() - DAY)),
    db.from("orders").select("id, number, full_name, total, status, is_demo, created_at").order("created_at", { ascending: false }).limit(6),
    db.from("product_variants").select("id, stock, low_stock_threshold, title, products!inner (id, name, status)").eq("is_active", true).eq("products.status", "active").order("stock").limit(200),
    launchSteps(),
  ]);
  if (current.error || before.error) throw new Error((current.error ?? before.error)!.message);
  const now_ = current.data as unknown as Overview;
  const past = before.data as unknown as Overview;
  const low = (stock.data ?? []).filter((v) => v.stock <= v.low_stock_threshold);
  const money = (n: number) => formatMdl(Math.round(Number(n)), "en");
  const average = (o: Overview) => (o.orders ? Number(o.revenue) / o.orders : 0);
  const delta = (a: number, b: number) => (b > 0 ? `${a >= b ? "+" : "−"}${Math.abs(Math.round((a / b - 1) * 100))}% vs previous ${days === 365 ? "12 months" : `${days} days`}` : "Nothing in the period before");
  const tiles = [
    { label: "Revenue", value: money(now_.revenue), note: delta(Number(now_.revenue), Number(past.revenue)) },
    { label: "Already paid", value: money(now_.paid), note: "Part of the revenue above" },
    { label: "Orders", value: String(now_.orders), note: delta(now_.orders, past.orders) },
    { label: "Average order", value: money(average(now_)), note: delta(average(now_), average(past)) },
    { label: "Items sold", value: String(now_.units), note: `${now_.cancelled} orders cancelled or returned` },
  ];
  const open = launch.checked.filter((s) => !s.done).length;
  return (
    <>
      <AdminHead title="Overview" />
      {open > 0 && <p className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-warn/50 px-5 py-3"><span>{open} steps left before the shop can take real orders.</span><Link href="/admin/launch" className="link">Open the checklist</Link></p>}
      <div className="mb-5 flex flex-wrap items-center gap-x-6 gap-y-2">
        <FilterLinks label="Period" base="/admin" param="days" current={range} options={ranges.map(([value, label]) => ({ value, label }))} keep={{ demo: demo ? "1" : undefined }} />
        <FilterLinks label="Orders counted" base="/admin" param="demo" current={demo ? "1" : ""} options={[{ value: "", label: "Real orders" }, { value: "1", label: "With sample orders" }]} keep={{ days: range }} />
      </div>
      <dl className="grid gap-px overflow-hidden rounded-lg border border-line bg-line sm:grid-cols-2 xl:grid-cols-5">
        {tiles.map((t) => <div key={t.label} className="bg-coal p-5"><dt className="text-sm text-mist">{t.label}</dt><dd className="mt-1 text-[1.65rem] leading-tight font-semibold">{t.value}</dd><dd className="mt-1 text-sm text-fog">{t.note}</dd></div>)}
      </dl>
      <div className="mt-5 grid gap-5 xl:grid-cols-3">
        <Panel title="Revenue" text={`Order totals in MDL ${days === 365 ? "per month" : "per day"}, without cancelled and returned orders.`} className="xl:col-span-2">
          {now_.orders ? <RevenueChart points={toPoints(now_.days, days === 365)} unit={days === 365 ? "month" : "day"} /> : <p className="py-10 text-mist">No {demo ? "" : "real "}orders in this period.{!demo && " Orders with sample products are counted only when you switch them on above."}</p>}
        </Panel>
        <Panel title="By category" text="Value of the items sold.">
          {now_.by_kind.length ? <BarList rows={now_.by_kind.map((k) => ({ label: k.kind ? en.kindsPlural[k.kind] : "Deleted products", value: Number(k.revenue) }))} /> : <p className="text-mist">Nothing sold yet.</p>}
        </Panel>
        <Panel title="Best-selling products" className="xl:col-span-2">
          {now_.top_products.length ? <BarList rows={now_.top_products.map((p) => ({ label: name(p.name), value: Number(p.revenue), note: `${p.units} sold` }))} /> : <p className="text-mist">Nothing sold yet.</p>}
        </Panel>
        <Panel title="How customers pay" text="Number of orders.">
          {now_.by_payment.length ? <BarList format="" rows={now_.by_payment.map((p) => ({ label: en.checkout.methods[p.method], value: p.orders }))} /> : <p className="text-mist">No orders yet.</p>}
        </Panel>
        <Panel title="Latest orders" className="xl:col-span-2">
          <ul className="divide-y divide-line">
            {latest.data?.map((o) => <li key={o.id}><Link href={`/admin/orders/${o.id}`} className="flex flex-wrap items-center gap-x-4 gap-y-1 py-3 underline-offset-4 hover:underline"><span className="font-medium">{o.number}</span><span className="mr-auto text-mist">{o.full_name}{o.is_demo && ", sample"}</span><OrderTag status={o.status} /><span className="min-w-24 text-right tabular-nums">{money(o.total)}</span></Link></li>)}
          </ul>
          {!latest.data?.length && <p className="text-mist">No orders yet.</p>}
        </Panel>
        <Panel title="Running low">
          {low.length ? <ul className="divide-y divide-line">{low.slice(0, 8).map((v) => <li key={v.id} className="flex justify-between gap-4 py-2.5"><Link href={`/admin/inventory?q=${encodeURIComponent(name(v.products.name))}`} className="min-w-0 truncate underline-offset-4 hover:underline">{name(v.products.name)}{v.title && `, ${name(v.title)}`}</Link><span className={`shrink-0 tabular-nums ${v.stock === 0 ? "text-signal" : "text-warn"}`}>{v.stock === 0 ? "Sold out" : `${v.stock} left`}</span></li>)}</ul> : <p className="text-mist">Every product has enough stock.</p>}
        </Panel>
      </div>
    </>
  );
}
