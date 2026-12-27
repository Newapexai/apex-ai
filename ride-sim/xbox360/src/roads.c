// The street network: start places, names, the way back to the road, and a simple rider that follows it.
#include "world.h"
typedef struct { int n, name, cls, kind; float width, city; v2 *p; } road; static road *R; static int nr; static const char **names; static int n_names;
enum { GN = 160 }; static int gstart[GN * GN + 1]; static s16 (*gseg)[2];      // squares of 32 m around the middle
static int cell_of(float x, float y) { int i = ifloor(x / 32) + GN / 2, j = ifloor(y / 32) + GN / 2; return i < 0 || j < 0 || i >= GN || j >= GN ? -1 : j * GN + i; }
void roads_open(void)
{
	u32 size; u8 *d = load_all("roads.bin", &size); u32 len_ = rd32(d); n_names = (int)rd32(d + 4); const char *t = (char *)d + 8 + len_; names = big_alloc((size_t)n_names * sizeof *names); for (int i = 0; i < n_names; i++) { names[i] = t; t += strlen(t) + 1; }
	u32 *w = (u32 *)(d + 8); swap32(w, len_ / 4); nr = (int)w[0]; w++; R = calloc((size_t)nr, sizeof *R);
	for (int i = 0; i < nr; i++) { road *r = &R[i]; float f[2]; memcpy(f, w + 4, 8); *r = (road){ (int)w[0], (int)w[1], (int)w[2], (int)w[3], f[0], f[1], (v2 *)(w + 6) }; w += 6 + r->n * 2; }
	int *cnt = calloc(GN * GN, sizeof(int)), tot = 0;
	for (int pass = 0; pass < 2; pass++) {
		for (int i = 0; i < nr; i++) for (int j = 0; j < R[i].n - 1; j++) {
			v2 a = R[i].p[j], c = R[i].p[j + 1]; int m = maxi(1, (int)(dist2(a, c) / 24)), seen[64], ns = 0;
			for (int q = 0; q <= m; q++) { int k = cell_of(lerpf(a.x, c.x, (float)q / m), lerpf(a.y, c.y, (float)q / m)); if (k < 0) continue; bool old = false; for (int u = 0; u < ns; u++) old |= seen[u] == k; if (old) continue; if (ns < 64) seen[ns++] = k; if (!pass) { cnt[k]++; tot++; } else { int at = gstart[k] + cnt[k]++; gseg[at][0] = (s16)i; gseg[at][1] = (s16)j; } }
		}
		if (!pass) { int at = 0; for (int k = 0; k < GN * GN; k++) { gstart[k] = at; at += cnt[k]; cnt[k] = 0; } gstart[GN * GN] = at; gseg = big_alloc((size_t)tot * 4); }
	}
	free(cnt);
}
bool road_nearest(v2 p, int mk, int reach, const char *name, near_road *o)
{
	float bd = 1e9f; for (int z = -reach; z <= reach; z++) for (int x = -reach; x <= reach; x++) {
		int k = cell_of(p.x + x * 32.0f, p.y + z * 32.0f); if (k < 0) continue;
		for (int u = gstart[k]; u < gstart[k + 1]; u++) { const road *r = &R[gseg[u][0]]; if (r->kind > mk || (name && *name && (r->name < 0 || strcmp(names[r->name], name)))) continue; v2 a = r->p[gseg[u][1]], b = r->p[gseg[u][1] + 1]; float ex = b.x - a.x, ey = b.y - a.y, t = clampf(((p.x - a.x) * ex + (p.y - a.y) * ey) / maxf(ex * ex + ey * ey, 1e-6f), 0, 1); v2 q = V2(a.x + ex * t, a.y + ey * t); float d = dist2(q, p); if (d < bd) { bd = d; float l = sqrtf(ex * ex + ey * ey) + 1e-6f; *o = (near_road){ d, gseg[u][0], gseg[u][1], q, { ex / l, ey / l } }; } }
	}
	return bd < 1e8f;
}
const char *street_at(v2 p) { near_road r; return road_nearest(p, 2, 1, NULL, &r) && r.d < R[r.road].width * .5f + 6 && R[r.road].name >= 0 ? names[R[r.road].name] : ""; }
void follow_start(follower *f, v2 p, v2 h) { near_road n; memset(f, 0, sizeof *f); f->r.s = 7; f->max_kind = 1; f->dirn = 1; if (!road_nearest(p, 2, 6, NULL, &n)) return; f->max_kind = maxi(1, R[n.road].kind); f->road = n.road; f->seg = n.seg; f->dirn = n.dir.x * h.x + n.dir.y * h.y >= 0 ? 1 : -1; }
v2 follow_target(follower *f, v2 p, float ahead)
{
	for (int guard = 0; guard < 40; guard++) {
		const road *r = &R[f->road]; v2 e = r->p[f->seg + (f->dirn > 0)], b = r->p[f->seg + (f->dirn > 0 ? 0 : 1)]; float dx = e.x - b.x, dy = e.y - b.y, l = sqrtf(dx * dx + dy * dy) + 1e-9f; dx /= l; dy /= l; float left = (e.x - p.x) * dx + (e.y - p.y) * dy, sd = minf(r->width * .22f, 1.7f);
		if (left > ahead) { float t = (p.x - b.x) * dx + (p.y - b.y) * dy; return V2(b.x + dx * (t + ahead) - dy * sd, b.y + dy * (t + ahead) + dx * sd); }
		if (left > .6f) return V2(e.x - dy * sd * .8f, e.y + dx * sd * .8f);
		int nx = f->seg + f->dirn; if (nx >= 0 && nx < r->n - 1) { f->seg = nx; continue; }
		float best = -.8f; int pr = -1, ps = 0, pw = 0;
		for (int gz = -1; gz < 2; gz++) for (int gx = -1; gx < 2; gx++) { int k = cell_of(e.x + gx * 32.0f, e.y + gz * 32.0f); if (k < 0) continue; for (int u = gstart[k]; u < gstart[k + 1]; u++) {
			int s = gseg[u][0], q = gseg[u][1]; if (s == f->road || R[s].kind > f->max_kind) continue; v2 a = R[s].p[q], c = R[s].p[q + 1]; float gx_ = c.x - a.x, gy_ = c.y - a.y, gl = sqrtf(gx_ * gx_ + gy_ * gy_), t = ((e.x - a.x) * gx_ + (e.y - a.y) * gy_) / maxf(gl * gl, 1e-6f), tc = clampf(t, 0, 1); if (gl < .3f || dist2(V2(a.x + gx_ * tc, a.y + gy_ * tc), e) > 2.5f) continue;
			for (int w = 1; w > -2; w -= 2) { if ((w > 0 && t * gl > gl - 1.5f && q == R[s].n - 2) || (w < 0 && t * gl < 1.5f && q == 0)) continue; float sc = (gx_ * dx + gy_ * dy) / gl * w + rnd(&f->r) * .2f - R[s].cls * .025f - R[s].kind * .3f; if (sc > best) { best = sc; pr = s; ps = q; pw = w; } } } }
		if (pr < 0) { f->dirn = -f->dirn; return b; }
		f->road = pr; f->seg = ps; f->dirn = pw;
	}
	return p;
}
int roads_near(v2 p, float reach, void (*fn)(void *, v2, v2, int, float), void *a)
{
	int n = 0, r = (int)(reach / 32) + 1; for (int z = -r; z <= r; z++) for (int x = -r; x <= r; x++) { int k = cell_of(p.x + x * 32.0f, p.y + z * 32.0f); if (k < 0) continue; for (int u = gstart[k]; u < gstart[k + 1]; u++) { const road *q = &R[gseg[u][0]]; v2 s = q->p[gseg[u][1]], e = q->p[gseg[u][1] + 1]; if (q->kind == 3) continue; int kx = cell_of((s.x + e.x) * .5f, (s.y + e.y) * .5f); if (kx != k && kx >= 0 && dist2(s, e) < 30) continue; fn(a, s, e, q->kind, q->width); n++; } }
	return n;
}
