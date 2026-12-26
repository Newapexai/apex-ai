"use client";

import { startTransition } from "react";

/** A form for a server action that keeps what was typed when the action reports an error. React empties `action` forms. */
export function ActionForm({ action, ...props }: { action: (data: FormData) => void } & Omit<React.ComponentProps<"form">, "action" | "onSubmit">) {
  return (
    <form
      {...props}
      action={action}
      onSubmit={(event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget, (event.nativeEvent as SubmitEvent).submitter);
        startTransition(() => action(data));
      }}
    />
  );
}
