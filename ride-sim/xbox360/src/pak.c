// textures.pak -> the chip's memory. The small maps the processor also asks (what grows where) are kept unpacked.
#include <stdio.h>
#include "world.h"
textures TX; u8 *map_cover, *map_info, *map_tint, *map_noise; int map_n[4];
static file *pak; static u8 *dir; static int n_tex;
static const u8 *row_of(const char *name) { for (int i = 0; i < n_tex; i++) if (!strcmp((char *)dir + 4 + i * 52, name)) return dir + 4 + i * 52; die("textures.pak has no %s", name); }
static float total, got; static void (*tk)(float); static u8 *buf;
static tex get(const char *name, int flags, float bias, u8 **keep)
{
	const u8 *r = row_of(name); int fmt = (int)rd32(r + 24), w = (int)rd32(r + 32), h = (int)rd32(r + 36), lv = (int)rd32(r + 40); u32 at = rd32(r + 44), size = rd32(r + 48); bool dxt = fmt == FMT_DXT1 || fmt == FMT_DXT5 || fmt == FMT_DXT5A;
	tex t = tex_new(fmt, w, h, lv, flags, bias); u32 piece = 1u << 20;
	for (int l = 0; l < lv; l++) {
		int lw = maxi(1, w >> l), lh = maxi(1, h >> l), step = dxt ? 4 : 1; u32 rb = (u32)tex_bytes(fmt, lw, step); int rows = maxi(1, (int)(piece / rb)) * step;
		for (int y = 0; y < lh; y += rows) {
			int k = mini(rows, lh - y); u32 n = (u32)((k + step - 1) / step) * rb; f_read(pak, at, buf, n); at += n; got += n; if (keep && !l) { if (!*keep) *keep = big_alloc((u32)((lh + step - 1) / step) * rb); memcpy(*keep + (u32)(y / step) * rb, buf, n); }
			if (dxt) swap16(buf, n / 2);
			tex_put(t, l, y, k, buf); tk(got / total);
		}
	}
	tex_wrote(t); if (at != rd32(r + 44) + size) die("%s in textures.pak is damaged", name); return t;
}
void pak_open(void (*tick)(float))
{
	tk = tick; pak = f_open("textures.pak"); u8 h[4]; f_read(pak, 0, h, 4); n_tex = (int)rd32(h); if (n_tex > 200) die("textures.pak is damaged"); dir = big_alloc((u32)n_tex * 52 + 4); f_read(pak, 0, dir, (u32)n_tex * 52 + 4); total = (float)f_size(pak); buf = big_alloc(2u << 20); char s[24];
#define FEW(a, name, n, fl, b) for (int i = 0; i < n; i++) { snprintf(s, sizeof s, name "%d", i); a[i] = get(s, fl, b, NULL); }
	FEW(TX.ga, "ga", SURF_LAYERS, TX_ANISO, -.3f) FEW(TX.gn, "gn", SURF_LAYERS, 0, 0) FEW(TX.ba, "ba", WALL_LAYERS, 0, -.2f) FEW(TX.bn, "bn", WALL_LAYERS, 0, 0) FEW(TX.ka, "ka", 6, 0, 0) FEW(TX.kn, "kn", 6, 0, 0) FEW(TX.dt, "dt", 6, 0, -.3f)
	TX.win = get("win", TX_CLAMP, -.3f, NULL); TX.farwall = get("farwall", TX_CLAMP, 0, NULL); TX.deco_a = get("deco_a", TX_CLAMP | TX_ANISO, -.3f, NULL); TX.deco_n = get("deco_n", TX_CLAMP, 0, NULL); TX.paint = get("paint", 0, 0, NULL); TX.leaf_a = get("leaf_a", TX_CLAMP, -.5f, NULL); TX.leaf_n = get("leaf_n", TX_CLAMP, 0, NULL); TX.imp_a = get("imp_a", TX_CLAMP, -.5f, NULL); TX.imp_n = get("imp_n", TX_CLAMP, 0, NULL);
	TX.signs = get("signs", TX_CLAMP, -.5f, NULL); TX.names = get("names", TX_CLAMP, -.3f, NULL); TX.cover = get("cover", TX_CLAMP, 0, &map_cover); TX.info = get("info", TX_CLAMP, 0, &map_info); TX.roads = get("roads", TX_CLAMP, 0, NULL); TX.tint = get("tint", TX_CLAMP, 0, &map_tint); TX.horizon = get("horizon", TX_CLAMP, 0, NULL); u8 *n4 = NULL; TX.noise = get("noise", 0, 0, &n4); TX.cloud = get("cloud", 0, 0, NULL); TX.grain = get("grain", TX_POINT, 0, NULL); TX.lamps = get("lamps", TX_CLAMP, 0, NULL);
	map_noise = n4; free(buf); free(dir);
}
