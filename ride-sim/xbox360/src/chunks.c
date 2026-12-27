// Buildings, fences, kerbs and road paint in 128 m squares: full detail nearby, a light version further out. Workers read and unpack them.
#include "world.h"
enum { CN = 32, HEAP = 60 << 20, UNIT = 256, MAX_R = 40 }; static const float NEAR_D = 128, FAR_D = 1300;
typedef struct { int key, first, n; u32 v0; int nv; } range;
typedef struct part { job j; int k, near, state; u32 at, len, raw; u32 mem, bytes; v3 c, lo, hi; int nr[4], r0[4]; range r[MAX_R]; wall *walls; float *wall_h; int n_walls; u32 idx; } part;      // state 0 on its way, 2 shown
static part *P[1024][2]; static u32 ix[1024][2][4]; static file *cf; static u8 *heap; static u32 stamp = 1; static bool more = true; static v3 seen = { 1e9f, 0, 0 };
// ---- one big piece of the chip's memory, handed out in units
typedef struct { u32 a, n; } hole; static hole *HO; static int nh; static pthread_mutex_t hm = PTHREAD_MUTEX_INITIALIZER; typedef struct { u32 a, n, frame; } late; static late LA[256]; static int nl; static u32 free_units;
static u32 heap_get(u32 bytes) { u32 n = (bytes + UNIT - 1) / UNIT, r = 0; pthread_mutex_lock(&hm); int best = -1; for (int i = 0; i < nh; i++) if (HO[i].n >= n && (best < 0 || HO[i].n < HO[best].n)) best = i; if (best >= 0) { r = HO[best].a; HO[best].a += n; HO[best].n -= n; free_units -= n; if (!HO[best].n) { memmove(HO + best, HO + best + 1, (size_t)(nh - best - 1) * sizeof *HO); nh--; } } pthread_mutex_unlock(&hm); return r; }
static void heap_put(u32 a, u32 bytes)
{
	u32 n = (bytes + UNIT - 1) / UNIT; if (!a) return; pthread_mutex_lock(&hm); free_units += n; int i = 0; while (i < nh && HO[i].a < a) i++;
	bool l = i && HO[i - 1].a + HO[i - 1].n == a, r = i < nh && a + n == HO[i].a; if (l && r) { HO[i - 1].n += n + HO[i].n; memmove(HO + i, HO + i + 1, (size_t)(nh - i - 1) * sizeof *HO); nh--; } else if (l) HO[i - 1].n += n; else if (r) { HO[i].a = a; HO[i].n += n; } else { if (nh == 1000) die("the building memory is in pieces"); memmove(HO + i + 1, HO + i, (size_t)(nh - i) * sizeof *HO); HO[i] = (hole){ a, n }; nh++; }
	pthread_mutex_unlock(&hm);
}
static void heap_late(bool all) { int k = 0; for (int i = 0; i < nl; i++) if (all || LA[i].frame <= gfx_done()) heap_put(LA[i].a, LA[i].n); else LA[k++] = LA[i]; nl = k; }
#define MEM(u) (heap + (size_t)(u) * UNIT)
static void read_part(job *j)
{
	part *p = (part *)j; u8 *z = big_alloc(p->len), *d = big_alloc(p->raw + 16); f_read(cf, p->at, z, p->len); if (inflate_raw(z, p->len, d, p->raw) != (int)p->raw) die("chunks.bin is damaged"); free(z);
	u32 h = rd32(d); p->c = V3(rdf(d + 4), rdf(d + 8), rdf(d + 12)); const u8 *q = d + 20; int ns = p->near ? 4 : 3, nv[4], ni[4], k = 0; u32 tv = 0, ti = 0;
	for (int s = 0; s < ns; s++) { nv[s] = (int)rd32(q); ni[s] = (int)rd32(q + 4); p->nr[s] = (int)rd32(q + 8); p->r0[s] = k; q += 12; for (int i = 0; i < p->nr[s]; i++, k++, q += 20) { if (k == MAX_R) die("chunk ranges"); p->r[k] = (range){ (int)rd32(q), (int)(ti + rd32(q + 4)), (int)rd32(q + 8), tv + rd32(q + 12), (int)rd32(q + 16) }; } tv += (u32)nv[s]; ti += (u32)ni[s]; }
	if (p->near) { p->n_walls = (int)rd32(q); q += 4; if (p->n_walls) { p->walls = big_alloc((size_t)p->n_walls * sizeof(wall)); p->wall_h = big_alloc((size_t)p->n_walls * 4); for (int i = 0; i < p->n_walls; i++, q += 24) { p->walls[i] = (wall){ rdf(q), rdf(q + 4), rdf(q + 8), rdf(q + 12) }; p->wall_h[i] = rdf(q + 16); } } }
	q = d + h; p->bytes = tv * 24 + ((ti * 2 + 3) & ~3u); p->mem = tv ? heap_get(p->bytes + 64) : 0;
	if (tv && p->mem) {
		u32 *w = big_alloc(24 * 512); u8 *o = MEM(p->mem); int lo[3] = { 99999, 99999, 99999 }, hi[3] = { -99999, -99999, -99999 };
		for (int s = 0; s < ns; s++) {
			int n = nv[s]; const u8 *c[6]; u32 acc[6] = { 0 }; for (int i = 0; i < 6; i++) c[i] = q + (size_t)i * 4 * (size_t)n;
			for (int v = 0; v < n; v += 512) { int m = mini(512, n - v); for (int i = 0; i < 6; i++) { const u8 *b = c[i] + v; u32 a = acc[i]; for (int e = 0; e < m; e++, b++) { a += (u32)b[0] << 24 | (u32)b[n] << 16 | (u32)b[2 * n] << 8 | b[3 * n]; w[e * 6 + i] = a; } acc[i] = a; } for (int e = 0; e < m; e++) { int x = (s16)(w[e * 6] & 65535), y = (s16)(w[e * 6] >> 16), zz = (s16)(w[e * 6 + 1] & 65535); if (x < lo[0]) lo[0] = x; if (x > hi[0]) hi[0] = x; if (y < lo[1]) lo[1] = y; if (y > hi[1]) hi[1] = y; if (zz < lo[2]) lo[2] = zz; if (zz > hi[2]) hi[2] = zz; } gpu_copy(o, w, (u32)m * 24); o += m * 24; }
			q += (size_t)n * 24;
		}
		free(w); const float k1 = 120 / 32767.0f; p->lo = V3(p->c.x + lo[0] * k1, p->c.y + lo[1] * k1, p->c.z + lo[2] * k1); p->hi = V3(p->c.x + hi[0] * k1, p->c.y + hi[1] * k1, p->c.z + hi[2] * k1);
		u16 *e = big_alloc(ti * 2 + 4); u32 a = 0; for (int s = 0; s < ns; s++) { int n = ni[s]; u16 x = 0; for (int i = 0; i < n; i++) { x = (u16)(x + (q[i] << 8 | q[n + i])); e[a++] = x; } q += n * 2; }
		// a far building needs one call when all its kinds of wall count from the same first corner
		if (!p->near) for (int s = 0; s < 3; s++) if (p->nr[s] > 1 && nv[s] < 65536) { range *f = &p->r[p->r0[s]]; for (int i = 1; i < p->nr[s]; i++) { u16 add_ = (u16)(f[i].v0 - f[0].v0); for (int u = f[i].first; u < f[i].first + f[i].n; u++) e[u] = (u16)(e[u] + add_); f[0].n += f[i].n; } f[0].nv = nv[s]; p->nr[s] = 1; }
		e[ti] = 0; gpu_copy(o, e, (ti * 2 + 3) & ~3u); free(e); p->idx = tv * 24;
	}
	free(d);
}
static void drop(part *p) { if (p->mem) { if (nl == N_OF(LA)) { heap_put(LA[0].a, LA[0].n); LA[0] = LA[--nl]; } LA[nl++] = (late){ p->mem, p->bytes + 64, gfx_frame() }; } free(p->walls); free(p->wall_h); free(p); stamp++; }
void chunks_open(void)
{
	cf = f_open("chunks.bin"); f_read(cf, 0, ix, sizeof ix); swap32(ix, sizeof ix / 4); heap = gpu_alloc(HEAP); HO = big_alloc(1000 * sizeof *HO); HO[0] = (hole){ 1, HEAP / UNIT - 1 }; nh = 1; free_units = HEAP / UNIT - 1;
}
static int on_way(void) { int n = 0; for (int i = 0; i < 1024; i++) for (int q = 0; q < 2; q++) n += P[i][q] && P[i][q]->state < 2; return n; }
bool chunks_busy(void) { return more || on_way() > 0; }
void chunks_stream(v3 p, bool wait)
{
	heap_late(wait);
	for (;;) {
		int way = 0; for (int i = 0; i < 1024; i++) for (int q = 0; q < 2; q++) { part *a = P[i][q]; if (!a || a->state == 2) continue; if (job_state(&a->j) != J_DONE) { if (!wait) { way++; continue; } job_wait(&a->j); } a->state = 2; if (a->mem) gpu_wrote(MEM(a->mem), a->bytes); if (P[i][!q]) { drop(P[i][!q]); P[i][!q] = NULL; } stamp++; if (a->bytes && !a->mem) log_line("no room for square %d", i); }
		if (!more && !wait && fabsf(p.x - seen.x) + fabsf(p.z - seen.z) < 6) return;
		if (way >= 5) return;
		seen = p; int best[8], nb = 0; float bd[8]; more = false; int room = wait ? 8 : 5 - way;
		for (int k = 0; k < 1024; k++) {
			float dx = maxf(fabsf((k & 31) * 128.0f - 2048 + 64 - p.x) - 64, 0), dz = maxf(fabsf((k >> 5) * 128.0f - 2048 + 64 - p.z) - 64, 0), d = sqrtf(dx * dx + dz * dz); int have = P[k][1] ? 2 : P[k][0] ? 1 : 0, want = d < NEAR_D ? 2 : d < FAR_D ? 1 : 0; if (have == 2 && want == 1 && d < NEAR_D + 40) want = 2; if (have == 1 && !want && d < FAR_D + 80) want = 1;
			if (want == have || (P[k][0] && P[k][0]->state < 2) || (P[k][1] && P[k][1]->state < 2)) continue;
			if (!want) { for (int q = 0; q < 2; q++) if (P[k][q]) { drop(P[k][q]); P[k][q] = NULL; } continue; }
			int i = nb < room ? nb++ : (more = true, bd[room - 1] > d) ? room - 1 : -1; if (i < 0) continue; while (i && bd[i - 1] > d) { bd[i] = bd[i - 1]; best[i] = best[i - 1]; i--; } bd[i] = d; best[i] = k * 4 + want;
		}
		for (int i = 0; i < nb; i++) { int k = best[i] >> 2, q = (best[i] & 3) == 2; part *a = calloc(1, sizeof *a); if (!a) die("memory"); a->k = k; a->near = q; a->at = ix[k][q ? 0 : 1][0]; a->len = ix[k][q ? 0 : 1][1]; a->raw = ix[k][q ? 0 : 1][2]; a->j.run = read_part; P[k][q] = a; job_put(&a->j); }
		if (!wait || !nb) return;
		heap_late(true);
	}
}
u32 chunks_stamp(void) { return stamp; }
static void bind_wall(int l) { gfx_bind(2, TX.ba[l]); gfx_bind(3, TX.bn[l]); }
static void put(const part *p, const range *r) { u32 a = gpu_addr(MEM(p->mem)); gfx_stream(0, a + r->v0 * 24, (u32)r->nv * 24); gfx_draw_idx(a + p->idx + (u32)r->first * 2, r->n); }
typedef struct { const part *p; const range *r; float d; } item; static item I[900];
static int by_key(const void *a, const void *b) { const item *x = a, *y = b; return x->r->key != y->r->key ? x->r->key - y->r->key : x->d < y->d ? -1 : x->d > y->d; }
static int by_d(const void *a, const void *b) { const item *x = a, *y = b; return x->d < y->d ? -1 : x->d > y->d; }
static int gather(const view *v, int near, int s, float reach, bool sorted)
{
	int n = 0; for (int k = 0; k < 1024; k++) { const part *p = P[k][near]; if (!p || p->state != 2 || !p->mem || !p->nr[s] || !box_in(v, p->lo, p->hi)) continue; float dx = maxf(maxf(p->lo.x - v->lod.x, v->lod.x - p->hi.x), 0), dz = maxf(maxf(p->lo.z - v->lod.z, v->lod.z - p->hi.z), 0), d = dx * dx + dz * dz; if (d > reach * reach) continue; for (int i = 0; i < p->nr[s] && n < N_OF(I); i++) I[n++] = (item){ p, &p->r[p->r0[s] + i], d }; }
	qsort(I, (size_t)n, sizeof *I, sorted ? by_key : by_d); return n;
}
static void place(const part *p) { float D[4] = { p->c.x, p->c.y, p->c.z, 120 }; gfx_vs(VS_D, D, 1); }
void chunks_draw(const view *v)
{
	gfx_bind(1, TX.noise); gfx_bind(16, TX.height); int n;
	gfx_state(ST_SOLID); gfx_use(DARKER(S_WALL)); n = gather(v, 1, 1, 9999, true); for (int i = 0; i < n; i++) { bind_wall(I[i].r->key); place(I[i].p); put(I[i].p, I[i].r); }
	gfx_bind(1, TX.noise); gfx_bind(2, TX.win); gfx_use(DARKER(S_PANE)); n = gather(v, 1, 3, 9999, false); for (int i = 0; i < n; i++) if (I[i].r->key == 0) { place(I[i].p); put(I[i].p, I[i].r); }
	gfx_use(DARKER(S_SHOP)); for (int i = 0; i < n; i++) if (I[i].r->key == 1) { place(I[i].p); put(I[i].p, I[i].r); }
	gfx_use(DARKER(S_FAR_WALL)); gfx_bind(2, TX.farwall); n = gather(v, 0, 0, 9999, false); for (int i = 0; i < n; i++) { place(I[i].p); put(I[i].p, I[i].r); }
	gfx_use(DARKER(S_PANE_FAR)); gfx_bind(2, TX.win); n = gather(v, 0, 2, 1000, false); for (int i = 0; i < n; i++) { place(I[i].p); put(I[i].p, I[i].r); }
	gfx_state(ST_ZTEST | ST_ZWRITE); gfx_use(DARKER(S_WALL_CUT)); n = gather(v, 1, 2, 9999, true); for (int i = 0; i < n; i++) { bind_wall(I[i].r->key); place(I[i].p); put(I[i].p, I[i].r); }
	n = gather(v, 0, 1, 420, true); for (int i = 0; i < n; i++) { bind_wall(clampi(I[i].r->key, 26, 28)); place(I[i].p); put(I[i].p, I[i].r); }
}
void chunks_marks(const view *v)
{
	gfx_state(ST_ZTEST | ST_ALPHA); int n = gather(v, 1, 0, 130, false); gfx_bind(1, TX.paint); gfx_use(DARKER(S_DECO_LINE)); for (int i = 0; i < n; i++) if (I[i].r->key == 0) { place(I[i].p); put(I[i].p, I[i].r); }
	gfx_bind(2, TX.deco_a); gfx_bind(3, TX.deco_n); gfx_use(DARKER(S_DECO_MARK)); for (int i = 0; i < n; i++) if (I[i].r->key == 1) { place(I[i].p); put(I[i].p, I[i].r); }
}
void chunks_shadow(const view *v)
{
	gfx_use(S_D_WALL); for (int q = 0; q < 2; q++) { int n = gather(v, q, q ? 1 : 0, 9999, false); for (int i = 0; i < n; i++) { place(I[i].p); put(I[i].p, I[i].r); } }
	gfx_use(S_D_WALL_CUT); int n = gather(v, 1, 2, v->reach, true); for (int i = 0; i < n; i++) { gfx_bind(1, TX.ba[I[i].r->key]); place(I[i].p); put(I[i].p, I[i].r); }
}
int chunks_walls(float x, float z, float r, wall *out, int max)
{
	int n = 0; for (int dz = -1; dz < 2; dz++) for (int dx = -1; dx < 2; dx++) { int i = ifloor((x + 2048) / 128) + dx, j = ifloor((z + 2048) / 128) + dz; if (i < 0 || j < 0 || i > 31 || j > 31) continue; const part *p = P[j * 32 + i][1]; if (!p || p->state != 2) continue; for (int k = 0; k < p->n_walls && n < max; k++) { wall w = p->walls[k]; if (p->wall_h[k] < .25f || minf(w.x1, w.x2) > x + r || maxf(w.x1, w.x2) < x - r || minf(w.z1, w.z2) > z + r || maxf(w.z1, w.z2) < z - r) continue; out[n++] = w; } }
	return n;
}
