"use client";

import Link from "next/link";
import { useState } from "react";
import { useMe } from "@/components/session";
import { Button, Card, NumberField, Page, Toggle } from "@/components/ui";
import { api, message } from "@/lib/api";

export default function Settings() {
  const { me, reload } = useMe(), [score, setScore] = useState<number | null>(me.prefs.min_alert_score ?? 75), [error, setError] = useState("");
  const save = async (body: unknown) => { setError(""); try { await api("/prefs", "PUT", body); reload(); } catch (e) { setError(message(e)); } };
  return (
    <Page title="Account Settings">
      <Card title="Notifications in Telegram">
        <div className="max-w-xl divide-y divide-line/60">{me.notify_kinds.map((k) => <Toggle key={k.id} label={<>{k.label}{k.always && <span className="ml-2 text-[12.5px] text-faint">always on</span>}</>} disabled={k.always} on={k.always || me.prefs.notify?.[k.id] !== false} set={(on) => save({ notify: { ...me.prefs.notify, [k.id]: on } })} />)}</div>
        <div className="mt-4 flex max-w-xs items-end gap-3"><div className="flex-1"><NumberField label="Report opportunities from an AI score of" value={score} set={setScore} /></div><Button run={() => save({ min_alert_score: score })}>Save</Button></div>
        {error && <p role="alert" className="mt-2 text-down">{error}</p>}
      </Card>
      <Card title="Account"><p>Signed in as <b>{me.name}</b>{me.username && <span className="text-dim"> (@{me.username})</span>} through Telegram.</p>
        <p className="mt-1 text-dim">Trading rules are under <Link className="text-accent underline" href="/autotrade">Auto Trading</Link>, wallets and the authorisation under <Link className="text-accent underline" href="/wallet">Wallets</Link>.</p>
        <div className="mt-4 flex flex-wrap gap-3"><Button run={async () => { await api("/logout", "POST", { everywhere: false }); location.assign("/login"); }}>Sign out</Button><Button run={async () => { await api("/logout", "POST", { everywhere: true }); location.assign("/login"); }}>Sign out on all devices</Button></div></Card>
    </Page>
  );
}
