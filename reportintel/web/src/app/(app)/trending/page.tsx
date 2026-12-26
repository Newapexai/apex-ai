import type { Metadata } from "next";
import { TokenList } from "@/components/tokens";
import { Page } from "@/components/ui";

export const metadata: Metadata = { title: "Trending Tokens" };
export default function Trending() { return <Page title="Trending Tokens" lead="What is traded most right now, in the order of the data providers. Popular does not mean good."><TokenList kind="trending" empty="No provider lists trending tokens at the moment." /></Page>; }
