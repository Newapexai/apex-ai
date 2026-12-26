"use client";

import { ChevronLeft, ChevronRight, Expand, Play, X } from "lucide-react";
import Image from "next/image";
import { useRef } from "react";
import { useI18n } from "@/i18n/client";
import { fill } from "@/i18n/config";

export type GalleryItem = { type: "image" | "video"; url: string; poster: string | null; alt: string; fit: "contain" | "cover" };

const youtubeId = (url: string) => /(?:youtu\.be\/|youtube(?:-nocookie)?\.com\/(?:watch\?v=|embed\/|shorts\/))([\w-]{11})/.exec(url)?.[1];

export function Gallery({ items, active, onChange, name }: { items: GalleryItem[]; active: number; onChange: (index: number) => void; name: string }) {
  const { t } = useI18n();
  const p = t.product;
  const zoom = useRef<HTMLDialogElement>(null);
  const item = items[active];
  if (!item) return <div className="studio aspect-square rounded-lg" />;
  const go = (step: number) => onChange((active + step + items.length) % items.length);
  const label = fill(p.photo, { n: active + 1, total: items.length });
  const arrow = "grid size-11 place-items-center rounded-full bg-white/85 text-ink transition-colors hover:bg-white focus-visible:outline-ink focus-visible:-outline-offset-4";
  const youtube = item.type === "video" ? youtubeId(item.url) : undefined;

  return (
    <section aria-label={p.gallery} onKeyDown={(event) => { if (items.length > 1 && event.target instanceof HTMLButtonElement && ["ArrowLeft", "ArrowRight"].includes(event.key)) go(event.key === "ArrowLeft" ? -1 : 1); }}>
      <div className={`relative aspect-square overflow-hidden rounded-lg ${item.type === "video" ? "bg-black" : "studio"}`}>
        {item.type === "video" ? (
          youtube ? (
            <iframe src={`https://www.youtube-nocookie.com/embed/${youtube}`} title={item.alt || name} allow="fullscreen; encrypted-media; picture-in-picture" allowFullScreen className="absolute inset-0 size-full" />
          ) : (
            <video key={item.url} src={item.url} poster={item.poster ?? undefined} controls muted playsInline preload="metadata" aria-label={item.alt || name} className="absolute inset-0 size-full object-contain" />
          )
        ) : (
          <Image key={item.url} src={item.url} alt={item.alt || name} fill priority={active === 0} sizes="(min-width: 1024px) 56vw, 100vw" quality={85}
            className={`animate-fade ${item.fit === "cover" ? "object-cover" : "object-contain p-[6%] mix-blend-multiply"}`} />
        )}
        {item.type === "image" && (
          <button type="button" aria-label={p.zoom} title={p.zoom} onClick={() => zoom.current?.showModal()} className={`${arrow} absolute top-3 right-3`}><Expand className="size-5" aria-hidden /></button>
        )}
        {items.length > 1 && (
          <div className="absolute right-3 bottom-3 flex items-center gap-2">
            {item.type === "image" && <span className="rounded-full bg-ink/80 px-3 py-1.5 text-sm tabular-nums" aria-hidden>{active + 1}/{items.length}</span>}
            <button type="button" aria-label={p.prev} onClick={() => go(-1)} className={`${arrow} ${item.type === "video" ? "mb-12" : ""}`}><ChevronLeft className="size-5" aria-hidden /></button>
            <button type="button" aria-label={p.next} onClick={() => go(1)} className={`${arrow} ${item.type === "video" ? "mb-12" : ""}`}><ChevronRight className="size-5" aria-hidden /></button>
          </div>
        )}
        <p className="sr-only" aria-live="polite">{label}</p>
      </div>
      {items.length > 1 && (
        <ul className="scrollbar-none mt-3 flex gap-2 overflow-x-auto p-0.5">
          {items.map((thumb, i) => (
            <li key={thumb.url} className="shrink-0">
              <button type="button" onClick={() => onChange(i)} aria-label={thumb.type === "video" ? p.playVideo : fill(p.photo, { n: i + 1, total: items.length })} aria-current={i === active ? "true" : undefined}
                className="studio relative block size-18 overflow-hidden rounded-md opacity-60 outline-offset-0 transition-opacity hover:opacity-100 aria-[current]:opacity-100 aria-[current]:ring-2 aria-[current]:ring-white lg:size-20">
                {(thumb.type === "image" || thumb.poster) && <Image src={thumb.type === "video" ? thumb.poster! : thumb.url} alt="" fill sizes="80px" className={thumb.type === "video" || thumb.fit === "cover" ? "object-cover" : "object-contain p-1 mix-blend-multiply"} />}
                {thumb.type === "video" && <span className="absolute inset-0 grid place-items-center bg-black/45"><Play className="size-6 fill-white text-white" aria-hidden /></span>}
              </button>
            </li>
          ))}
        </ul>
      )}
      <dialog ref={zoom} aria-label={label} onKeyDown={(event) => { if (event.key === "ArrowLeft") go(-1); if (event.key === "ArrowRight") go(1); }} className="m-0 h-dvh max-h-none w-screen max-w-none bg-white">
        {item.type === "image" && <Image src={item.url} alt={item.alt || name} fill sizes="100vw" quality={85} loading="lazy" className="object-contain p-4 sm:p-10" />}
        <div className="absolute top-3 right-3 flex gap-2">
          {items.length > 1 && (
            <>
              <button type="button" aria-label={p.prev} onClick={() => go(-1)} className={`${arrow} border border-black/20`}><ChevronLeft className="size-5" aria-hidden /></button>
              <button type="button" aria-label={p.next} onClick={() => go(1)} className={`${arrow} border border-black/20`}><ChevronRight className="size-5" aria-hidden /></button>
            </>
          )}
          <button type="button" aria-label={t.nav.close} onClick={() => zoom.current?.close()} className={`${arrow} bg-ink text-white hover:bg-steel`}><X className="size-5" aria-hidden /></button>
        </div>
      </dialog>
    </section>
  );
}
