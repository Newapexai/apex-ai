// Poles, lamps, signs, shelters, wells and the wires between the poles.
#include "world.h"
enum { POLE, POLE_LAMP, LAMP_CITY, LAMP_DOUBLE, GIVE, MAIN, CROSS, S30, S50, S90, TOWN, STOP, SHELTER, BENCH, BIN, CONTAINER, WELL, CRUCIFIX, TOWER, SIGNAL, KM, CURVE, GUARD, SBUS, DELIN, STREET, KINDS, FEW = 5200 };
static const float REACH[KINDS] = { 650, 650, 650, 220, 220, 220, 220, 220, 220, 220, 400, 220, 500, 160, 220, 350, 400, 400, 2600, 220, 220, 220, 220, 220, 260, 220 }, RADIUS[KINDS] = { .14f, .14f, .17f, .045f, .045f, .045f, .045f, .045f, .045f, .045f, .045f, .045f, .6f, .35f, .045f, .6f, .68f, .55f, 1.6f, .045f, .045f, .045f, .045f, .045f, .06f, .045f };
static struct { float rad; int nr; struct { int sh, key; u32 v; int nv; rep r; } r[5]; } M[KINDS]; static float (*D_)[6]; static int np, first[257]; static float (*lamp)[4]; static int n_lamps; static post *sol; static int s0[128 * 128 + 1]; static u32 wire_at; static struct { int first, n; v3 lo, hi; } W[256];
static float rnd_of(const float *d) { return fposmod(d[1] * .731f + d[3] * .417f, 1); }
static u32 to_gpu(const void *d, u32 n) { void *p = gpu_alloc(n); gpu_copy(p, d, n); gpu_wrote(p, n); return gpu_addr(p); }
static int solid_of(const float *d, post *o)
{
	int k = (int)d[0]; if (!M[k].nr) return 0; if (k != SHELTER && k != CONTAINER) { o[0] = (post){ d[1], d[3], RADIUS[k] }; return 1; }
	static const float U[2][3] = { { -1.7f, 0, 1.7f }, { -1.6f, -.1f, 1.4f } }; for (int i = 0; i < 3; i++) { float u = U[k == CONTAINER][i], w = k == SHELTER ? .75f : 0, c = cosf(d[4]), s = sinf(d[4]); o[i] = (post){ d[1] + c * u + s * w, d[3] + c * w - s * u, k == SHELTER && u != 0 ? .12f : .6f }; } return 3;
}
void props_open(void)
{
	u8 *d = load_packed("propmesh.bin", NULL); const u8 *q = d + 4; int n = (int)rd32(d); if (n != KINDS) die("propmesh.bin is of another version"); const u8 *e = q; for (int i = 0; i < n; i++) e += 8 + (int)rd32(e + 4) * 24;
	u32 nv = rd32(e), ni = rd32(e + 4); u32 *v = (u32 *)(e + 8); u16 *ix = (u16 *)(v + nv * 6); swap32(v, nv * 6); swap16(ix, ni); u32 va = to_gpu(v, nv * 24);
	for (int i = 0; i < n; i++) { M[i].rad = rdf(q); M[i].nr = (int)rd32(q + 4); q += 8; if (M[i].nr > 5) die("props"); for (int k = 0; k < M[i].nr; k++, q += 24) { M[i].r[k].sh = (int)rd32(q); M[i].r[k].key = (int)rd32(q + 4); M[i].r[k].v = va + rd32(q + 8) * 24; M[i].r[k].nv = (int)rd32(q + 12); gfx_repeat(&M[i].r[k].r, ix + rd32(q + 16), (int)rd32(q + 20), 16); } }
	free(d); d = load_all("props.bin", NULL); np = (int)rd32(d); int nw = (int)rd32(d + 4); float *a = (float *)(d + 8), *w = a + np * 6; swap32(a, (size_t)(np * 6 + nw * 7)); D_ = big_alloc((size_t)np * 24); lamp = big_alloc((size_t)np * 16); int at = 0;
	for (int k = 0; k < 256; k++) { first[k] = at; for (int i = 0; i < np; i++) if (clampi((int)((a[i * 6 + 1] + 2048) / 256), 0, 15) + clampi((int)((a[i * 6 + 3] + 2048) / 256), 0, 15) * 16 == k) memcpy(D_[at++], a + i * 6, 24); } first[256] = at;
	for (int i = 0; i < np; i++) { const float *p = D_[i]; int k = (int)p[0]; float r = rnd_of(p); if ((k != POLE_LAMP && k != LAMP_CITY) || r < .06f) continue; float y = k == POLE_LAMP ? 8.3f : 8.85f, z = k == POLE_LAMP ? -1.72f : -1.95f; float *l = lamp[n_lamps++]; l[0] = p[1] + sinf(p[4]) * z; l[1] = p[2] + y; l[2] = p[3] + cosf(p[4]) * z; l[3] = k == POLE_LAMP && r < .55f ? 1 : 0; }
	int *cnt = calloc(128 * 128, sizeof(int)); post o[3]; int tot = 0; for (int pass = 0; pass < 2; pass++) { for (int i = 0; i < np; i++) { int m = solid_of(D_[i], o); for (int u = 0; u < m; u++) { int c = clampi((int)((o[u].x + 2048) / 32), 0, 127) + clampi((int)((o[u].z + 2048) / 32), 0, 127) * 128; if (pass) sol[s0[c] + cnt[c]] = o[u]; cnt[c]++; tot++; } } if (!pass) { int s = 0; for (int c = 0; c < 128 * 128; c++) { s0[c] = s; s += cnt[c]; cnt[c] = 0; } s0[128 * 128] = s; sol = big_alloc((size_t)tot * sizeof(post)); } } free(cnt);
	float *g = big_alloc((size_t)nw * 4 * 32); at = 0;
	for (int k = 0; k < 256; k++) { W[k].first = at; v3 lo = V3(1e9f, 1e9f, 1e9f), hi = V3(-1e9f, -1e9f, -1e9f); for (int i = 0; i < nw; i++) {
		const float *u = w + i * 7; if (clampi((int)((u[0] + 2048) / 256), 0, 15) + clampi((int)((u[2] + 2048) / 256), 0, 15) * 16 != k) continue; bool line = u[6] > 2; float up = line ? .72f : 0; v3 p = V3(u[0], u[1] + up, u[2]), e2 = V3(u[3], u[4] + up, u[5]), dd = sub(e2, p); float sag = len(dd) * (line ? .022f : .045f) + .05f; static const float SD[4] = { -.58f, -.2f, .2f, .58f };
		for (int s = 0; s < (line ? 4 : 1); s++) { float sd = line ? SD[s] : 0, sg = sag * (1 + .12f * sinf(p.x + sd * 9)); float t[8] = { p.x, p.y, p.z, sd, dd.x, dd.y, dd.z, line ? -sg : sg }; memcpy(g + at++ * 8, t, 32); }
		lo = V3(minf(lo.x, minf(p.x, e2.x)), minf(lo.y, minf(p.y, e2.y)), minf(lo.z, minf(p.z, e2.z))); hi = V3(maxf(hi.x, maxf(p.x, e2.x)), maxf(hi.y, maxf(p.y, e2.y)), maxf(hi.z, maxf(p.z, e2.z))); }
		W[k].n = at - W[k].first; W[k].lo = sub(lo, V3(1, 3, 1)); W[k].hi = add(hi, V3(1, 1, 1)); }
	wire_at = to_gpu(g, (u32)at * 32); free(g); free(d);
}
static int cnt[KINDS]; static float I[KINDS][400][8]; static u32 at[KINDS];
static void collect(const view *v, float cap)
{
	memset(cnt, 0, sizeof cnt); for (int c = 0; c < 256; c++) {
		if (first[c] == first[c + 1]) continue; float x = (c & 15) * 256.0f - 2048, z = (c >> 4) * 256.0f - 2048, dx = maxf(maxf(x - v->lod.x, v->lod.x - x - 256), 0), dz = maxf(maxf(z - v->lod.z, v->lod.z - z - 256), 0), d = sqrtf(dx * dx + dz * dz); if (d > minf(cap, 2600)) continue;
		for (int i = first[c]; i < first[c + 1]; i++) { const float *p = D_[i]; int k = (int)p[0]; float r = minf(REACH[k], cap); if (d > r || !M[k].nr || cnt[k] == 400) continue; dx = p[1] - v->lod.x; dz = p[3] - v->lod.z; if (dx * dx + dz * dz > r * r || !ball_in(v, V3(p[1], p[2] + M[k].rad * .5f, p[3]), M[k].rad)) continue; float q = rnd_of(p), *o = I[k][cnt[k]++]; o[0] = p[1]; o[1] = p[2]; o[2] = p[3]; o[3] = p[4]; o[4] = p[5]; o[5] = q; o[6] = k == POLE_LAMP && q < .55f; o[7] = 0; }
	}
}
// All kinds' lists in one piece, written before the first draw
static bool lists(void)
{
	static float all[KINDS * 400][8]; int n = 0; for (int k = 0; k < KINDS; k++) { at[k] = (u32)n * 32; memcpy(all[n], I[k], (size_t)cnt[k] * 32); n += cnt[k]; }
	u32 a = n ? dyn_put(all, (u32)n * 32) : 0; for (int k = 0; k < KINDS; k++) at[k] = a && cnt[k] ? a + at[k] : 0; return a != 0;
}
void props_draw(const view *v)
{
	collect(v, 9999); if (!lists()) return; float D[4] = { 0, 0, 0, 32 }; gfx_bind(1, TX.noise); gfx_bind(16, TX.height); gfx_state(ST_ZTEST | ST_ZWRITE);
	static const int SH[3] = { S_WALL_INST, S_SIGN, S_LAMP_HEAD };
	for (int s = 0; s < 3; s++) { gfx_use(DARKER(SH[s])); gfx_vs(VS_D, D, 1); if (s == 1) { gfx_bind(2, TX.signs); gfx_bind(3, TX.names); } for (int k = 0; k < KINDS; k++) if (at[k]) for (int i = 0; i < M[k].nr; i++) { if (M[k].r[i].sh != s) continue; if (!s) { gfx_bind(2, TX.ba[M[k].r[i].key]); gfx_bind(3, TX.bn[M[k].r[i].key]); } gfx_stream(0, M[k].r[i].v, (u32)M[k].r[i].nv * 24); gfx_stream(1, at[k], (u32)cnt[k] * 32); gfx_draw_rep(&M[k].r[i].r, 0, cnt[k]); } }
}
void props_shadow(const view *v, float reach)
{
	collect(v, reach + 12); if (!lists()) return; float D[4] = { 0, 0, 0, 32 }; gfx_use(S_D_WALL_INST); gfx_vs(VS_D, D, 1); for (int k = 0; k < KINDS; k++) { if (!at[k]) continue; gfx_stream(1, at[k], (u32)cnt[k] * 32); for (int i = 0; i < M[k].nr; i++) { gfx_stream(0, M[k].r[i].v, (u32)M[k].r[i].nv * 24); gfx_draw_rep(&M[k].r[i].r, 0, cnt[k]); } }
}
void wires_draw(const view *v, const float colour[4])
{
	gfx_state(ST_ZTEST | ST_ALPHA); gfx_use(S_WIRE); gfx_ps(PS_Q, colour, 1); gfx_stream(0, wire_at, (u32)(W[255].first + W[255].n) * 32); for (int k = 0; k < 256; k++) { if (!W[k].n || !box_in(v, W[k].lo, W[k].hi)) continue; float dx = maxf(maxf(W[k].lo.x - v->lod.x, v->lod.x - W[k].hi.x), 0), dz = maxf(maxf(W[k].lo.z - v->lod.z, v->lod.z - W[k].hi.z), 0); if (dx * dx + dz * dz < 420.0f * 420) gfx_draw_inst(84, W[k].first, W[k].n); }
}
void glows_draw(const view *v, float night)
{
	static float g[700][8]; int n = 0; if (night < .05f) return;
	for (int i = 0; i < n_lamps && n < 700; i++) { const float *l = lamp[i]; float dx = l[0] - v->eye.x, dz = l[2] - v->eye.z, d = sqrtf(dx * dx + dz * dz); if (d > 900 || !ball_in(v, V3(l[0], l[1], l[2]), 3)) continue; float a = night * .55f * (1 - smooth(600, 900, d)), *o = g[n++]; bool w = l[3] > .5f; o[0] = l[0]; o[1] = l[1] - .05f; o[2] = l[2]; o[3] = 1.0f; o[4] = 1; o[5] = w ? .60f : .88f; o[6] = w ? .28f : .70f; o[7] = a; }
	if (!n) return; u32 a = dyn_put(g, (u32)n * 32); if (!a) return; gfx_state(ST_ZTEST | ST_ADD); gfx_use(S_GLOW); gfx_stream(0, a, (u32)n * 32); gfx_draw_inst(6, 0, n);
}
int props_posts(float x, float z, float r, post *o, int max)
{
	int n = 0, i0 = clampi((int)((x + 2048 - r) / 32), 0, 127), i1 = clampi((int)((x + 2048 + r) / 32), 0, 127); for (int j = clampi((int)((z + 2048 - r) / 32), 0, 127); j <= clampi((int)((z + 2048 + r) / 32), 0, 127); j++) for (int i = s0[j * 128 + i0]; i < s0[j * 128 + i1 + 1] && n < max; i++) if (fabsf(sol[i].x - x) < r && fabsf(sol[i].z - z) < r) o[n++] = sol[i];
	return n;
}
