import type { Metadata } from "next";
import { ActionButton } from "@/components/admin/form";
import { AdminHead, FilterLinks } from "@/components/admin/layout";
import { deleteMessage, handleMessage } from "@/lib/actions/admin/shop";
import { requireStaff } from "@/lib/admin";
import { formatDateTime } from "@/lib/format";

export const metadata: Metadata = { title: "Messages" };

export default async function MessagesPage({ searchParams }: PageProps<"/admin/messages">) {
  const { db } = await requireStaff();
  const done = (await searchParams).show === "done";
  const { data, error } = await db.from("contact_messages").select("*").eq("is_handled", done).order("created_at", { ascending: false }).limit(100);
  if (error) throw new Error(error.message);
  return (
    <>
      <AdminHead title="Messages" text="From the contact page." />
      <div className="mb-6"><FilterLinks label="Messages" base="/admin/messages" param="show" current={done ? "done" : ""} options={[{ value: "", label: "To answer" }, { value: "done", label: "Answered" }]} /></div>
      {data.length ? (
        <ul className="grid gap-4">
          {data.map((m) => (
            <li key={m.id} className="rounded-lg border border-line bg-coal p-5">
              <p className="flex flex-wrap items-baseline gap-x-4"><span className="font-medium">{m.name}</span><a className="link text-mist" href={`mailto:${m.email}`}>{m.email}</a>{m.phone && <a className="link text-mist" href={`tel:${m.phone.replace(/[^\d+]/g, "")}`}>{m.phone}</a>}<span className="ml-auto text-sm text-fog">{formatDateTime(m.created_at, "en")}</span></p>
              <p className="mt-3 max-w-prose whitespace-pre-line">{m.message}</p>
              <div className="mt-4 flex flex-wrap gap-3"><ActionButton action={handleMessage.bind(null, m.id, !done)}>{done ? "Move back" : "Mark as answered"}</ActionButton><ActionButton action={deleteMessage.bind(null, m.id)} confirm="Delete this message for good?" className="btn btn-quiet text-signal">Delete</ActionButton></div>
            </li>
          ))}
        </ul>
      ) : <p className="border-t border-line py-8 text-mist">{done ? "None yet." : "Every message is answered."}</p>}
    </>
  );
}
