export default function Forbidden() {
  return (
    <div className="space-y-4">
      <h1 className="text-5xl font-extrabold">No access</h1>
      <p className="max-w-prose text-mist">This account does not manage the shop. An admin can change that under Customers.</p>
      {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
      <a href="/ro" className="btn btn-primary">Go to the shop</a>
    </div>
  );
}
