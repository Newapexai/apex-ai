"use client";

import { Link2, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useId } from "react";
import { useI18n } from "@/i18n/client";
import { fill } from "@/i18n/config";
import { compare, useCompare, useMounted } from "@/lib/client/store";
import { toast } from "@/lib/client/toast";

const useOpen = () => {
  const router = useRouter();
  const { locale } = useI18n();
  return (slugs: string[]) => {
    compare.set(slugs);
    router.replace(`/${locale}/compare${slugs.length ? `?p=${slugs.join(",")}` : ""}`, { scroll: false });
  };
};

/** A shared link shows its own vehicles; opened without any, the page uses the list on this device. */
export function CompareFallback({ children }: { children: React.ReactNode }) {
  const mounted = useMounted();
  const slugs = useCompare();
  const router = useRouter();
  const { locale } = useI18n();
  const target = mounted && slugs.length ? `/${locale}/compare?p=${slugs.join(",")}` : "";
  useEffect(() => { if (target) router.replace(target); }, [target, router]);
  return !mounted || target ? <div aria-hidden className="h-96" /> : children;
}

export function RemoveVehicle({ slug, slugs, name }: { slug: string; slugs: string[]; name: string }) {
  const { t } = useI18n();
  const open = useOpen();
  return (
    <button type="button" onClick={() => open(slugs.filter((s) => s !== slug))} aria-label={fill(t.compare.remove, { name })} className="absolute top-2 right-2 grid size-9 place-items-center rounded-full bg-white/85 text-ink hover:bg-white">
      <X className="size-4" aria-hidden />
    </button>
  );
}

export function AddVehicle({ slugs, options }: { slugs: string[]; options: { group: string; items: { slug: string; name: string }[] }[] }) {
  const { t } = useI18n();
  const open = useOpen();
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="label">{t.compare.add}</label>
      <select id={id} className="field" value="" onChange={(event) => event.target.value && open([...slugs, event.target.value])}>
        <option value="">{t.compare.choose}</option>
        {options.map((o) => <optgroup key={o.group} label={o.group}>{o.items.filter((i) => !slugs.includes(i.slug)).map((i) => <option key={i.slug} value={i.slug}>{i.name}</option>)}</optgroup>)}
      </select>
    </div>
  );
}

export function ShareComparison() {
  const { t } = useI18n();
  return (
    <button type="button" className="btn btn-ghost" onClick={() => navigator.clipboard.writeText(window.location.href).then(() => toast({ text: t.compare.shared }), () => toast({ text: t.common.error, tone: "error" }))}>
      <Link2 className="size-4" aria-hidden />{t.compare.share}
    </button>
  );
}
