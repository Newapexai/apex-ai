"use client";

import { useFormStatus } from "react-dom";

export function Submit({ children, className = "btn btn-primary", confirm }: { children: React.ReactNode; className?: string; confirm?: string }) {
  const { pending } = useFormStatus();
  return (
    <button type="submit" disabled={pending} aria-busy={pending} className={className} onClick={(event) => { if (confirm && !window.confirm(confirm)) event.preventDefault(); }}>
      {children}
    </button>
  );
}
