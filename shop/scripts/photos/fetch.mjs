// Downloads the product photos listed in photos.json, evens out the studio shots and saves them as WebP in public/.
// Videos are shrunk and muted with ffmpeg, and get a poster picture.
// Usage: node scripts/photos/fetch.mjs [part of a file name]
import { execFileSync } from "node:child_process";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import sharp from "sharp";

const root = path.resolve(import.meta.dirname, "../..");
const list = JSON.parse(await readFile(path.join(import.meta.dirname, "photos.json"), "utf8"));
const only = process.argv[2];

/** Brings the light grey backdrop of a studio shot to pure white. */
async function whiten(input) {
  const flat = await sharp(input).rotate().flatten({ background: "#fff" }).removeAlpha().toColourspace("srgb").png().toBuffer();
  const { data, info } = await sharp(flat).raw().toBuffer({ resolveWithObject: true });
  const at = (x, y) => Math.min(...data.subarray((y * info.width + x) * 3, (y * info.width + x) * 3 + 3));
  const w = info.width - 6;
  const h = info.height - 6;
  // The darkest corner decides, as long as it is backdrop and not product.
  const corners = [at(5, 5), at(w, 5), at(5, h), at(w, h)].filter((v) => v > 225);
  const level = corners.length ? Math.min(...corners) - 1 : 255;
  return sharp(flat).linear(255 / level, 0).png().toBuffer();
}

async function saveVideo(target, input) {
  const raw = `${target}.raw`;
  await writeFile(raw, input);
  const scale = "scale='min(960,iw)':-2";
  execFileSync("ffmpeg", ["-v", "error", "-y", "-i", raw, "-an", "-vf", scale, "-c:v", "libx264", "-crf", "27", "-pix_fmt", "yuv420p", "-movflags", "+faststart", target]);
  execFileSync("ffmpeg", ["-v", "error", "-y", "-ss", "1", "-i", raw, "-frames:v", "1", "-vf", scale, target.replace(/mp4$/, "webp")]);
  await rm(raw);
}

async function convert({ kind, file }, input) {
  if (kind === "photo") {
    const size = file.startsWith("hero/") ? 2000 : 1400;
    return sharp(input).rotate().resize(size, size, { fit: "inside", withoutEnlargement: true }).webp({ quality: 80 }).toBuffer();
  }
  const white = await whiten(input);
  if (kind === "detail") {
    const { width, height } = await sharp(white).metadata();
    const side = Math.min(width, height, 1200);
    return sharp(white).resize(side, side, { fit: "cover" }).webp({ quality: 80 }).toBuffer();
  }
  // Studio: cut the empty border, then centre the product on a square with an even margin.
  const { data, info } = await sharp(white).trim({ background: "#fff", threshold: 14 }).toBuffer({ resolveWithObject: true });
  const side = Math.min(1200, Math.max(info.width, info.height));
  const pad = Math.round(side * 0.06);
  return sharp(data)
    .resize(side - pad * 2, side - pad * 2, { fit: "contain", background: "#fff", withoutEnlargement: true })
    .extend({ top: pad, bottom: pad, left: pad, right: pad, background: "#fff" })
    .webp({ quality: 82 })
    .toBuffer();
}

const queue = list.filter((p) => !only || p.file.includes(only));
const failed = [];
await Promise.all(
  Array.from({ length: 6 }, async () => {
    for (let photo = queue.shift(); photo; photo = queue.shift()) {
      try {
        const res = await fetch(photo.source);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const target = path.join(root, "public", photo.file);
        await mkdir(path.dirname(target), { recursive: true });
        const input = Buffer.from(await res.arrayBuffer());
        if (photo.kind === "video") await saveVideo(target, input);
        else await writeFile(target, await convert(photo, input));
      } catch (error) {
        failed.push(`${photo.file}: ${error.message}`);
      }
    }
  }),
);
console.log(`${list.length - failed.length} files ready`);
if (failed.length) {
  console.error(failed.join("\n"));
  process.exitCode = 1;
}
