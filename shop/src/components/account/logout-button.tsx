"use client";

import { LogOut } from "lucide-react";
import { useTransition } from "react";
import { signOut } from "@/lib/actions/auth";
import { wishlist } from "@/lib/client/store";

export function LogoutButton({ label, to, className = "btn btn-ghost" }: { label: string; to: string; className?: string }) {
  const [pending, start] = useTransition();
  return (
    <button type="button" disabled={pending} className={className} onClick={() => start(async () => {
      await signOut();
      // The list is kept in the account; the next person on this device starts with an empty one.
      wishlist.set([]);
      window.location.assign(to);
    })}>
      <LogOut className="size-4" aria-hidden />{label}
    </button>
  );
}
