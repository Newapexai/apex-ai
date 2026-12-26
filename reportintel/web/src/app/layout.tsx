import type { Metadata, Viewport } from "next";
import { headers } from "next/headers";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = { title: { default: "ReportIntel", template: "%s · ReportIntel" }, description: "Solana token intelligence and automated trading within your own limits." };
export const viewport: Viewport = { themeColor: "#0c0e12", width: "device-width", initialScale: 1 };

export default async function Root({ children }: { children: ReactNode }) {
  await headers();                                   // rendered per request, because every response has its own script nonce
  return <html lang="en"><body>{children}</body></html>;
}
