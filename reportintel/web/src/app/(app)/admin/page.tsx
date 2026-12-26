"use client";

import QRCode from "qrcode";
import { useState } from "react";
import { Customers, Keys, Logs, Payments, Plans, Promos, System } from "@/components/admin";
import { useMe } from "@/components/session";
import { Button, Card, Field, Load, Page, Tabs } from "@/components/ui";
import { api } from "@/lib/api";
import { useApi } from "@/lib/live";

function SecondFactor() {
  const { reload } = useMe(), q = useApi<{ set_up: boolean }>("/admin/totp"), [code, setCode] = useState(""), [qr, setQr] = useState<{ image: string; secret: string } | null>(null);
  return (
    <Page title="Administration" lead="The administration needs a code from an authenticator app in addition to Telegram.">
      <Load q={q}>{(d) => <Card title={d.set_up || qr ? "Enter the code" : "Set up the second factor"}>
        {!d.set_up && !qr && <Button tone="primary" run={async () => { const { uri } = await api<{ uri: string }>("/admin/totp/setup", "POST"); setQr({ image: await QRCode.toDataURL(uri, { margin: 1, width: 220 }), secret: new URL(uri).searchParams.get("secret") ?? "" }); }}>Show QR code</Button>}
        {qr && <div className="mb-4 space-y-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={qr.image} alt="QR code for the authenticator app" width={220} height={220} className="rounded" /><p className="text-[13px] text-dim">It is shown only once. Without a camera, enter this secret: <code className="font-mono break-all text-text">{qr.secret}</code></p></div>}
        {(d.set_up || qr) && <form className="flex items-end gap-3" onSubmit={(e) => e.preventDefault()}><Field label="Six digits"><input className="field num w-36" inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} /></Field><Button type="submit" tone="primary" disabled={code.length !== 6} run={async () => { await api("/admin/totp/verify", "POST", { code }); reload(); }}>Confirm</Button></form>}
      </Card>}</Load>
    </Page>
  );
}

const TABS = [["system", "System"], ["customers", "Customers"], ["keys", "Keys"], ["promos", "Promo codes"], ["plans", "Plans"], ["payments", "Payments"], ["logs", "Logs"]] as [string, string][];

export default function Admin() {
  const { me } = useMe(), [tab, setTab] = useState("system");
  if (!me.admin) return <Page title="Not available"><p className="text-dim">This page is for the operator.</p></Page>;
  if (!me.admin_verified) return <SecondFactor />;
  const View = { system: System, customers: Customers, keys: Keys, promos: Promos, plans: Plans, payments: Payments, logs: Logs }[tab] ?? System;
  return <Page title="Administration" aside={<Tabs value={tab} set={setTab} options={TABS} />}><View /></Page>;
}
