"use client";

import { ImageUp } from "lucide-react";
import Image from "next/image";
import { useId, useState } from "react";
import { upload } from "@/lib/client/upload";

export function UploadButton({ label = "Upload", accept = "image/*", multiple = false, onDone }: { label?: string; accept?: string; multiple?: boolean; onDone: (file: { url: string; type: "image" | "video" }) => void }) {
  const [busy, setBusy] = useState(0);
  const [error, setError] = useState("");
  return (
    <span className="inline-flex flex-wrap items-center gap-3">
      <label className="btn btn-ghost cursor-pointer has-focus-visible:outline-2 has-focus-visible:outline-white has-disabled:opacity-45">
        <ImageUp className="size-4" aria-hidden />{busy ? `Sending ${busy}…` : label}
        <input type="file" accept={accept} multiple={multiple} disabled={busy > 0} className="sr-only" onChange={async (event) => {
          const input = event.currentTarget;
          const files = [...(input.files ?? [])];
          setError("");
          for (let i = 0; i < files.length; i++) {
            setBusy(files.length - i);
            try { onDone(await upload(files[i])); } catch (problem) { setError(`${files[i].name}: ${problem instanceof Error ? problem.message : "not sent"}`); }
          }
          setBusy(0);
          input.value = "";
        }} />
      </label>
      {error && <span role="alert" className="text-sm text-signal">{error}</span>}
    </span>
  );
}

export function ImageField({ label, name, value, className = "" }: { label: string; name: string; value: string; className?: string }) {
  const id = useId();
  const [url, setUrl] = useState(value);
  const valid = /^(\/(?!\/)|https?:\/\/)/.test(url);
  return (
    <div className={className}>
      <label htmlFor={id} className="label">{label}</label>
      <div className="flex flex-wrap items-center gap-3">
        <span className="studio relative block size-16 shrink-0 overflow-hidden rounded-md">{valid && <Image src={url} alt="" fill sizes="64px" unoptimized className="object-cover" />}</span>
        <input id={id} name={name} value={url} onChange={(event) => setUrl(event.target.value)} className="field min-w-48 flex-1" />
        <UploadButton onDone={(file) => setUrl(file.url)} />
      </div>
    </div>
  );
}
