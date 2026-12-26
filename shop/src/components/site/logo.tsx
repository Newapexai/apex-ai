/** The shop's name with a tail light: the one red mark in the header. */
export function Logo({ name, className = "text-[2.1rem]" }: { name: string; className?: string }) {
  return (
    <span className={`font-display inline-flex items-baseline gap-[0.1em] leading-none font-extrabold tracking-tight ${className}`}>
      {name}
      <span aria-hidden className="h-[0.13em] w-[0.42em] rounded-[1px] bg-signal shadow-[0_0_14px_var(--color-signal)]" />
    </span>
  );
}
