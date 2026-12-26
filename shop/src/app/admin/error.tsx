"use client";

export default function AdminError({ reset }: { error: Error; reset: () => void }) {
  return <div role="alert" className="space-y-4"><h1 className="text-5xl font-extrabold">This page did not load</h1><p className="text-mist">The database did not answer as expected. The server log has the details.</p><button type="button" onClick={reset} className="btn btn-primary">Try again</button></div>;
}
