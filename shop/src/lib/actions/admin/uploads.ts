"use server";

import { randomUUID } from "node:crypto";
import { requireStaff } from "@/lib/admin";
import { SUPABASE_URL } from "@/lib/supabase/env";

const types: Record<string, string> = { "image/webp": "webp", "image/jpeg": "jpg", "image/png": "png", "image/avif": "avif", "video/mp4": "mp4", "video/webm": "webm" };

/** A one-time address for sending one file straight to storage. The bucket limits type and size again. */
export async function createUpload(type: string): Promise<{ uploadUrl: string; publicUrl: string } | { error: string }> {
  const { db } = await requireStaff();
  if (!types[type]) return { error: "Use a WebP, JPEG, PNG or AVIF picture, or an MP4 or WebM video." };
  const path = `${new Date().getUTCFullYear()}/${randomUUID()}.${types[type]}`;
  const { data, error } = await db.storage.from("media").createSignedUploadUrl(path);
  if (error) {
    console.error("createUpload:", error.message);
    return { error: "The upload could not start." };
  }
  return { uploadUrl: data.signedUrl, publicUrl: `${SUPABASE_URL}/storage/v1/object/public/media/${path}` };
}
