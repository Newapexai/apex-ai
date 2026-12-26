import { ChevronDown } from "lucide-react";

/** One entry of a list that opens into its form. */
export function Disclosure({ summary, children, open = false }: { summary: React.ReactNode; children: React.ReactNode; open?: boolean }) {
  return (
    <details open={open} className="group rounded-lg border border-line bg-coal">
      <summary className="flex min-h-14 cursor-pointer list-none items-center gap-4 px-5 py-3 [&::-webkit-details-marker]:hidden"><span className="flex min-w-0 flex-1 flex-wrap items-center gap-x-4 gap-y-1">{summary}</span><ChevronDown className="size-5 shrink-0 text-fog transition-transform group-open:rotate-180" aria-hidden /></summary>
      <div className="border-t border-line p-5">{children}</div>
    </details>
  );
}
