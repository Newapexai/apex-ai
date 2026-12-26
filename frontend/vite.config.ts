import { copyFileSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import tailwind from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import type { Plugin } from 'vite';
import { defineConfig } from 'vitest/config';

const here = (path: string) => fileURLToPath(new URL(path, import.meta.url));

/** The phone edition is a folder of plain files that any web host can serve. It has no server, so nothing here may point to one. */
const phonePage = (): Plugin => ({
  name: 'phone-page',
  transformIndexHtml: {
    order: 'pre',
    handler: (html) =>
      html
        .replace(/\s*<link rel="manifest"[^>]*>/, '')
        .replace(/\s*<link rel="(icon|apple-touch-icon)"[^>]*>/g, '')
        .replace('</title>', ` for iPhone</title>
    <meta name="claude:search" content="Personal market research app for iPhone. Crypto, stocks, meme coins, news, charts with indicators, a scanner, a rule-based analyst, simulated paper trading, backtests and forecasts. All calculations run on the phone. No real trades and no investment advice." />
    <meta name="robots" content="noindex" />
    <link rel="icon" href="./icon.svg" type="image/svg+xml" />
    <link rel="apple-touch-icon" href="./apple-touch-icon.png" />`)
        .replace('Private market research on your own PC', 'Private market research on your phone'),
  },
  writeBundle() {
    // A page in a sandboxed frame has no origin of its own, and "crossorigin" could then make it refuse its own style sheet.
    const page = here('./dist-phone/index.html');
    writeFileSync(page, readFileSync(page, 'utf8').replaceAll(' crossorigin', ''));
    for (const icon of ['icon.svg', 'apple-touch-icon.png']) copyFileSync(here(`./public/${icon}`), here(`./dist-phone/${icon}`));
  },
});

export default defineConfig(({ mode }) => {
  const phone = mode === 'phone';
  return {
    plugins: [react(), tailwind(), ...(phone ? [phonePage()] : [])],
    resolve: { alias: { '@': here('./src') } },
    server: { host: '127.0.0.1', port: 5173, proxy: { '/api': { target: 'http://127.0.0.1:8787', changeOrigin: true } } },
    // The saved market data of the phone edition is in phone/data. scripts/phone_data.py writes it.
    ...(phone ? { base: './', publicDir: 'phone' } : {}),
    build: {
      target: phone ? 'safari16.4' : 'es2022',
      sourcemap: false,
      chunkSizeWarningLimit: phone ? 1200 : 700,
      ...(phone ? { outDir: 'dist-phone', emptyOutDir: true, assetsInlineLimit: 0, modulePreload: false, rolldownOptions: { output: { codeSplitting: false } } } : {}),
    },
    test: { environment: 'jsdom', include: ['src/**/*.test.{ts,tsx}'], globals: false },
  };
});
