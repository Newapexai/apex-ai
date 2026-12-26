import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)), "server-only": fileURLToPath(new URL("./tests/empty.ts", import.meta.url)) } },
  test: {
    projects: [
      { extends: true, test: { name: "unit", include: ["tests/unit/**/*.test.ts"] } },
      // Needs the local Supabase stack with the demo data: npx supabase start && npx supabase db reset
      { extends: true, test: { name: "db", include: ["tests/db/**/*.test.ts"], fileParallelism: false, testTimeout: 20_000 } },
    ],
  },
});
