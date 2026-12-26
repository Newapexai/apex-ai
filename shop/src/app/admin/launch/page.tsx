import { Circle, CircleCheck, Hand } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { AdminHead } from "@/components/admin/layout";
import { requireStaff } from "@/lib/admin";
import { launchSteps } from "@/lib/launch";

export const metadata: Metadata = { title: "Opening checklist" };

export default async function LaunchPage() {
  await requireStaff();
  const { checked, byHand } = await launchSteps();
  const row = "flex gap-4 border-b border-line py-4";
  return (
    <div className="max-w-3xl">
      <AdminHead title="Opening checklist" text="What has to be true before the shop takes real orders." />
      <ul className="border-t border-line">
        {checked.map((s) => (
          <li key={s.title} className={row}>
            {s.done ? <CircleCheck className="mt-0.5 size-5 shrink-0 text-ok" aria-label="Done" /> : <Circle className="mt-0.5 size-5 shrink-0 text-warn" aria-label="To do" />}
            <div className="flex-1"><p className="font-medium">{s.title}</p><p className="text-sm text-mist">{s.text}</p></div>
            {s.href && !s.done && <Link href={s.href} className="link self-center text-sm">Open</Link>}
          </li>
        ))}
      </ul>
      <h2 className="mt-12 mb-3 text-3xl">Check yourself</h2>
      <p className="mb-4 text-mist">The site cannot verify these.</p>
      <ul className="border-t border-line">
        {byHand.map((s) => <li key={s.title} className={row}><Hand className="mt-0.5 size-5 shrink-0 text-mist" aria-hidden /><div className="flex-1"><p className="font-medium">{s.title}</p><p className="text-sm text-mist">{s.text}</p></div>{s.href && <Link href={s.href} className="link self-center text-sm">Open</Link>}</li>)}
      </ul>
    </div>
  );
}
