"use client";

import { useEffect, useRef, useState } from "react";
import { Mark } from "@/components/shell";
import { Notice } from "@/components/ui";
import { api, message } from "@/lib/api";

export default function Login() {
  const [state, setState] = useState<"start" | "busy" | "none">("start"), [error, setError] = useState(""), done = useRef(false);
  useEffect(() => {
    if (done.current) return;
    done.current = true;
    const token = location.hash.slice(1);
    history.replaceState(null, "", "/login");             // the one-time token leaves the address bar and the history
    if (!token) return setState("none");
    setState("busy");
    api<{ path: string }>("/login", "POST", { token }).then((r) => location.replace(r.path.startsWith("/") && !r.path.startsWith("//") ? r.path : "/")).catch((e) => { setError(message(e)); setState("none"); });
  }, []);
  return (
    <main className="mx-auto grid min-h-dvh max-w-md content-center gap-5 p-6"><Mark />
      <h1>Sign in with Telegram</h1>
      {state !== "none" ? <p className="text-dim" aria-busy="true">Signing you in…</p> : <>
        {error && <Notice tone="warn">{error}</Notice>}
        <p className="text-dim">Your Telegram account is your ReportIntel account. There is no password.</p>
        <ol className="list-decimal space-y-1.5 pl-5"><li>Open the ReportIntel bot in Telegram.</li><li>Send <code className="rounded bg-raised px-1.5 py-0.5 font-mono text-[13px]">/dashboard</code></li><li>Press the button in the answer. The link works once and for five minutes.</li></ol>
        <p className="text-[13px] text-faint">Never pass this link on. Whoever opens it is signed in as you.</p></>}
    </main>
  );
}
