"use client";

import { useState } from "react";
import { TokenList } from "@/components/tokens";
import { Page, Tabs } from "@/components/ui";

export default function Scanner() {
  const [tab, setTab] = useState<"scanner" | "new">("scanner");
  return (
    <Page title="Market Scanner" lead="New launches, new pools and active tokens from Jupiter, DexScreener and GeckoTerminal. Only tokens a provider confirmed within the last 30 minutes." aside={<Tabs value={tab} set={setTab} options={[["scanner", "All tokens"], ["new", "New pools"]]} />}>
      <TokenList key={tab} kind={tab} sortable={tab === "scanner"} empty="The scanner has no current token. The worker may still be starting." />
    </Page>
  );
}
