import type { NextConfig } from "next";

// In production the reverse proxy sends /api to the backend. This rewrite serves development only.
const api = process.env.DEV_API_URL;

export default {
  output: "standalone",
  poweredByHeader: false,
  rewrites: async () => (api ? [{ source: "/api/:path*", destination: `${api}/api/:path*` }] : []),
  headers: async () => [{
    source: "/:path*",
    headers: [
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "X-Frame-Options", value: "DENY" },
      { key: "Referrer-Policy", value: "no-referrer" },
      { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
    ],
  }],
} satisfies NextConfig;
