import type { MetadataRoute } from "next";
import { getSettings } from "@/lib/settings";

export default async function manifest(): Promise<MetadataRoute.Manifest> {
  const { store } = await getSettings();
  return { name: store.name, short_name: store.name, start_url: "/", display: "standalone", background_color: "#0a0a0b", theme_color: "#0a0a0b", icons: [{ src: "/icon.svg", sizes: "any", type: "image/svg+xml" }] };
}
