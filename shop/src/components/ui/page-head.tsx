/** Title block shared by the plain pages. */
export function PageHead({ title, text, children }: { title: string; text?: string; children?: React.ReactNode }) {
  return (
    <header className="pt-8 pb-8 lg:pt-12 lg:pb-10">
      <h1 className="text-[clamp(2.75rem,6vw,4.75rem)] font-extrabold">{title}</h1>
      {text && <p className="mt-4 max-w-prose text-lg text-mist">{text}</p>}
      {children}
    </header>
  );
}
export function Empty({ title, text, children }: { title: string; text?: string; children?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-start gap-4 border-t border-line py-14">
      <h2 className="text-4xl">{title}</h2>
      {text && <p className="max-w-prose text-mist">{text}</p>}
      {children}
    </div>
  );
}
