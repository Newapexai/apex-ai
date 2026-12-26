import type { Metadata } from "next";
import { Disclosure } from "@/components/admin/disclosure";
import { Check, I18nFields, Num, Text } from "@/components/admin/fields";
import { ActionButton, AdminForm } from "@/components/admin/form";
import { ImageField } from "@/components/admin/image-field";
import { AdminHead, Panel, Tag } from "@/components/admin/layout";
import type { I18nText } from "@/i18n/config";
import { deleteFaq, saveAnnouncement, saveFaq, saveHome, savePage, savePromo } from "@/lib/actions/admin/content";
import { name, requireStaff } from "@/lib/admin";
import { formatDate } from "@/lib/format";
import { getSettings } from "@/lib/settings";
import type { Tables } from "@/lib/supabase/database.types";

export const metadata: Metadata = { title: "Website content" };
const formatting = "Start a line with ## for a heading or - for a list. Leave an empty line between paragraphs.";
const blank = (t: I18nText) => (t.ro === "-" ? null : t);

function FaqForm({ f }: { f?: Tables<"faq_items"> }) {
  return (
    <AdminForm action={saveFaq} submit={f ? "Save" : "Add question"} extra={f && <ActionButton action={deleteFaq.bind(null, f.id)} confirm="Delete this question?" className="btn btn-quiet text-signal">Delete</ActionButton>}>
      <input type="hidden" name="id" value={f?.id ?? ""} />
      <I18nFields label="Question" name="question" value={f?.question as I18nText} required />
      <I18nFields label="Answer" name="answer" value={f?.answer as I18nText} required multiline rows={5} />
      <div className="flex flex-wrap items-end gap-6"><Num label="Position" name="sort" step="1" defaultValue={f?.sort ?? 0} className="w-32" /><Check label="Visible" name="is_active" defaultChecked={f?.is_active ?? true} className="pb-2" /></div>
    </AdminForm>
  );
}

export default async function ContentPage() {
  const { db, isAdmin } = await requireStaff();
  const [{ home, promo, announcement }, { data: pages, error }, { data: faq }] = await Promise.all([getSettings(), db.from("content_pages").select("*").order("slug"), db.from("faq_items").select("*").order("sort")]);
  if (error) throw new Error(error.message);
  return (
    <>
      <AdminHead title="Website content" text="Texts exist in three languages. An empty Russian or English field shows the Romanian text." />
      {isAdmin && (
        <div className="grid gap-5">
          <Panel title="Top of the home page">
            <AdminForm action={saveHome}>
              <I18nFields label="Headline" name="title" value={home.title} required />
              <I18nFields label="Text below" name="subtitle" value={home.subtitle} required multiline rows={3} />
              <div className="grid gap-5 lg:grid-cols-2"><ImageField label="Photo" name="image_url" value={home.image_url} /><Text label="Button leads to" name="cta_href" required defaultValue={home.cta_href} /></div>
            </AdminForm>
          </Panel>
          <Panel title="Promotion" text="A band on the home page. Announce only what is true: a real price cut or a code that works.">
            <AdminForm action={savePromo}>
              <Check label="Show the promotion" name="is_active" defaultChecked={promo.is_active} />
              <I18nFields label="Title" name="title" value={blank(promo.title)} />
              <I18nFields label="Text" name="text" value={blank(promo.text)} multiline rows={3} />
              <div className="grid gap-5 sm:grid-cols-2"><Text label="Discount code to show" name="code" maxLength={32} defaultValue={promo.code} hint="Create it under Discounts first. Optional." /><Text label="Leads to" name="href" defaultValue={promo.href} /></div>
            </AdminForm>
          </Panel>
          <Panel title="Announcement" text="One line at the very top of every page.">
            <AdminForm action={saveAnnouncement}><Check label="Show the announcement" name="is_active" defaultChecked={announcement.is_active} /><I18nFields label="Text" name="text" value={blank(announcement.text)} /></AdminForm>
          </Panel>
        </div>
      )}
      <h2 className="mt-12 mb-4 text-3xl">Pages</h2>
      <div className="grid gap-3">
        {pages.map((p) => (
          <Disclosure key={p.slug} summary={<><span className="font-medium">{name(p.title)}</span><span className="ml-auto text-sm text-fog">Changed {formatDate(p.updated_at, "en")}</span></>}>
            <AdminForm action={savePage.bind(null, p.slug)}>
              <I18nFields label="Title" name="title" value={p.title as I18nText} required />
              <I18nFields label="Text" name="body" value={p.body as I18nText} required multiline rows={18} hint={formatting} />
            </AdminForm>
          </Disclosure>
        ))}
      </div>
      <h2 className="mt-12 mb-4 text-3xl">Questions and answers</h2>
      <div className="grid gap-3">
        {faq?.map((f) => <Disclosure key={f.id} summary={<><span className="font-medium">{name(f.question)}</span>{!f.is_active && <Tag>Hidden</Tag>}</>}><FaqForm f={f} /></Disclosure>)}
        <Disclosure summary={<span className="text-mist">New question</span>}><FaqForm key={faq?.length} /></Disclosure>
      </div>
    </>
  );
}
