import { Star } from "lucide-react";

/** Decorative stars plus one readable label. */
export function Stars({ value, label, className = "size-4" }: { value: number; label: string; className?: string }) {
  return (
    <span role="img" aria-label={label} className="inline-flex gap-0.5">
      {[1, 2, 3, 4, 5].map((n) => (
        <span key={n} className="relative">
          <Star className={`${className} text-line-strong`} aria-hidden />
          <span className="absolute inset-y-0 left-0 overflow-hidden" style={{ width: `${Math.min(Math.max(value - n + 1, 0), 1) * 100}%` }}>
            <Star className={`${className} max-w-none fill-white text-white`} aria-hidden />
          </span>
        </span>
      ))}
    </span>
  );
}
