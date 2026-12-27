// Trees: three detail levels as meshes, then flat pictures. Grass: three rings of clumps, placed by the workers.
#include "world.h"
float detail = 1;      // under 1 when the chip needs less to do: plants get simpler sooner
enum { VAR = 20, LV = 4, TREES = 60000 };
typedef struct { u32 v; int n; rep r; int tris; } mesh; typedef struct { float H, w, sc; mesh bark[LV], leaf[LV]; int layer; } species; static species K[VAR];
static float (*T)[6]; static int start[4097], n_trees; static u8 *varr, *white; static u32 far_at; static struct { int first, n; v3 lo, hi; } FB[256];
static const float BAND[4] = { 0, 22, 55, 115 }, SOFT[4] = { 0, 3, 7, 12 };
static u32 to_gpu(const void *d, u32 n) { void *p = gpu_alloc(n); gpu_copy(p, d, n); gpu_wrote(p, n); return gpu_addr(p); }
static void grass_open(void);
void plants_open(void)
{
	u8 *d = load_packed("plants.bin", NULL); const u8 *q = d + 8; if (rd32(d) != VAR || rd32(d + 4) != LV) die("plants.bin is of another version"); const u8 *tail = q + VAR * (20 + LV * 36); u32 nv = rd32(tail), ni = rd32(tail + 4); u32 *v = (u32 *)(tail + 8); u16 *ix = (u16 *)(v + nv * 5); swap32(v, nv * 5); swap16(ix, ni); u32 va = to_gpu(v, nv * 20); static const int COP[LV] = { 4, 8, 24, 24 };
	for (int s = 0; s < VAR; s++) { K[s].H = rdf(q); K[s].w = maxf(rdf(q + 4), rdf(q + 12)); K[s].sc = rdf(q + 16); q += 20; for (int l = 0; l < LV; l++, q += 36) { for (int b = 0; b < 2; b++) { const u8 *e = q + b * 16; mesh *m = b ? &K[s].leaf[l] : &K[s].bark[l]; int cnt = (int)rd32(e + 12); m->v = va + rd32(e) * 20; m->n = (int)rd32(e + 4); m->tris = cnt / 3; if (cnt) gfx_repeat(&m->r, ix + rd32(e + 8), cnt, COP[l]); } if (l == 0) K[s].layer = (int)rd32(q + 32); } }
	free(d); u32 size; d = load_all("trees.bin", &size); n_trees = (int)rd32(d); for (int i = 0; i < 4097; i++) start[i] = (int)rd32(d + 4 + i * 4); T = (void *)(d + 4 + 4097 * 4); swap32(T, (size_t)n_trees * 6); varr = big_alloc((size_t)n_trees); white = big_alloc((size_t)n_trees);
	for (int i = 0; i < n_trees; i++) { const float *t = T[i]; int kind = (int)t[5]; float c[4]; varr[i] = (u8)(kind * 2 + ((int)(t[4] * 100) & 1)); cover_at(t[0], t[2], c); white[i] = kind != 8 && kind != 9 && t[3] < 13 && c[0] < .2f && fractf(t[4] * 91.3f) < .62f; }
	u32 *f = big_alloc((size_t)n_trees * 24), *w = f; int at = 0;
	for (int k = 0; k < 256; k++) {
		int bx = (k & 15) * 4, bz = (k >> 4) * 4; FB[k].first = at; float lo = 1e9f, hi = -1e9f;
		for (int z = bz; z < bz + 4; z++) for (int i = start[z * 64 + bx]; i < start[z * 64 + bx + 4]; i++, w += 6, at++) { const float *t = T[i]; const species *s = &K[varr[i]]; float o[4] = { t[0], t[1] - .15f, t[2], t[3] * 1.06f }, wd = s->w * 2.3f * t[3] / s->H; memcpy(w, o, 16); w[4] = (u32)(fractf(t[4] * 37.7f) * 255) | (u32)(fractf(t[4] * 91.3f) * 255) << 8 | (u32)(fractf(t[4] / TAU) * 255) << 16 | (u32)varr[i] << 24; memcpy(w + 5, &wd, 4); lo = minf(lo, t[1]); hi = maxf(hi, t[1] + t[3] * 1.1f); }
		FB[k].n = at - FB[k].first; FB[k].lo = V3(bx * 64.0f - 2054, lo - 1, bz * 64.0f - 2054); FB[k].hi = V3(bx * 64.0f - 2048 + 262, hi + 1, bz * 64.0f - 2048 + 262);
	}
	far_at = to_gpu(f, (u32)n_trees * 24); free(f); grass_open();
}
// ---- the lists of one picture
typedef struct { float a[4], b[4]; } inst; enum { LIST = 1400 }; static struct { u8 v, l; u16 i; } L[LIST * 2]; static int nl; static inst out[LIST * 2];
static void collect(const view *v, float reach, int only)
{
	nl = 0; int i0 = clampi((int)((v->lod.x + 2048 - reach) / 64), 0, 63), i1 = clampi((int)((v->lod.x + 2048 + reach) / 64), 0, 63), j0 = clampi((int)((v->lod.z + 2048 - reach) / 64), 0, 63), j1 = clampi((int)((v->lod.z + 2048 + reach) / 64), 0, 63);
	for (int j = j0; j <= j1; j++) for (int i = start[j * 64 + i0]; i < start[j * 64 + i1 + 1]; i++) {
		const float *t = T[i]; float dx = t[0] - v->lod.x, dz = t[2] - v->lod.z, d2 = dx * dx + dz * dz; if (d2 > reach * reach) continue; const species *s = &K[varr[i]]; float h = t[3], r = maxf(h * .55f, s->w * h / s->H * 1.1f); if (!ball_in(v, V3(t[0], t[1] + h * .5f, t[2]), r)) continue;
		if (only >= 0) { if (nl < N_OF(L)) { L[nl].v = varr[i]; L[nl].l = (u8)only; L[nl++].i = (u16)i; } continue; }
		float d = sqrtf(d2); for (int l = 0; l < 3; l++) if (d > (BAND[l] * detail) - SOFT[l] - .2f && d < (BAND[l + 1] * detail) + .2f && nl < N_OF(L)) { L[nl].v = varr[i]; L[nl].l = (u8)l; L[nl++].i = (u16)i; }
	}
}
static u32 lists(int cnt[LV][VAR], int first[LV][VAR])
{
	memset(cnt, 0, sizeof(int) * LV * VAR); for (int i = 0; i < nl; i++) cnt[L[i].l][L[i].v]++; int at = 0, w[LV][VAR]; for (int l = 0; l < LV; l++) for (int v = 0; v < VAR; v++) { first[l][v] = w[l][v] = at; at += cnt[l][v]; }
	for (int i = 0; i < nl; i++) { const float *t = T[L[i].i]; const species *s = &K[L[i].v]; float c = fractf(t[4] * 37.7f), d = fractf(t[4] * 91.3f); inst *o = &out[w[L[i].l][L[i].v]++]; *o = (inst){ { t[0], t[1] - .12f, t[2], t[3] / s->H * (.97f + .06f * c) }, { cosf(t[4]), sinf(t[4]), white[L[i].i] ? -c - .001f : c + .001f, d } }; }
	return at ? dyn_put(out, (u32)at * sizeof(inst)) : 0;
}
void trees_draw(const view *v)
{
	static int cnt[LV][VAR], first[LV][VAR]; collect(v, (BAND[3] * detail) + 1, -1); u32 a = lists(cnt, first); if (!a) return;
	gfx_bind(3, TX.noise);
	for (int pass = 0; pass < 2; pass++) {
		gfx_state(pass ? ST_ZTEST | ST_ZWRITE : ST_SOLID); gfx_use(DARKER(pass ? S_LEAF : S_BARK)); if (pass) { gfx_bind(1, TX.leaf_a); gfx_bind(2, TX.leaf_n); }
		for (int l = 0; l < 3; l++) for (int s = 0; s < VAR; s++) {
			int n = cnt[l][s]; const mesh *m = pass ? &K[s].leaf[l] : &K[s].bark[l]; if (!n || !m->n) continue; float D[8] = { K[s].sc, (BAND[l] * detail), (BAND[l + 1] * detail), l == 2 ? SOFT[3] : SOFT[l + 1], l ? 0 : 999, 0, 0, 0 }; if (l) D[4] = 0; gfx_vs(VS_D, D, 2); if (!pass) { gfx_bind(1, TX.ka[K[s].layer]); gfx_bind(2, TX.kn[K[s].layer]); }
			gfx_stream(0, m->v, (u32)m->n * 20); gfx_stream(1, a + (u32)first[l][s] * 32, (u32)n * 32); gfx_draw_rep(&m->r, 0, n);
		}
	}
}
void trees_far(const view *v)
{
	gfx_state(ST_ZTEST | ST_ZWRITE); gfx_use(DARKER(S_FAR_TREE)); gfx_bind(1, TX.imp_a); gfx_bind(2, TX.imp_n); gfx_bind(3, TX.noise); float D[4] = { (BAND[3] * detail), SOFT[3], 0, 0 }; gfx_vs(VS_D, D, 1); gfx_stream(0, far_at, (u32)n_trees * 24); static struct { float d; int k; } O[256]; int n = 0;
	for (int k = 0; k < 256; k++) { if (!FB[k].n || !box_in(v, FB[k].lo, FB[k].hi)) continue; float dx = maxf(maxf(FB[k].lo.x - v->lod.x, v->lod.x - FB[k].hi.x), 0), dz = maxf(maxf(FB[k].lo.z - v->lod.z, v->lod.z - FB[k].hi.z), 0), d = dx * dx + dz * dz; if (d > 2600.0f * 2600) continue; int i = n++; while (i && O[i - 1].d > d) { O[i] = O[i - 1]; i--; } O[i].d = d; O[i].k = k; }
	for (int i = 0; i < n; i++) gfx_draw_inst(6, FB[O[i].k].first, FB[O[i].k].n);
}
void trees_shadow(const view *v, float reach)
{
	if (reach > 100) { gfx_use(S_D_FAR_TREE); gfx_bind(1, TX.imp_a); gfx_stream(0, far_at, (u32)n_trees * 24); for (int k = 0; k < 256; k++) if (FB[k].n && box_in(v, FB[k].lo, FB[k].hi)) gfx_draw_inst(6, FB[k].first, FB[k].n); return; }
	static int cnt[LV][VAR], first[LV][VAR]; collect(v, reach + 26, 3); u32 a = lists(cnt, first); if (!a) return; gfx_use(S_D_TREE);
	for (int s = 0; s < VAR; s++) for (int b = 0; b < 2; b++) { int n = cnt[3][s]; const mesh *m = b ? &K[s].leaf[3] : &K[s].bark[3]; if (!n || !m->n) continue; float D[4] = { K[s].sc, 0, 0, 0 }; gfx_vs(VS_D, D, 1); gfx_stream(0, m->v, (u32)m->n * 20); gfx_stream(1, a + (u32)first[3][s] * 32, (u32)n * 32); gfx_draw_rep(&m->r, 0, n); }
}
int trees_posts(float x, float z, float r, post *o, int max)
{
	int n = 0, i0 = clampi((int)((x + 2048 - r) / 64), 0, 63), i1 = clampi((int)((x + 2048 + r) / 64), 0, 63); for (int j = clampi((int)((z + 2048 - r) / 64), 0, 63); j <= clampi((int)((z + 2048 + r) / 64), 0, 63); j++) for (int i = start[j * 64 + i0]; i < start[j * 64 + i1 + 1] && n < max; i++) { const float *t = T[i]; if (fabsf(t[0] - x) < r && fabsf(t[2] - z) < r && (int)t[5] != 8) o[n++] = (post){ t[0], t[2], .02f * t[3] }; }
	return n;
}
// ---- grass
enum { CELLS = 280, CLUMPS = 620 }; static const struct { float cell, near, far; int n; float size, soft; int cards; } RING[3] = { { 8, 0, 17, 620, 1, 3, 3 }, { 16, 17, 46, 560, 1.45f, 8, 2 }, { 32, 46, 105, 620, 2.3f, 8, 1 } };
typedef struct { job j; int ring, x, z, n; bool used, live, again; float y, lo, hi; u32 *mem, addr, idle; } cell; static cell C[CELLS]; static u32 cl_v[3]; static rep cl_i[3]; static v3 gr_at = { 1e9f, 0, 0 }; static bool gr_more;
static void grow(job *j)
{
	cell *c = (cell *)j; float s = RING[c->ring].cell, x0 = c->x * s, z0 = c->z * s; rng r = { hash2(c->x * 3 + c->ring, c->z * 7 + 5) | 1 }; int g = (int)ceilf(sqrtf((float)RING[c->ring].n)), n = 0; u32 o[4 * 64]; int k = 0; float sk = RING[c->ring].size; c->y = base_height(x0 + s * .5f, z0 + s * .5f); c->lo = 1e9f; c->hi = -1e9f; c->again = false;
	for (int i = 0; i < RING[c->ring].n; i++) {
		float x = x0 + ((float)(i % g) + rnd(&r)) / g * s, z = z0 + ((float)(i / g) + rnd(&r)) / g * s, q0 = rnd(&r), q1 = rnd(&r), q2 = rnd(&r), q3 = rnd(&r); if (maxf(fabsf(x), fabsf(z)) > 2040) continue;
		float cov[4], dp, du, m; cover_at(x, z, cov); if (!tile_at(x, z, &dp, &du, &m)) { c->again = true; continue; }
		float big = vnoise2(x * .045f, z * .045f), mid = vnoise2(x * .31f + 40, z * .31f), e = -maxf(dp, du), gw = smooth(.02f, .9f, e + (mid - .5f) * .5f); if (gw <= 0) continue;
		float p = gw * (1 - cov[1] * .85f) * (1 - smooth(.35f, .8f, cov[0]) * .86f) * (1 - smooth(.25f, .9f, cov[2]) * .72f) * (.35f + .95f * smooth(.22f, .6f, mid * .6f + big * .5f)); if (p < .01f || q0 > p) continue;
		float dry = clampf(.98f - cov[3] * 1.1f + (big - .5f) * .7f + (mid - .5f) * .25f, 0, 1); int kind = q1 < lerpf(.86f, .18f, dry) ? 10 : 11; float hh = lerpf(.20f, .52f, gw * (.3f + .7f * big)) * lerpf(.75f, 1.35f, q2);
		if (q3 > .965f) kind = q2 > .5f ? 12 : 14; else if (q3 > .90f) { kind = q2 > .5f ? 13 : 15; hh *= .95f; }
		if (kind == 11) hh *= 1.45f; hh *= lerpf(1, .45f, smooth(.2f, .7f, cov[2])); if (cov[0] > .5f) hh *= .8f;
		float a = q2 * 6.28f + q0 * 40, wd = lerpf(.62f, .95f, q1) * (.55f + .45f * hh * sk / .4f) * lerpf(1, sk, .75f) / sk, off = (1 - smooth(-.2f, .15f, dp)) * (1 - smooth(-.2f, .2f, du)); gnd gd; (void)off; ground_probe(x, z, &gd); float y = gd.h - .02f, st[3]; tint_at(x, z, st);
		for (int i2 = 0; i2 < 3; i2++) st[i2] *= st[i2]; float l = maxf(st[0] * .3f + st[1] * .6f + st[2] * .1f, .02f), t[3], f = lerpf(.78f, 1.22f, big * .5f + q0 * .5f), w = dry * .6f, fo = smooth(.35f, .8f, cov[0]); static const float W1[3] = { 1.12f, 1.02f, .72f }, W2[3] = { .70f, .74f, .70f }, W3[3] = { 1.03f, .98f, 1 };
		for (int i2 = 0; i2 < 3; i2++) t[i2] = lerpf(1, st[i2] / l, .45f) * f * lerpf(1, W1[i2], w) * lerpf(1, W2[i2], fo);
		float ls = t[0] * .3f + t[1] * .6f + t[2] * .1f; for (int i2 = 0; i2 < 3; i2++) t[i2] = clampf(lerpf(ls, t[i2], .9f) * W3[i2] / 1.6f, 0, 1);
		c->lo = minf(c->lo, y); c->hi = maxf(c->hi, y); float h = s * .5f; int kb = kind + (fractf(q3 * 57) > .5f ? 64 : 0);
#define S16(v) ((u32)(u16)(s16)(clampf(v, -1, 1) * 32767))
#define S8_(v) ((u32)(u8)(s8)(clampf(v, -1, 1) * 127))
		o[k++] = S16((x - x0 - h) / h) | S16((y - c->y) / 8) << 16; o[k++] = S16((z - z0 - h) / h) | S16(minf(hh, 1.6f) / .8f - 1) << 16; o[k++] = (u32)(t[0] * 255) | (u32)(t[1] * 255) << 8 | (u32)(t[2] * 255) << 16 | (u32)kb << 24; o[k++] = S8_(cosf(a)) | S8_(sinf(a)) << 8 | S8_(minf(wd / 1.6f, 1)) << 16;
		if (++n % 64 == 0) { gpu_copy(c->mem + (n - 64) * 4, o, sizeof o); k = 0; }
	}
	if (k) gpu_copy(c->mem + (n & ~63) * 4, o, (u32)k * 4); c->n = n;
}
static void grass_open(void)
{
	for (int q = 0; q < 3; q++) {
		int cards = RING[q].cards, nv = 0, ni = 0; struct { float p[4]; u32 n; } v[18]; u16 ix[36];
		for (int k = 0; k < cards; k++) { float a = PI * k / cards + .3f, dx = cosf(a), dz = sinf(a), nx = -dz, nz = dx, ox = .10f * (k - (cards - 1) * .5f); u16 b = (u16)nv; for (int j = 0; j < 3; j++) for (int s = 0; s < 2; s++) { float y = j * .5f, f = y * y * .12f + ox; v[nv].p[0] = dx * (s - .5f) + nx * f; v[nv].p[1] = y; v[nv].p[2] = dz * (s - .5f) + nz * f; v[nv].p[3] = 0; v[nv++].n = S8_(nx) | S8_(nz) << 16 | (s ? 127u << 24 : 0); } const u16 t[12] = { b, (u16)(b + 1), (u16)(b + 2), (u16)(b + 1), (u16)(b + 3), (u16)(b + 2), (u16)(b + 2), (u16)(b + 3), (u16)(b + 4), (u16)(b + 3), (u16)(b + 5), (u16)(b + 4) }; memcpy(ix + ni, t, 24); ni += 12; }
		cl_v[q] = to_gpu(v, (u32)nv * 20); gfx_repeat(&cl_i[q], ix, ni, 128);
	}
	u8 *m = gpu_alloc(CELLS * CLUMPS * 16); for (int i = 0; i < CELLS; i++) { C[i].mem = (u32 *)(m + i * CLUMPS * 16); C[i].addr = gpu_addr(m) + (u32)i * CLUMPS * 16; C[i].j.run = grow; }
}
static float cell_near(const cell *c, v3 p) { float s = RING[c->ring].cell, dx = maxf(maxf(c->x * s - p.x, p.x - c->x * s - s), 0), dz = maxf(maxf(c->z * s - p.z, p.z - c->z * s - s), 0); return sqrtf(dx * dx + dz * dz); }
static float cell_far(const cell *c, v3 p) { float s = RING[c->ring].cell, dx = maxf(fabsf(c->x * s - p.x), fabsf(c->x * s + s - p.x)), dz = maxf(fabsf(c->z * s - p.z), fabsf(c->z * s + s - p.z)); return sqrtf(dx * dx + dz * dz); }
bool grass_busy(void) { for (int i = 0; i < CELLS; i++) if (C[i].used && !C[i].live) return true; return gr_more; }
void grass_stream(v3 p, bool wait)
{
	int way = 0; for (int i = 0; i < CELLS; i++) { cell *c = &C[i]; if (!c->used) continue; if (!c->live) { if (wait) job_wait(&c->j); if (job_state(&c->j) == J_DONE) { c->live = true; gpu_wrote(c->mem, (u32)c->n * 16); } else { way++; continue; } } if (cell_near(c, p) > RING[c->ring].far + 10 || cell_far(c, p) < RING[c->ring].near - 20 || (c->again && !ground_busy())) { c->used = false; c->idle = gfx_frame(); gr_more = true; } }
	if (!gr_more && !wait && fabsf(p.x - gr_at.x) + fabsf(p.z - gr_at.z) < 1.5f) return;
	gr_at = p; gr_more = false; if (way > 24 && !wait) { gr_more = true; return; }
	for (int q = 0; q < 3; q++) {
		float s = RING[q].cell; int r = (int)ceilf((RING[q].far + 7) / s), cx = ifloor(p.x / s), cz = ifloor(p.z / s);
		for (int z = cz - r; z <= cz + r; z++) for (int x = cx - r; x <= cx + r; x++) {
			cell t = { .ring = q, .x = x, .z = z }; if (cell_near(&t, p) > RING[q].far + 6 || cell_far(&t, p) < RING[q].near - 14) continue; int f = -1; bool have = false; for (int i = 0; i < CELLS; i++) { if (C[i].used) { if (C[i].ring == q && C[i].x == x && C[i].z == z) { have = true; break; } } else if (f < 0 && (wait || !C[i].idle || gfx_done() >= C[i].idle)) f = i; }
			if (have) continue;
			if (f < 0 || way > 40) { gr_more = true; if (!wait) return; if (f < 0) continue; } cell *c = &C[f]; c->ring = q; c->x = x; c->z = z; c->used = true; c->live = false; c->n = 0; way++; job_put(&c->j);
		}
	}
	if (wait) for (int i = 0; i < CELLS; i++) if (C[i].used && !C[i].live) { job_wait(&C[i].j); C[i].live = true; gpu_wrote(C[i].mem, (u32)C[i].n * 16); }
}
void grass_draw(const view *v)
{
	gfx_state(ST_ZTEST | ST_ZWRITE); gfx_use(DARKER(S_GRASS)); gfx_bind(1, TX.leaf_a); gfx_bind(3, TX.noise);
	for (int q = 0; q < 3; q++) { gfx_stream(0, cl_v[q], (u32)RING[q].cards * 6 * 20); for (int i = 0; i < CELLS; i++) {
		const cell *c = &C[i]; if (!c->used || !c->live || !c->n || c->ring != q) continue; float s = RING[q].cell, x = c->x * s, z = c->z * s; if (!box_in(v, V3(x - .5f, c->lo - .2f, z - .5f), V3(x + s + .5f, c->hi + 1.6f, z + s + .5f)) || cell_near(c, v->lod) > RING[q].far * (q == 2 ? detail : 1) || cell_far(c, v->lod) < RING[q].near - RING[q].soft) continue;
		float D[12] = { x + s * .5f, c->y, z + s * .5f, s * .5f, RING[q].near, RING[q].soft, RING[q].far * (q == 2 ? detail : 1), RING[q].soft, q ? 0 : 999, 1, RING[q].size, 0 }; gfx_vs(VS_D, D, 3); gfx_stream(1, c->addr, (u32)c->n * 16); gfx_draw_rep(&cl_i[q], 0, c->n); } }
}
