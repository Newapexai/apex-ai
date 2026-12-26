import { parseBlocks } from "@/lib/markdown";

export function Markdown({ source, prefix, className = "" }: { source: string; prefix?: string; className?: string }) {
  return (
    <div className={`max-w-[68ch] space-y-4 text-mist ${className}`}>
      {parseBlocks(source, prefix).map((block, i) => {
        if (block.type === "heading") return <h2 key={i} id={block.id} className="pt-6 text-[1.9rem] text-white">{block.text}</h2>;
        if (block.type === "list") return <ul key={i} className="list-disc space-y-1.5 pl-5 marker:text-fog">{block.items.map((item) => <li key={item}>{item}</li>)}</ul>;
        return <p key={i}>{block.text}</p>;
      })}
    </div>
  );
}
