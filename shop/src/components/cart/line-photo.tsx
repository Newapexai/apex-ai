import Image from "next/image";

export function LinePhoto({ src, className = "size-20" }: { src: string | null; className?: string }) {
  return <span className={`studio relative block shrink-0 overflow-hidden rounded-md ${className}`}>{src && <Image src={src} alt="" fill sizes="112px" className="object-contain p-1 mix-blend-multiply" />}</span>;
}
