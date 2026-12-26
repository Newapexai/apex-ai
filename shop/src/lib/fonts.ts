import { Onest, Sofia_Sans_Extra_Condensed } from "next/font/google";

const head = Sofia_Sans_Extra_Condensed({ subsets: ["latin", "latin-ext", "cyrillic"], variable: "--font-head", display: "swap" });
const body = Onest({ subsets: ["latin", "latin-ext", "cyrillic"], variable: "--font-body", display: "swap" });
export const fontClasses = `${head.variable} ${body.variable}`;
