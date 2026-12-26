import type { Metadata } from "next";
import { TokenList } from "@/components/tokens";
import { Page } from "@/components/ui";

export const metadata: Metadata = { title: "AI Opportunities" };
export default function Opportunities() { return <Page title="AI Opportunities" lead="Tokens with an AI score of at least 65, a finished security check and a risk below 50. On many days the list is short or empty."><TokenList kind="opportunities" sortable empty="No token meets the conditions right now." /></Page>; }
