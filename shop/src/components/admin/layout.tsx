import Link from "next/link";

export function AdminHead({ title, text, back, children }: { title: string; text?: string; back?: { href: string; label: string }; children?: React.ReactNode }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div>
        {back && <Link href={back.href} className="mb-2 inline-block text-sm text-mist underline-offset-4 hover:underline">{back.label}</Link>}
        <h1 className="text-[2.75rem] font-extrabold">{title}</h1>
        {text && <p className="mt-2 max-w-prose text-mist">{text}</p>}
      </div>
      {children && <div className="flex flex-wrap gap-3">{children}</div>}
    </header>
  );
}

export function Panel({ title, text, children, className = "", id }: { title?: string; text?: React.ReactNode; children: React.ReactNode; className?: string; id?: string }) {
  return (
    <section id={id} className={`min-w-0 rounded-lg border border-line bg-coal p-5 sm:p-6 ${className}`}>
      {title && <h2 className="text-2xl">{title}</h2>}
      {text && <p className="mt-1 max-w-prose text-sm text-mist">{text}</p>}
      <div className={title || text ? "mt-5" : ""}>{children}</div>
    </section>
  );
}

export function Table({ label, head, children, empty }: { label: string; head: (string | { label: string; right?: boolean })[]; children: React.ReactNode; empty?: string }) {
  const none = Array.isArray(children) && children.length === 0;
  if (none && empty) return <p className="border-t border-line py-8 text-mist">{empty}</p>;
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-coal" role="region" aria-label={label} tabIndex={0}>
      <table className="w-full border-collapse text-[0.9375rem] [&_td]:px-4 [&_td]:py-3 [&_td]:align-middle [&_tbody_tr]:border-t [&_tbody_tr]:border-line">
        <thead><tr>{head.map((h) => { const { label: text, right } = typeof h === "string" ? { label: h, right: false } : h; return <th key={text} scope="col" className={`px-4 py-3 text-sm font-normal whitespace-nowrap text-fog ${right ? "text-right" : "text-left"}`}>{text}</th>; })}</tr></thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

/** Links that act as a filter and keep the other parameters. */
export function FilterLinks({ label, base, param, current, options, keep = {} }: { label: string; base: string; param: string; current: string; options: { value: string; label: string; count?: number }[]; keep?: Record<string, string | undefined> }) {
  return (
    <nav aria-label={label} className="scrollbar-none -mx-1 flex gap-1 overflow-x-auto px-1 py-1">
      {options.map((o) => {
        const query = new URLSearchParams(Object.entries({ ...keep, [param]: o.value }).filter((e): e is [string, string] => Boolean(e[1])));
        return (
          <Link key={o.value} href={`${base}${query.size ? `?${query}` : ""}`} aria-current={o.value === current ? "page" : undefined}
            className="inline-flex min-h-10 shrink-0 items-center gap-2 rounded-md px-3 text-sm text-mist hover:bg-white/8 hover:text-white aria-[current=page]:bg-white aria-[current=page]:text-ink">
            {o.label}{o.count !== undefined && <span className="tabular-nums opacity-70">{o.count}</span>}
          </Link>
        );
      })}
    </nav>
  );
}

export function SearchBox({ label, value, keep = {} }: { label: string; value: string; keep?: Record<string, string | undefined> }) {
  return (
    <form role="search" className="flex w-full max-w-sm gap-2">
      {Object.entries(keep).map(([k, v]) => v && <input key={k} type="hidden" name={k} value={v} />)}
      <input name="q" type="search" defaultValue={value} aria-label={label} placeholder={label} className="field" />
      <button type="submit" className="btn btn-ghost">Search</button>
    </form>
  );
}

const tones = { neutral: "bg-steel text-paper", good: "bg-ok/15 text-ok", wait: "bg-warn/15 text-warn", bad: "bg-signal/15 text-signal" };
export type Tone = keyof typeof tones;
export const Tag = ({ tone = "neutral", children }: { tone?: Tone; children: React.ReactNode }) => <span className={`inline-block rounded-sm px-2 py-1 text-xs leading-none font-medium whitespace-nowrap ${tones[tone]}`}>{children}</span>;
