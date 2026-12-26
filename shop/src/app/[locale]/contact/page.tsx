import type { Metadata } from "next";
import { ContactForm } from "@/components/site/contact-form";
import { PageHead } from "@/components/ui/page-head";
import { ResetOnLeave } from "@/components/ui/reset-on-leave";
import { getDictionary } from "@/i18n";
import { type Locale, pick } from "@/i18n/config";
import { pageMeta } from "@/lib/seo";
import { getSettings } from "@/lib/settings";

export async function generateMetadata({ params }: PageProps<"/[locale]/contact">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  const t = getDictionary(locale).contact;
  return pageMeta(locale, "/contact", { title: t.title, description: t.text });
}

export default async function ContactPage({ params }: PageProps<"/[locale]/contact">) {
  const locale = (await params).locale as Locale;
  const c = getDictionary(locale).contact;
  const { store } = await getSettings();
  const hours = pick(store.hours, locale);
  const rows = ([
    store.phone && [c.phoneLabel, <a key="p" className="link" href={`tel:${store.phone.replace(/[^\d+]/g, "")}`}>{store.phone}</a>],
    store.email && [c.email, <a key="e" className="link" href={`mailto:${store.email}`}>{store.email}</a>],
    store.address && [c.addressLabel, store.address],
    hours && [c.hoursLabel, hours],
  ] as ([string, React.ReactNode] | "")[]).filter((row) => row !== "");
  return (
    <div className="shell">
      <PageHead title={c.title} text={c.text} />
      <div className="grid gap-12 border-t border-line pt-8 lg:grid-cols-[minmax(0,1fr)_24rem] lg:gap-16">
        <ResetOnLeave><ContactForm /></ResetOnLeave>
        <aside>
          {rows.length ? <dl className="space-y-5">{rows.map(([label, value]) => <div key={label}><dt className="text-sm text-fog">{label}</dt><dd className="mt-1 text-lg">{value}</dd></div>)}</dl> : <p className="text-mist">{c.missing}</p>}
          {store.map_url && <a href={store.map_url} target="_blank" rel="noopener" className="btn btn-ghost mt-6">{c.map}</a>}
        </aside>
      </div>
    </div>
  );
}
