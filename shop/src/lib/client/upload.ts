"use client";

import { createUpload } from "@/lib/actions/admin/uploads";

const LONGEST = 1800;

/** Phone photos are 5 to 12 MB; 1800 pixels in WebP is all the shop shows and keeps the free storage small. */
async function shrink(file: File): Promise<Blob> {
  if (!["image/jpeg", "image/png"].includes(file.type)) return file;
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(LONGEST / Math.max(bitmap.width, bitmap.height), 1);
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d")!.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const small = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/webp", 0.86));
  return small?.type === "image/webp" && small.size < file.size ? small : file;
}

/** Sends a file to storage and returns its public address. Throws an Error with a message for the person. */
export async function upload(file: File): Promise<{ url: string; type: "image" | "video" }> {
  const blob = await shrink(file);
  if (blob.size > 50 * 1024 * 1024) throw new Error("The file is larger than 50 MB.");
  const target = await createUpload(blob.type);
  if ("error" in target) throw new Error(target.error);
  const response = await fetch(target.uploadUrl, { method: "PUT", body: blob, headers: { "content-type": blob.type, "cache-control": "max-age=31536000", "x-upsert": "false" } });
  if (!response.ok) throw new Error("Storage refused the file.");
  return { url: target.publicUrl, type: blob.type.startsWith("video/") ? "video" : "image" };
}
