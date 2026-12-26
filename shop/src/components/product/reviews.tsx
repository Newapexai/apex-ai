import { BadgeCheck } from "lucide-react";
import Link from "next/link";
import { Stars } from "@/components/ui/stars";
import { getDictionary } from "@/i18n";
import { fill, type Locale, plural } from "@/i18n/config";
import { getReviews } from "@/lib/catalog/queries";
import type { Product } from "@/lib/catalog/types";
import { formatDate, formatNumber } from "@/lib/format";

export async function Reviews({ product, locale }: { product: Product; locale: Locale }) {
  const t = getDictionary(locale);
  const r = t.reviews;
  const reviews = await getReviews(product.id);
  if (!reviews.length || product.rating === null) {
    return (
      <div className="max-w-prose border-t border-line pt-6">
        <h3 className="text-3xl">{r.none}</h3>
        <p className="mt-3 text-mist">{r.noneText}</p>
        <Link href={`/${locale}/account`} className="btn btn-ghost mt-5">{t.nav.account}</Link>
      </div>
    );
  }
  return (
    <div className="grid gap-10 lg:grid-cols-[16rem_1fr] lg:gap-16">
      <div>
        <p className="num text-[6rem] font-extrabold">{formatNumber(product.rating, locale, 1)}</p>
        <Stars value={product.rating} label={fill(r.average, { n: formatNumber(product.rating, locale, 1) })} className="size-6" />
        <p className="mt-2 text-mist">{plural(r.count, product.ratingCount, locale)}</p>
      </div>
      <ul>
        {reviews.map((review) => (
          <li key={review.id} className="border-t border-line py-6 first:pt-0 lg:first:border-t-0">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-mist">
              <Stars value={review.rating} label={fill(r.average, { n: review.rating })} />
              <span className="font-medium text-white">{review.author || r.customer}</span>
              <span className="inline-flex items-center gap-1"><BadgeCheck className="size-4" aria-hidden />{r.verified}</span>
              <time dateTime={review.createdAt}>{formatDate(review.createdAt, locale)}</time>
            </div>
            {review.title && <h3 className="mt-3 text-2xl">{review.title}</h3>}
            <p className="mt-2 max-w-prose whitespace-pre-line">{review.body}</p>
            {review.reply && <div className="mt-4 max-w-prose rounded-md bg-slate p-4 text-[0.9375rem]"><p className="font-semibold">{r.reply}</p><p className="mt-1 whitespace-pre-line text-mist">{review.reply}</p></div>}
          </li>
        ))}
      </ul>
    </div>
  );
}
