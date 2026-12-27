// Ground: 1 m heights for the whole map, pieces of 128 m with kerbs, road edges and holes at 25 cm, and the grid that draws them.
#include "world.h"
enum { HN = 4096, TILE_MIPS = 4, SLOTS = 22, GRID = 32 };
#define HALF 2048.0f
float ground_h0 = 44, ground_hs = 201; static u16 *H; static float *minmax; extern u8 *map_cover, *map_info, *map_tint, *map_noise;
// ---- heights: 64 bands, unpacked by the workers
typedef struct { job j; int k; u8 *z; u32 zn; } band;
static void unfold(u8 *a, int w, int h)      // undoes "less left, less upper, plus upper left"
{
	for (int i = 1; i < w; i++) a[i] = (u8)(a[i] + a[i - 1]);
	for (int y = 1; y < h; y++) { u8 *r = a + y * w; const u8 *u = r - w; r[0] = (u8)(r[0] + u[0]); for (int i = 1; i < w; i++) r[i] = (u8)(r[i] + r[i - 1] + u[i] - u[i - 1]); }
}
static void band_run(job *j)
{
	band *b = (band *)j; u32 n = HN * 64; u8 *r = big_alloc(n * 2); if (inflate_raw(b->z, b->zn, r, n * 2) != (int)(n * 2)) die("height.bin is damaged"); free(b->z); u16 *o = H + b->k * n;
	for (int y = 0; y < 64; y++) for (int i = 0; i < HN; i++) {
		u32 q = (u32)(y * HN + i), z = (u32)r[q] << 8 | r[n + q]; int d = (int)(z >> 1) ^ -(int)(z & 1), p = y ? i ? o[q - HN] + o[q - 1] - o[q - HN - 1] : o[q - HN] : i ? o[q - 1] : 0; o[q] = (u16)(p + d);
	}
	free(r);
}
// ---- pieces
typedef struct { job j; int key, kz; u8 *px; tex t; u8 *z; u32 at, len; bool live, failed; u32 idle; u8 flags[64]; } slot; static slot S[SLOTS]; static int slot_of[1024]; static u32 tix[2048]; static file *tf;
enum { F_PAVED = 1, F_TRACK = 2 };
static u8 *mip[SLOTS];
static void tile_run(job *j)
{
	slot *s = (slot *)j; u8 *z = big_alloc(s->len), *p = big_alloc(1u << 20); f_read(tf, s->at, z, s->len); if (inflate_raw(z, s->len, p, 1u << 20) != 1 << 20) die("ground.bin is damaged"); free(z);
	for (int c = 0; c < 4; c++) unfold(p + (c << 18), 512, 512);
	for (int i = 0; i < 1 << 18; i++) { u8 *q = s->px + i * 4; q[0] = p[i]; q[1] = p[i + (1 << 18)]; q[2] = p[i + (2 << 18)]; q[3] = p[i + (3 << 18)]; }
	free(p); const u8 *a = s->px; int w = 512; u8 *o = mip[s - S];
	for (int l = 1; l < TILE_MIPS; l++) { int h = w / 2; for (int y = 0; y < h; y++) for (int x = 0; x < h; x++) for (int c = 0; c < 4; c++) { const u8 *q = a + (y * 2 * w + x * 2) * 4 + c; o[(y * h + x) * 4 + c] = (u8)((q[0] + q[4] + q[w * 4] + q[w * 4 + 4] + 2) >> 2); } a = o; o += h * h * 4; w = h; }
	// which mixtures each 16 m square needs
	for (int cz = 0; cz < 8; cz++) for (int cx = 0; cx < 8; cx++) {
		int x0 = 2 + cx * 508 / 8 - 2, x1 = 2 + (cx + 1) * 508 / 8 + 2, y0 = 2 + cz * 508 / 8 - 2, y1 = 2 + (cz + 1) * 508 / 8 + 2, mp = 0, mt = 0;
		for (int y = y0; y < mini(y1, 512); y++) for (int x = x0; x < mini(x1, 512); x++) { const u8 *q = s->px + (y * 512 + x) * 4; if (q[0] > mp) mp = q[0]; if (q[1] > mt) mt = q[1]; }
		s->flags[cz * 8 + cx] = (u8)((mp > 128 - 14 ? F_PAVED : 0) | (mt > 128 - 42 ? F_TRACK : 0));
	}
}
static bool fresh; static void nets_leave(const slot *s); static void nets_ahead(v3 p, bool wait);
static void tile_live(slot *s) { fresh = true; const u8 *a = s->px; int w = 512; for (int l = 0; l < TILE_MIPS; l++) { tex_put(s->t, l, 0, w, a); a = l ? a + w * w * 4 : mip[s - S]; w /= 2; } tex_wrote(s->t); __atomic_store_n(&s->live, true, __ATOMIC_RELEASE); }      // workers that plant grass read finished tiles
bool ground_busy(void) { for (int i = 0; i < SLOTS; i++) if (S[i].key >= 0 && !S[i].live) return true; return false; }
void ground_stream(v3 p, bool wait)
{
	int cx = ifloor((p.x + HALF) / 128 + .5f), cz = ifloor((p.z + HALF) / 128 + .5f);
	for (int i = 0; i < SLOTS; i++) {
		slot *s = &S[i]; if (s->key < 0) continue;
		if (wait) job_wait(&s->j);
		if (!s->live && job_state(&s->j) == J_DONE) { tile_live(s); s->j.state = J_IDLE; }
		int x = s->key & 31, z = s->key >> 5; if (s->live && (x < cx - 3 || x > cx + 2 || z < cz - 3 || z > cz + 2 || ((x < cx - 2 || x > cx + 1 || z < cz - 2 || z > cz + 1) && wait))) { slot_of[s->key] = -1; s->key = -1; s->live = false; s->idle = gfx_frame(); }
	}
	for (int ring = 0; ring < 3; ring++) for (int dz = -2; dz < 2; dz++) for (int dx = -2; dx < 2; dx++) {
		int x = cx + dx, z = cz + dz, r = maxi(dx < 0 ? -1 - dx : dx, dz < 0 ? -1 - dz : dz); if (r != ring || x < 0 || z < 0 || x > 31 || z > 31) continue; int k = z * 32 + x; if (slot_of[k] >= 0 || !rd32(&tix[k * 2 + 1])) continue;
		int f = -1; for (int i = 0; i < SLOTS && f < 0; i++) if (S[i].key < 0 && (gfx_done() >= S[i].idle || !S[i].idle || wait)) f = i;
		if (f < 0) continue;
		slot *s = &S[f]; nets_leave(s); s->key = k; slot_of[k] = f; s->at = rd32(&tix[k * 2]); s->len = rd32(&tix[k * 2 + 1]); s->live = false; job_put(&s->j);
	}
	if (wait) for (int i = 0; i < SLOTS; i++) if (S[i].key >= 0 && !S[i].live) { job_wait(&S[i].j); tile_live(&S[i]); S[i].j.state = J_IDLE; }
	nets_ahead(p, wait);
}
static const slot *tile_of(float x, float z) { int i = ifloor((x + HALF) / 128), j = ifloor((z + HALF) / 128); if (i < 0 || j < 0 || i > 31 || j > 31) return NULL; int k = slot_of[j * 32 + i]; return k >= 0 && __atomic_load_n(&S[k].live, __ATOMIC_ACQUIRE) ? &S[k] : NULL; }
bool tile_at(float x, float z, float *dp, float *dg, float *m)
{
	const slot *s = tile_of(x, z); *dp = *dg = -3.2f; *m = 0; if (!s) { int i = ifloor((x + HALF) / 128), j = ifloor((z + HALF) / 128); return i < 0 || j < 0 || i > 31 || j > 31 || !rd32(&tix[(j * 32 + i) * 2 + 1]); }
	float p = fposmod(x + HALF, 128) * (508.0f / 128) + 1.5f, q = fposmod(z + HALF, 128) * (508.0f / 128) + 1.5f; int i = (int)p, j = (int)q; float a = p - i, b = q - j; const u8 *d = s->px + (j * 512 + i) * 4, *e = d + 2048;
#define BI(c) lerpf(lerpf(d[c], d[c + 4], a), lerpf(e[c], e[c + 4], a), b)
	*dp = (BI(0) - 128) * .025f; *dg = (BI(1) - 128) * .025f; *m = BI(2) * (.30f / 255) - .13f; return true;
}
// ---- the maps, straight from their packed blocks
static void c565(u32 c, float *o) { o[0] = (float)(c >> 11) / 31; o[1] = (float)(c >> 5 & 63) / 63; o[2] = (float)(c & 31) / 31; }
static void dxt_rgb(const u8 *b, int x, int y, float *o, bool four)
{
	u32 c0 = rd16(b), c1 = rd16(b + 2); float p[3], q[3]; c565(c0, p); c565(c1, q); u32 k = rd16(b + (y < 2 ? 4 : 6)) >> ((y & 1) * 8 + x * 2) & 3; float t = k == 0 ? 0 : k == 1 ? 1 : c0 > c1 || four ? k == 2 ? 1 / 3.0f : 2 / 3.0f : .5f; for (int i = 0; i < 3; i++) o[i] = lerpf(p[i], q[i], t);
}
static float dxt_a(const u8 *b, int x, int y)
{
	u32 w0 = rd16(b); int a0 = (int)(w0 & 255), a1 = (int)(w0 >> 8); u64 bits = (u64)rd16(b + 2) | (u64)rd16(b + 4) << 16 | (u64)rd16(b + 6) << 32; int k = (int)(bits >> ((y * 4 + x) * 3) & 7); if (k < 2) return (float)(k ? a1 : a0) / 255;
	if (a0 > a1) return (float)(a0 * (8 - k) + a1 * (k - 1)) / 7 / 255;
	return k == 6 ? 0 : k == 7 ? 1 : (float)(a0 * (6 - k) + a1 * (k - 1)) / 5 / 255;
}
void cover_at(float x, float z, float c[4]) { int i = clampi((int)((x + HALF) * .5f), 0, 2047), j = clampi((int)((z + HALF) * .5f), 0, 2047); const u8 *b = map_cover + ((j / 4) * 512 + i / 4) * 16; c[3] = dxt_a(b, i & 3, j & 3); dxt_rgb(b + 8, i & 3, j & 3, c, true); }
void info_at(float x, float z, float c[4]) { int i = clampi((int)((x + HALF) * .5f), 0, 2047), j = clampi((int)((z + HALF) * .5f), 0, 2047); dxt_rgb(map_info + ((j / 4) * 512 + i / 4) * 8, i & 3, j & 3, c, false); c[3] = 1; }
void tint_at(float x, float z, float c[3]) { int i = clampi((int)((x + HALF) * .25f), 0, 1023), j = clampi((int)((z + HALF) * .25f), 0, 1023); dxt_rgb(map_tint + ((j / 4) * 256 + i / 4) * 8, i & 3, j & 3, c, false); }
float base_height(float x, float z)
{
	float u = clampf(x + HALF, 0, HN - 1.001f), v = clampf(z + HALF, 0, HN - 1.001f); int i = (int)u, j = (int)v; float a = u - i, b = v - j; const u16 *o = H + j * HN + i; return ground_h0 + ground_hs / 65535 * lerpf(lerpf(o[0], o[1], a), lerpf(o[HN], o[HN + 1], a), b);
}
static float relief(float x, float z)
{
	float u = fposmod(x * 16 - .5f, 256), v = fposmod(z * 16 - .5f, 256); int i = (int)u & 255, j = (int)v & 255; float a = u - floorf(u), b = v - floorf(v); int k = (i + 1) & 255, l = (j + 1) & 255;
#define NA(x, y) (float)map_noise[((y) * 256 + (x)) * 4 + 3]
	return (lerpf(lerpf(NA(i, j), NA(k, j), a), lerpf(NA(i, l), NA(k, l), a), b) / 255 - .5f) * .07f;
}
void ground_probe(float x, float z, gnd *o)
{
	float dp, dg, m, c[4]; tile_at(x, z, &dp, &dg, &m); float off = (1 - smooth(-.2f, .15f, dp)) * (1 - smooth(-.2f, .2f, dg)); o->h = base_height(x, z) + m + relief(x, z) * off; o->dp = dp; o->m = m;
	if (dp > 0) { info_at(x, z, c); o->surf = c[0] > .45f ? ASPHALT : OLD_ASPHALT; } else if (dg > 0) { info_at(x, z, c); o->surf = c[2] > .45f ? PAVING : c[1] > .5f ? GRAVEL : DIRT; } else { cover_at(x, z, c); o->surf = c[0] > .5f ? FOREST : c[1] > .45f ? SOIL : GRASS; }
}
float ground_height(float x, float z) { gnd g; ground_probe(x, z, &g); return g.h; }
v3 ground_normal(float x, float z, float e) { return norm(V3(base_height(x - e, z) - base_height(x + e, z), 2 * e, base_height(x, z - e) - base_height(x, z + e))); }
void node_range(float x, float z, float size, float *lo, float *hi)
{
	int i0 = clampi((int)((x + HALF) / 32), 0, 127), j0 = clampi((int)((z + HALF) / 32), 0, 127), n = maxi(1, (int)(size / 32)); *lo = 1e9f; *hi = -1e9f;
	for (int j = j0; j < mini(j0 + n, 128); j++) for (int i = i0; i < mini(i0 + n, 128); i++) { *lo = minf(*lo, minmax[(j * 128 + i) * 2]); *hi = maxf(*hi, minmax[(j * 128 + i) * 2 + 1]); }
	*lo -= 1; *hi += 1;
}
// ---- the grid
static u32 grid_i; static int grid_n; static u8 wild[256 * 256];      // per 16 m: 1 forest floor, 2 ploughed soil
typedef struct { float x, z, s, lo, hi; int l; } node; typedef struct { node n[512]; int k; float reach; } nodes; static nodes now, soon; static v3 sel_at = { 1e9f, 0, 0 }; static float (*mm_pyr[9])[2];
static void nets_open(void);
void ground_open(void (*tick)(float))
{
	H = big_alloc(HN * HN * 2); file *f = f_open("height.bin"); u8 ix[512]; f_read(f, 0, ix, 512); band *b = calloc(64, sizeof *b);
	for (int i = 0; i < 64; i++) { b[i].k = i; b[i].j.run = band_run; b[i].zn = rd32(ix + i * 8 + 4); b[i].z = big_alloc(b[i].zn); f_read(f, rd32(ix + i * 8), b[i].z, b[i].zn); job_put(&b[i].j); }
	for (int i = 0; i < 64; i++) { job_wait(&b[i].j); tick((float)i / 64); } free(b);
	{ enum { Q = HN / 4 }; u16 *q = big_alloc(Q * Q * 2); for (int j2 = 0; j2 < Q; j2++) for (int i = 0; i < Q; i++) q[j2 * Q + i] = H[(j2 * 4 + 2) * HN + i * 4 + 2]; TX.height = tex_new(FMT_R16, Q, Q, 1, TX_CLAMP, 0); tex_put(TX.height, 0, 0, Q, q); tex_wrote(TX.height); free(q); }      // for how high above the street a wall is
	minmax = (float *)load_all("minmax.bin", NULL); swap32(minmax, 128 * 128 * 2);
	for (int l = 0; l < 9; l++) { int n = l < 2 ? 128 : 128 >> (l - 1); if (l < 2) { mm_pyr[l] = (void *)minmax; continue; } mm_pyr[l] = big_alloc((size_t)(n * n) * 8); for (int j = 0; j < n; j++) for (int i = 0; i < n; i++) { float lo = 1e9f, hi = -1e9f; for (int k = 0; k < 4; k++) { float *q = mm_pyr[l - 1][(j * 2 + (k >> 1)) * n * 2 + i * 2 + (k & 1)]; lo = minf(lo, q[0]); hi = maxf(hi, q[1]); } mm_pyr[l][j * n + i][0] = lo; mm_pyr[l][j * n + i][1] = hi; } }
	tf = f_open("ground.bin"); f_read(tf, 0, tix, sizeof tix); for (int i = 0; i < 1024; i++) slot_of[i] = -1;
	for (int i = 0; i < SLOTS; i++) { S[i].key = -1; S[i].j.run = tile_run; S[i].px = big_alloc(1u << 20); mip[i] = big_alloc((256 * 256 + 128 * 128 + 64 * 64) * 4); S[i].t = tex_new(FMT_RGBA8, 512, 512, TILE_MIPS, TX_CLAMP, 0); }
	for (int j = 0; j < 256; j++) for (int i = 0; i < 256; i++) { float w = 0, s = 0, c[4]; for (int k = 0; k < 16; k++) { static const float IN[4] = { 2, 6, 10, 14 }; cover_at((float)i * 16 - HALF + IN[k & 3], (float)j * 16 - HALF + IN[k >> 2], c); w += c[0]; s += c[1]; } wild[j * 256 + i] = s > w ? 2 : 1; if (s < .2f && w < .2f) wild[j * 256 + i] = 0; }
	u16 *q = big_alloc(GRID * GRID * 12), *w = q;
	for (int j = 0; j < GRID; j++) for (int i = 0; i < GRID; i++) { u16 a = (u16)(j * (GRID + 1) + i), b2 = (u16)(a + 1), c = (u16)(a + GRID + 1), d = (u16)(c + 1); u16 t1[6] = { a, b2, c, b2, d, c }, t2[6] = { a, b2, d, a, d, c }; memcpy(w, (i + j) & 1 ? t1 : t2, 12); w += 6; }
	grid_n = (int)(w - q); void *g = gpu_alloc((u32)grid_n * 2); gpu_copy(g, q, (u32)grid_n * 2); gpu_wrote(g, (u32)grid_n * 2); grid_i = gpu_addr(g); free(q); nets_open();
}
// Every square of the grid that is drawn has its own 33 x 33 corners, worked out here by the workers and kept. Up to version 1.3 the chip's corner program read the
// heights from a texture instead, and on a real console posts of ground flashed in the sky, as they do on the model of the chip when a few of those reads come back
// wrong. No corner program reads a texture any more; tools/shaders.py makes sure.
enum { NETS = 448, SIDE = GRID + 1, NET_BYTES = SIDE * SIDE * 32, NET_ROOM = (NET_BYTES + 4095) & ~4095 };
typedef struct { job j; float x, z; int l, at, heir; const slot *t; u32 *mem, addr, used, seen; bool live; } net; static net W[NETS]; static s16 *net_at[9]; static u32 asks;
static float noise_at(float u, float v, int c)      // as a texture that repeats, u and v in texels
{
	u -= .5f; v -= .5f; int i = ifloor(u), j = ifloor(v); float a = u - i, b = v - j; int k = (i + 1) & 255, l = (j + 1) & 255; i &= 255; j &= 255;
#define NC(x, y) (float)map_noise[((y) * 256 + (x)) * 4 + c]
	return lerpf(lerpf(NC(i, j), NC(k, j), a), lerpf(NC(i, l), NC(k, l), a), b) / 255;
}
static void net_run(job *job_)
{
	net *q = (net *)job_; int l = q->l, ix = (int)(q->x + HALF), iz = (int)(q->z + HALF), d = l ? 1 : 2; float st = .5f * (float)(1 << l), A[SIDE + 4][SIDE + 4], K = ground_hs / 65535;
	for (int b = -2; b < SIDE + 2; b++) for (int a = -2; a < SIDE + 2; a++) {
		if (l) { A[b + 2][a + 2] = ground_h0 + K * H[clampi(iz + b * (1 << (l - 1)), 0, HN - 1) * HN + clampi(ix + a * (1 << (l - 1)), 0, HN - 1)]; continue; }
		int u = clampi(ix * 2 + a, 0, HN * 2 - 2), v = clampi(iz * 2 + b, 0, HN * 2 - 2), i = u >> 1, j = v >> 1, i1 = mini(i + (u & 1), HN - 1), j1 = mini(j + (v & 1), HN - 1); A[b + 2][a + 2] = ground_h0 + K * .25f * (float)(H[j * HN + i] + H[j * HN + i1] + H[j1 * HN + i] + H[j1 * HN + i1]);
	}
	// two rows of what lies on top: kerbs, holes and roughness, and two slow noises. A corner that moves goes to the one before it on the net twice as wide, which is in these rows too
	float T[2][SIDE], B[2][SIDE], M[2][SIDE], x0 = floorf((q->x + 1 + HALF) / 128) * 128 - HALF, z0 = floorf((q->z + 1 + HALF) / 128) * 128 - HALF;
	for (int b = 0; b < SIDE; b++) {
		u32 o[SIDE * 8], *w = o; float z = q->z + (float)b * st, *t = T[b & 1], *nb = B[b & 1], *nm = M[b & 1];
		for (int a = 0; a < SIDE; a++) {
			float x = q->x + (float)a * st, off = 1; t[a] = nb[a] = nm[a] = 0; if (l > 3) continue;
			if (q->t) { float u = (x - x0) * (508.0f / 128) + 1.5f, v = (z - z0) * (508.0f / 128) + 1.5f; int i = clampi((int)u, 0, 510), j = clampi((int)v, 0, 510); float a1 = u - (float)i, b1 = v - (float)j; const u8 *p = q->t->px + (j * 512 + i) * 4, *e = p + 2048;
#define BI2(c) lerpf(lerpf(p[c], p[c + 4], a1), lerpf(e[c], e[c + 4], a1), b1)
				t[a] = BI2(2) * (.30f / 255) - .13f; off = (1 - smooth(-.2f, .15f, (BI2(0) - 128) * .025f)) * (1 - smooth(-.2f, .2f, (BI2(1) - 128) * .025f)); }
			t[a] += relief(x, z) * off; if (l < 3) { nb[a] = noise_at(x * (256 / 178.0f), z * (256 / 178.0f), 0); nm[a] = noise_at(x * (256 / 103.0f), z * (256 / 103.0f), 1); }
		}
		for (int a = 0; a < SIDE; a++, w += 8) {
			int c = a & ~1, e = b & ~1; const float *r = A[b + 2] + a + 2, *s = A[e + 2] + c + 2, *t2 = T[0], *b2 = B[0], *m2 = M[0]; float k = 1 / (2 * (float)d * st), k2 = 1 / (4 * st);      // row b & ~1 is always an even one
			memcpy(w, r, 4); memcpy(w + 1, s, 4);
#define S16(v) ((u32)(u16)(s16)(clampf(v, -1, 1) * 32767))
#define U16(v) ((u32)(clampf(v, 0, 1) * 65535))
			w[2] = S16((r[d] - r[-d]) * k * .25f) | S16((A[b + 2 + d][a + 2] - A[b + 2 - d][a + 2]) * k * .25f) << 16; w[3] = S16((s[2] - s[-2]) * k2 * .25f) | S16((A[e + 4][c + 2] - A[e][c + 2]) * k2 * .25f) << 16;
			w[4] = S16(t[a] * 4) | S16(t2[c] * 4) << 16; w[5] = (u32)a | (u32)b << 8; w[6] = U16(nb[a]) | U16(b2[c]) << 16; w[7] = U16(nm[a]) | U16(m2[c]) << 16;
#undef S16
#undef U16
		}
		gpu_copy(q->mem + b * SIDE * 8, o, sizeof o);
	}
}
static void nets_open(void)
{
	u8 *m = gpu_alloc(NETS * NET_ROOM); for (int i = 0; i < NETS; i++) { W[i].j.run = net_run; W[i].at = W[i].heir = -1; W[i].mem = (u32 *)(m + i * NET_ROOM); W[i].addr = gpu_addr(W[i].mem); }
	for (int l = 0; l < 9; l++) { size_t n = (size_t)(256 >> l) * (size_t)(256 >> l); net_at[l] = big_alloc(n * 2); memset(net_at[l], 255, n * 2); }
}
static net *net_new(float x, float z, int l, int at, const slot *t)      // in the place of the one not asked for the longest, if no picture still being drawn needs it
{
	int f = -1; for (int i = 0; i < NETS; i++) { net *q = &W[i]; int s = job_state(&q->j); if (s == J_WAITING || s == J_RUNNING || q->seen >= asks || (q->used && gfx_done() < q->used)) continue; if (f < 0 || q->seen < W[f].seen) f = i; }
	if (f < 0) return NULL; net *q = &W[f]; if (q->at >= 0) { s16 *k = &net_at[q->l][q->at]; if (*k == f) *k = -1; else if (*k >= 0 && W[*k].heir == f) W[*k].heir = -1; if (q->heir >= 0) W[q->heir].seen = 0; }
	q->x = x; q->z = z; q->l = l; q->at = at; q->t = t; q->heir = -1; q->live = false; q->seen = asks; job_put(&q->j); return q;
}
static net *net_ask(float x, float z, int l)
{
	int at = ((int)(z + HALF) >> (4 + l)) * (256 >> l) + ((int)(x + HALF) >> (4 + l)); s16 *k = &net_at[l][at]; const slot *t = l > 3 ? NULL : tile_of(x + 1, z + 1);
	if (*k < 0) { net *q = net_new(x, z, l, at, t); if (q) *k = (s16)(q - W); return q; }
	net *q = &W[*k]; q->seen = asks; if (q->t || !t) return q;
	// drawn before the piece with its kerbs came: once the better one is ready it takes over
	if (q->heir < 0) { net *n = net_new(x, z, l, at, t); if (n) q->heir = (int)(n - W); return q; }
	net *n = &W[q->heir]; n->seen = asks; if (job_state(&n->j) != J_DONE) return q; q->seen = 0; q->at = q->heir = -1; *k = (s16)(n - W); return n;
}
static void nets_leave(const slot *s) { for (int i = 0; i < NETS; i++) if (W[i].t == s) { int k = job_state(&W[i].j); if (k == J_WAITING || k == J_RUNNING) job_now(&W[i].j); } }      // its memory gets another piece
bool nets_busy(void) { for (int i = 0; i < NETS; i++) { int k = job_state(&W[i].j); if (k == J_WAITING || k == J_RUNNING) return true; } return false; }
static void split(nodes *o, float x, float z, int l, v3 c)
{
	float s = (float)(16 << l); if (l > 0) { float dx = maxf(maxf(x - c.x, c.x - x - s), 0), dz = maxf(maxf(z - c.z, c.z - z - s), 0), r = (float)(16 << (l - 1)) * 2.1f * o->reach; if (dx * dx + dz * dz < r * r) { float h = s * .5f; split(o, x, z, l - 1, c); split(o, x + h, z, l - 1, c); split(o, x, z + h, l - 1, c); split(o, x + h, z + h, l - 1, c); return; } }
	if (o->k == N_OF(o->n)) return;
	node *n = &o->n[o->k++]; n->x = x; n->z = z; n->s = s; n->l = l; int m = l < 1 ? 1 : l, w = 128 >> (m - 1); float *q = mm_pyr[m][clampi((int)((z + HALF) / (float)(32 << (m - 1))), 0, w - 1) * w + clampi((int)((x + HALF) / (float)(32 << (m - 1))), 0, w - 1)]; n->lo = q[0] - 1; n->hi = q[1] + 1;
}
static tex flat_tile(void) { static tex t; if (!t) { u8 p[64]; for (int i = 0; i < 64; i += 4) { p[i] = p[i + 1] = 0; p[i + 2] = 110; p[i + 3] = 255; } t = tex_new(FMT_RGBA8, 4, 4, 1, TX_CLAMP, 0); tex_put(t, 0, 0, 4, p); tex_wrote(t); } return t; }      // no road and no path near
void terrain_draw(const view *v)
{
	if (fabsf(v->lod.x - sel_at.x) + fabsf(v->lod.z - sel_at.z) > .5f) { sel_at = v->lod; now.k = 0; now.reach = 1; split(&now, -HALF, -HALF, 8, v->lod); }
	gfx_state(ST_SOLID); gfx_bind(1, TX.noise); gfx_bind(2, TX.cover); gfx_bind(3, TX.tint); gfx_bind(4, TX.ga[4]); gfx_bind(5, TX.ga[5]); gfx_bind(7, TX.ga[3]);
	static struct { float key; int n, sh; net *w; } O[512]; int k = 0;
	for (int i = 0; i < now.k; i++) {
		const node *n = &now.n[i]; if (!box_in(v, V3(n->x, n->lo, n->z), V3(n->x + n->s, n->hi, n->z + n->s))) continue;
		float dx = maxf(maxf(n->x - v->lod.x, v->lod.x - n->x - n->s), 0), dz = maxf(maxf(n->z - v->lod.z, v->lod.z - n->z - n->s), 0), d = sqrtf(dx * dx + dz * dz); int sh = S_TERRAIN_FAR + (v->dark ? 1 : 0); const slot *t = tile_of(n->x + 1, n->z + 1);
		if (n->s <= 128 && d < 62) {
			int fl = 0; if (t) { int c = clampi((int)((n->x + HALF) / 16), 0, 255) & 7, r = clampi((int)((n->z + HALF) / 16), 0, 255) & 7, m = (int)(n->s / 16); for (int y = r; y < r + m; y++) for (int x = c; x < c + m; x++) fl |= t->flags[y * 8 + x]; }
			sh = (fl == 3 ? S_TERRAIN_BOTH : fl == 2 ? S_TERRAIN_TRACK : fl == 1 ? S_TERRAIN_ROAD : S_TERRAIN_OPEN) + (v->wet ? 1 : 0) + (v->dark ? 2 : 0);
		} else if (n->s <= 128 && d < 150 && t) sh = S_TERRAIN_MID + (v->dark ? 1 : 0);
		net *w = net_ask(n->x, n->z, n->l); if (!w) { static int said; if (!said++) log_line("PROBLEM: no room for a square of ground"); continue; } O[k].key = d; O[k].n = i; O[k].w = w; O[k++].sh = sh;
	}
	for (int i = 1; i < k; i++) { __typeof__(O[0]) t = O[i]; int j = i; while (j && O[j - 1].key > t.key) { O[j] = O[j - 1]; j--; } O[j] = t; }      // near first: what they hide costs nothing
	for (int i = 0; i < k; i++) {
		const node *n = &now.n[O[i].n]; net *w = O[i].w; if (!w->live) { job_now(&w->j); w->live = true; gpu_wrote(w->mem, NET_BYTES); } w->used = gfx_frame(); gfx_stream(0, w->addr, NET_BYTES); const slot *t = n->s <= 128 ? tile_of(n->x + 1, n->z + 1) : NULL; int s = O[i].sh; float x0 = floorf((n->x + 1 + HALF) / 128) * 128 - HALF, z0 = floorf((n->z + 1 + HALF) / 128) * 128 - HALF; bool near = s >= S_TERRAIN_OPEN && s < S_TERRAIN_MID, mid = s == S_TERRAIN_MID || s == S_TERRAIN_MID + 1;
		float D[8] = { n->x, n->z, n->s / GRID, (float)(16 << n->l) * 2.1f, x0, z0, 0, 0 }, Q[4] = { x0, z0, t ? 1 : 0, 0 }; gfx_use(s); gfx_bind(17, t ? t->t : flat_tile());
		int cx = clampi((int)((n->x + n->s * .5f + HALF) / 16), 0, 255), cz = clampi((int)((n->z + n->s * .5f + HALF) / 16), 0, 255), wf = 0, ws = 0, st = maxi(1, (int)(n->s / 16)); int bx = clampi((int)((n->x + HALF) / 16), 0, 255), bz = clampi((int)((n->z + HALF) / 16), 0, 255), sk = maxi(1, st / 4); (void)cx; (void)cz;
		for (int y = bz; y < bz + st; y += sk) for (int x = bx; x < bx + st; x += sk) { int q = wild[(y & 255) * 256 + (x & 255)]; wf += q == 1; ws += q == 2; }
		int e = ws > wf ? 7 : 6; gfx_bind(6, TX.ga[e]);
		if (near) { gfx_bind(8, TX.gn[4]); gfx_bind(9, TX.gn[e]); gfx_bind(10, TX.gn[3]); gfx_bind(18, TX.info); gfx_bind(19, TX.ga[0]); gfx_bind(22, TX.gn[0]); gfx_bind(23, TX.ga[1]); gfx_bind(24, TX.gn[1]); gfx_bind(25, TX.ga[2]); gfx_bind(26, TX.gn[2]); gfx_bind(27, TX.ga[8]); gfx_bind(28, TX.gn[8]); }
		else { gfx_bind(8, TX.roads); gfx_bind(9, TX.ga[1]); gfx_bind(10, TX.info); }
		(void)mid; gfx_vs(VS_D, D, 2); gfx_ps(PS_Q, Q, 1); gfx_draw_idx(grid_i, grid_n);
	}
}
// What will be drawn after the next metres, forward or back, is worked out before it is needed
static void nets_ahead(v3 p, bool wait)
{
	static v3 at = { 1e9f, 0, 0 }; if (!fresh && !wait && fabsf(p.x - at.x) + fabsf(p.z - at.z) < 2) return;
	at = p; fresh = false; asks++; static const float R[3] = { 1, 1.2f, .85f }; for (int r = 0; r < 3; r++) { soon.k = 0; soon.reach = R[r]; split(&soon, -HALF, -HALF, 8, p); for (int i = 0; i < soon.k; i++) net_ask(soon.n[i].x, soon.n[i].z, soon.n[i].l); }
	if (wait) for (int i = 0; i < NETS; i++) job_wait(&W[i].j);
}
// ---- land and town beyond the map
static u32 hz_v, hz_i, bx_v, bx_n; static int hz_n; typedef struct { int first, n; v3 lo, hi; } patch; static patch BP[64];
void horizon_open(void)
{
	u8 *d = load_all("horizon.bin", NULL); int m = (int)rd32(d), nb = (int)rd32(d + 4); const u8 *h = d + 12, *nm = h + m * m * 4, *f = nm + m * m * 4; u32 *v = big_alloc((size_t)(m * m) * 16);
	for (int j = 0; j < m; j++) for (int i = 0; i < m; i++) { int a = mini(i * 4, 767), b = mini(j * 4, 767), k = j * m + i; float x = a * 16.0f - 6136, z = b * 16.0f - 6136, y = rdf(h + k * 4); if (maxf(fabsf(x), fabsf(z)) < 2040) y -= 2.5f; float q[3] = { x, y, z }; memcpy(v + k * 4, q, 12); v[k * 4 + 3] = rd32(nm + k * 4); }
	u16 *ix = big_alloc((size_t)(m * m) * 12); int n = 0; for (int j = 0; j < m - 1; j++) for (int i = 0; i < m - 1; i++) { float x = i * 64.0f - 6136, z = j * 64.0f - 6136; if (x > -2040 && x < 1984 && z > -2040 && z < 1984) continue; u16 a = (u16)(j * m + i), t[6] = { a, (u16)(a + 1), (u16)(a + m), (u16)(a + 1), (u16)(a + m + 1), (u16)(a + m) }; memcpy(ix + n, t, 12); n += 6; }
	void *g = gpu_alloc((u32)(m * m) * 16); gpu_copy(g, v, (u32)(m * m) * 16); gpu_wrote(g, (u32)(m * m) * 16); hz_v = gpu_addr(g); g = gpu_alloc((u32)n * 2); gpu_copy(g, ix, (u32)n * 2); gpu_wrote(g, (u32)n * 2); hz_i = gpu_addr(g); hz_n = n; free(v); free(ix);
	float *o = big_alloc((size_t)nb * 32); int at = 0; for (int c = 0; c < 64; c++) { patch *p = &BP[c]; p->first = at; p->lo = V3(1e9f, 1e9f, 1e9f); p->hi = V3(-1e9f, -1e9f, -1e9f); for (int i = 0; i < nb; i++) { float b[8]; for (int k = 0; k < 8; k++) b[k] = rdf(f + i * 32 + k * 4); if (clampi((int)((b[0] + 6144) / 1536), 0, 7) + clampi((int)((b[2] + 6144) / 1536), 0, 7) * 8 != c) continue; float q[8] = { b[0], b[1], b[2], b[6], b[3], b[4], b[5], b[7] }; memcpy(o + at++ * 8, q, 32); float r = maxf(b[3], b[5]); p->lo = V3(minf(p->lo.x, b[0] - r), minf(p->lo.y, b[1]), minf(p->lo.z, b[2] - r)); p->hi = V3(maxf(p->hi.x, b[0] + r), maxf(p->hi.y, b[1] + b[4]), maxf(p->hi.z, b[2] + r)); } p->n = at - p->first; }
	g = gpu_alloc((u32)nb * 32); gpu_copy(g, o, (u32)nb * 32); gpu_wrote(g, (u32)nb * 32); bx_n = gpu_addr(g); free(o); free(d);
	u32 bv[36][2]; int c = 0; for (int face = 0; face < 6; face++) { int ax = face >> 1, s = face & 1 ? 1 : -1; if (face == 2) continue; static const int Q[6][2] = { { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, -1 }, { 1, 1 }, { -1, 1 } }; for (int k = 0; k < 6; k++) { int p[3], nn[3] = { 0, 0, 0 }; p[ax] = s; int u = Q[k][0], w = Q[k][1]; if (s < 0) { int t = u; u = w; w = t; } p[(ax + 1) % 3] = u; p[(ax + 2) % 3] = w; nn[ax] = s; bv[c][0] = (u32)(u8)(s8)(p[0] * 127) | (u32)(u8)(s8)(p[1] * 127) << 8 | (u32)(u8)(s8)(p[2] * 127) << 16; bv[c++][1] = (u32)(u8)(s8)(nn[0] * 127) | (u32)(u8)(s8)(nn[1] * 127) << 8 | (u32)(u8)(s8)(nn[2] * 127) << 16; } }
	for (int i = 0; i < c; i += 3) { u32 a = bv[i][0], b = bv[i][1]; bv[i][0] = bv[i + 1][0]; bv[i][1] = bv[i + 1][1]; bv[i + 1][0] = a; bv[i + 1][1] = b; }      // clockwise
	g = gpu_alloc(sizeof bv); gpu_copy(g, bv, sizeof bv); gpu_wrote(g, sizeof bv); bx_v = gpu_addr(g);
}
void horizon_draw(const view *v)
{
	gfx_state(ST_SOLID); gfx_use(DARKER(S_LAND)); gfx_bind(1, TX.noise); gfx_bind(2, TX.horizon); gfx_stream(0, hz_v, 193 * 193 * 16); gfx_draw_idx(hz_i, hz_n);
	gfx_use(DARKER(S_FAR_BOX)); gfx_stream(0, bx_v, 36 * 8); gfx_stream(1, bx_n, (u32)(BP[63].first + BP[63].n) * 32); for (int i = 0; i < 64; i++) if (BP[i].n && box_in(v, BP[i].lo, BP[i].hi)) gfx_draw_inst(30, BP[i].first, BP[i].n);
}
void view_planes(view *v, const m4 *m)
{
	for (int i = 0; i < 6; i++) { int r = i / 2; float s = i & 1 ? -1.0f : 1.0f, w = i == 4 ? 0.0f : 1.0f, p[4]; for (int k = 0; k < 4; k++) p[k] = m->c[k][3] * w + s * m->c[k][r]; float l = sqrtf(p[0] * p[0] + p[1] * p[1] + p[2] * p[2]) + 1e-12f; v->pl[i] = (v4){ p[0] / l, p[1] / l, p[2] / l, p[3] / l }; }
}
bool ball_in(const view *v, v3 c, float r) { for (int i = 0; i < 6; i++) { const v4 *p = &v->pl[i]; if (p->x * c.x + p->y * c.y + p->z * c.z + p->w < -r) return false; } return true; }
bool box_in(const view *v, v3 lo, v3 hi) { for (int i = 0; i < 6; i++) { const v4 *p = &v->pl[i]; if (p->x * (p->x > 0 ? hi.x : lo.x) + p->y * (p->y > 0 ? hi.y : lo.y) + p->z * (p->z > 0 ? hi.z : lo.z) + p->w < 0) return false; } return true; }
