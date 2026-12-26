"use client";

import { BadgePercent, Boxes, ChartColumn, CreditCard, FileText, FolderTree, Inbox, Package, Rocket, Settings, ShoppingBag, Star, Users } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

const items = [
  ["", "Overview", ChartColumn], ["orders", "Orders", ShoppingBag], ["products", "Products", Package], ["inventory", "Inventory", Boxes], ["categories", "Categories and brands", FolderTree],
  ["customers", "Customers", Users], ["payments", "Payments", CreditCard], ["discounts", "Discounts", BadgePercent], ["reviews", "Reviews", Star], ["messages", "Messages", Inbox],
  ["content", "Website content", FileText], ["settings", "Settings", Settings], ["launch", "Opening checklist", Rocket],
] as const;

export function AdminNav({ waiting }: { waiting: Partial<Record<string, number>> }) {
  const [, , current = ""] = usePathname().split("/");
  const nav = useRef<HTMLElement>(null);
  // On phones the menu is one row that scrolls; keep the current page in view.
  useEffect(() => {
    nav.current?.querySelector("[aria-current=page]")?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [current]);
  return (
    <nav ref={nav} aria-label="Admin" className="scrollbar-none flex gap-1 overflow-x-auto p-2 lg:flex-col lg:overflow-visible lg:p-3">
      {items.map(([path, label, Icon]) => (
        <Link key={path} href={path ? `/admin/${path}` : "/admin"} aria-current={current === path ? "page" : undefined}
          className="flex min-h-11 shrink-0 items-center gap-3 rounded-md px-3 text-[0.9375rem] text-mist transition-colors hover:bg-white/8 hover:text-white aria-[current=page]:bg-steel aria-[current=page]:text-white">
          <Icon className="size-[1.125rem] shrink-0" aria-hidden />{label}
          {!!waiting[path] && <span className="ml-auto rounded-full bg-white px-2 py-0.5 text-xs font-semibold text-ink tabular-nums">{waiting[path]}<span className="sr-only"> waiting</span></span>}
        </Link>
      ))}
    </nav>
  );
}
