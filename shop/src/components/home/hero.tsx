import Image from "next/image";
import Link from "next/link";

export function Hero({ title, subtitle, image, cta, ctaHref, secondary, secondaryHref }: {
  title: string; subtitle: string; image: string; cta: string; ctaHref: string; secondary: string; secondaryHref: string;
}) {
  return (
    <section className="relative isolate overflow-hidden border-b border-line">
      <div className="absolute inset-x-0 top-0 bottom-[36%] -z-10 lg:bottom-0 lg:left-[34%]">
        <Image src={image} alt="" fill priority sizes="(min-width: 1024px) 66vw, 100vw" quality={85} className="animate-ignite object-cover object-[50%_30%]" />
        <div className="absolute inset-0 bg-linear-to-t from-ink via-ink/25 via-35% to-transparent lg:hidden" />
        <div className="absolute inset-0 hidden bg-linear-to-r from-ink via-ink/20 via-45% to-transparent lg:block" />
        <div className="absolute inset-x-0 bottom-0 hidden h-1/3 bg-linear-to-t from-ink to-transparent lg:block" />
      </div>
      <div className="shell flex min-h-[calc(100svh-7rem)] flex-col justify-end pt-64 pb-12 lg:min-h-[min(46rem,calc(100svh-7rem))] lg:justify-center lg:py-20">
        <h1 className="animate-rise max-w-[9.5ch] text-[clamp(4rem,10.5vw,9rem)] leading-[0.84] font-extrabold">{title}</h1>
        <p className="animate-rise mt-6 max-w-md text-lg text-paper [animation-delay:120ms] lg:text-mist">{subtitle}</p>
        <div className="animate-rise mt-8 flex flex-wrap gap-3 [animation-delay:220ms]">
          <Link href={ctaHref} className="btn btn-primary min-h-13 px-7 text-base">{cta}</Link>
          <a href={secondaryHref} className="btn btn-ghost min-h-13 bg-ink/40 px-6 text-base backdrop-blur-sm">{secondary}</a>
        </div>
      </div>
    </section>
  );
}
