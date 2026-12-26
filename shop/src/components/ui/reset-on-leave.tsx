"use client";

import { Fragment, useLayoutEffect, useState } from "react";

/**
 * Next keeps a page's state while the visitor is elsewhere. That suits a half-filled checkout, not a password
 * or "message sent": inside this component everything starts afresh on the next visit.
 */
export function ResetOnLeave({ children }: { children: React.ReactNode }) {
  const [visit, setVisit] = useState(0);
  useLayoutEffect(() => () => setVisit((n) => n + 1), []);
  return <Fragment key={visit}>{children}</Fragment>;
}
