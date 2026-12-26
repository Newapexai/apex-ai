import type { MetadataRoute } from "next";
import { absolute } from "@/lib/seo";

export default function robots(): MetadataRoute.Robots {
  return { rules: { userAgent: "*", allow: "/", disallow: ["/admin", "/api/", "/auth/", "/*/account", "/*/checkout", "/*/order/"] }, sitemap: absolute("/sitemap.xml") };
}
