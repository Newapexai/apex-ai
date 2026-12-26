import Link from "next/link";
import { locale as getLocale } from "next/root-params";
import { getDictionary } from "@/i18n";
import { type Locale, pick } from "@/i18n/config";
import { getSettings } from "@/lib/settings";
import { menu } from "./links";
import { Logo } from "./logo";
import { CurrencySwitch, LanguageSwitch } from "./preferences";

export async function Footer() {
  const locale = (await getLocale()) as Locale;
  const t = getDictionary(locale);
  const { store } = await getSettings();
  const f = t.footer;
  const columns = [
    { title: f.shop, links: [...menu.map((item) => ({ href: item.href, label: t.nav[item.key] })), { href: "/shop?sale=1", label: t.nav.offers }] },
    {
      title: f.help,
      links: [
        { href: "/track", label: f.track }, { href: "/shipping", label: f.shipping }, { href: "/returns", label: f.returns },
        { href: "/warranty", label: f.warranty }, { href: "/faq", label: f.faq },
      ],
    },
    {
      title: f.company,
      links: [{ href: "/about", label: f.about }, { href: "/contact", label: f.contact }, { href: "/terms", label: f.terms }, { href: "/privacy", label: f.privacy }],
    },
  ];
  const social = [["Facebook", store.facebook], ["Instagram", store.instagram], ["Telegram", store.telegram]].filter(([, url]) => url);
  return (
    <footer className="mt-24 border-t border-line bg-coal">
      <div className="shell grid gap-10 py-14 sm:grid-cols-3 lg:grid-cols-[1.4fr_1fr_1fr_1fr]">
        <div className="space-y-4 text-[0.9375rem] text-mist sm:col-span-3 lg:col-span-1">
          <Logo name={store.name} className="text-4xl text-white" />
          <address className="space-y-1 not-italic">
            {store.phone && <p><a className="link" href={`tel:${store.phone.replace(/[^\d+]/g, "")}`}>{store.phone}</a></p>}
            {store.email && <p><a className="link" href={`mailto:${store.email}`}>{store.email}</a></p>}
            {store.address && <p>{store.address}</p>}
            {pick(store.hours, locale) && <p>{pick(store.hours, locale)}</p>}
          </address>
          {social.length > 0 && <p className="flex gap-4">{social.map(([name, url]) => <a key={name} className="link" href={url} rel="noopener" target="_blank">{name}</a>)}</p>}
          <p className="max-w-xs text-sm text-fog">{f.payments}</p>
        </div>
        {columns.map((column) => (
          <nav key={column.title} aria-label={column.title}>
            <h2 className="text-xl">{column.title}</h2>
            <ul className="mt-3">
              {column.links.map((link) => (
                <li key={link.href}><Link href={`/${locale}${link.href}`} className="inline-flex min-h-9 items-center text-[0.9375rem] text-mist transition-colors hover:text-white">{link.label}</Link></li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="border-t border-line">
        <div className="shell flex flex-wrap items-center justify-between gap-x-8 gap-y-2 py-4 text-sm text-fog">
          <p>© {store.legal_name || store.name}. {f.rights}{store.idno && ` ${f.idno} ${store.idno}`}</p>
          <div className="-ml-2 flex gap-4"><LanguageSwitch /><CurrencySwitch /></div>
        </div>
      </div>
    </footer>
  );
}
