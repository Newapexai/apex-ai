import { ArrowRight } from "lucide-react";
import Link from "next/link";

export function Section({ title, link, note, children, className = "" }: { title: string; link?: { href: string; label: string }; note?: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={`shell pt-20 lg:pt-28 ${className}`}>
      <div className="mb-7 flex flex-wrap items-end justify-between gap-x-8 gap-y-3 lg:mb-9">
        <div>
          <h2 className="text-[clamp(2.25rem,4.5vw,3.5rem)]">{title}</h2>
          {note && <p className="mt-2 max-w-prose text-mist">{note}</p>}
        </div>
        {link && (
          <Link href={link.href} className="group inline-flex min-h-11 items-center gap-2 text-[0.9375rem] font-medium text-mist transition-colors hover:text-white">
            {link.label}<span className="sr-only">: {title}</span>
            <ArrowRight className="size-4 transition-transform group-hover:translate-x-1" aria-hidden />
          </Link>
        )}
      </div>
      {children}
    </section>
  );
}
