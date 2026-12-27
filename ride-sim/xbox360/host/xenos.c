// The Xbox 360's graphics chip in software, for looking at what default.xex draws: the compiled shaders' own instructions, vertices and textures as they lie
// in the console's memory, eDRAM, depth, blending and the copies out of the chip. Included by xex_run.c, which reads the command stream into R[]; and a program
// of its own with -DREPLAY, which draws one picture again from a file xex_run wrote (dump=).
// What it can't show: anything that comes from how the real chip is built (its three shader engines, their shared registers, caches, the coarse depth buffer,
// two things done at once) and speed. The instructions mean what xsdk's xenos-toolchain/xdis/simulate.py says they mean, measured there on a console.
#include <immintrin.h>
#include <math.h>
#include <omp.h>
#ifdef REPLAY
#include <float.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64; typedef int64_t i64;
enum { PHYS = 0 }; static u8 *mem; static u32 R[0x8000], vs_at, vs_n, ps_at, ps_n; static int problems;
static u32 g(u32 a) { return __builtin_bswap32(*(u32 *)(mem + a)); } static u16 rd16(u32 a) { return __builtin_bswap16(*(u16 *)(mem + a)); } static bool gpu_owns(u32 a, u32 n) { return (u64)a + n <= 0x20000000; }
static void problem(const char *f, ...) { va_list a; va_start(a, f); if (problems++ < 40) { printf("PROBLEM: "); vprintf(f, a); putchar('\n'); } va_end(a); }
static double host(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec * 1e-9; }
#else
#include <float.h>
#endif
typedef float F __attribute__((vector_size(16))); typedef int I __attribute__((vector_size(16))); typedef struct { F c[4]; } V4;      // four corners or a 2x2 square of pixels at once
#define SPLAT(x) ((F){ (x), (x), (x), (x) })
static inline F sel(I m, F a, F b) { return (F)_mm_blendv_ps((__m128)b, (__m128)a, (__m128)m); } static inline int bits(I m) { return _mm_movemask_ps((__m128)m); }
static inline F fl(F a) { return (F)_mm_floor_ps((__m128)a); } static inline F mul0(F a, F b) { F r = a * b; return sel((I)(a == 0) | (I)(b == 0), SPLAT(0), r); }      // on this chip nothing times 0 is 0, whatever it is
static inline F each(F a, float (*f)(float)) { return (F){ f(a[0]), f(a[1]), f(a[2]), f(a[3]) }; }
static bool tell; static void (*twin)(u32 n, const u32 *ix, const int *slot, const int (*at)[2]); static u16 *owner, owner_now;      // for compare.c: told of every draw, and who painted each pixel last
static u32 *EDRAM; enum { TILES = 2048, TILE_PX = 80 * 16 };
static inline u32 *px_at(u32 base, u32 pitch, int x, int y) { u32 t = (base + (u32)(y / 16) * pitch + (u32)(x / 80)) % TILES; return EDRAM + t * TILE_PX + (y % 16) * 80 + x % 80; }
static inline float fbits(u32 v) { float f; memcpy(&f, &v, 4); return f; }
// ---- programs, taken apart once
typedef struct { u8 op, src, dst, slot, ss, sel, fmt, sgn, integer, rf, round, pred, pcond, stride, unn, mag, min, mip, comp, reglod, reggrad; u16 dsw; int off, exp; float bias, ox, oy; } Fetch;
typedef struct { u8 vop, sop, vd, sd, vm, sm, vc, sc, exp, c0, c1, pred, pcond, absc, relreg, ctemp; struct { u8 temp, reg, abs, neg, rel, sw[4]; } s[3]; bool sconst, both; } Alu;
typedef struct { bool fetch; union { Fetch f; Alu a; }; } Ins; typedef struct { u8 op, cond, boolc, loop, brk; u16 at, n; } Cf; typedef struct { u32 addr, words; Cf *cf; int ncf; Ins *in; int nin, len; bool kills, depth; } Prog;
static Prog *progs; static int n_progs; static long shader_ins, shader_tex, chip_ins;      // the last: what the real chip runs. Only its coarse depth buffer spares it hidden pixels, and that works at some sizes only
static inline u32 b_(u32 v, int lo, int n) { return v >> lo & ((1u << n) - 1); } static inline int sb_(u32 v, int lo, int n) { return (int)(v << (32 - lo - n)) >> (32 - n); }
static Prog *program(u32 at, u32 n)
{
	for (int i = 0; i < n_progs; i++) if (progs[i].addr == at && progs[i].words == n) return &progs[i];
	if (!progs) progs = calloc(4096, sizeof *progs); if (n_progs == 4096) { problem("software chip: too many shaders"); n_progs = 0; } Prog *p = &progs[n_progs++]; memset(p, 0, sizeof *p); p->addr = at; p->words = n; p->nin = (int)n / 3; p->in = calloc((size_t)p->nin, sizeof *p->in); p->cf = calloc((size_t)n, sizeof *p->cf); u32 end = n / 3; bool *isf = calloc((size_t)p->nin, 1);
	for (u32 k = 0; k < end; k++) for (int h = 0; h < 2; h++) {
		u32 a = g(at + k * 12), b = g(at + k * 12 + 4), c = g(at + k * 12 + 8); u64 w = h ? (u64)c << 16 | b >> 16 : (u64)(b & 0xFFFF) << 32 | a; Cf *q = &p->cf[p->ncf++]; q->op = (u8)(w >> 44 & 15); q->cond = (u8)(w >> 42 & 1);
		if ((q->op >= 1 && q->op <= 6) || q->op == 13 || q->op == 14) { q->at = (u16)(w & 0xFFF); q->n = (u16)(w >> 12 & 7); q->boolc = (u8)(w >> 34 & 255); for (u32 i = 0; i < q->n && q->at + i < (u32)p->nin; i++) isf[q->at + i] = w >> (16 + 2 * i) & 1; if (q->n && q->at < end) end = q->at; }
		else if (q->op == 7 || q->op == 8) { q->at = (u16)(w & 0x1FFF); q->loop = (u8)(w >> 16 & 31); q->brk = (u8)(w >> 21 & 1); } else if (q->op != 0 && q->op != 12 && q->op != 15) problem("software chip: control flow %u isn't known", q->op); }
	for (int i = (int)end; i < p->nin; i++) {
		u32 d0 = g(at + (u32)i * 12), d1 = g(at + (u32)i * 12 + 4), d2 = g(at + (u32)i * 12 + 8); Ins *q = &p->in[i];
		if (isf[i]) { q->fetch = true; Fetch *f = &q->f; f->op = (u8)b_(d0, 0, 5); f->src = (u8)b_(d0, 5, 6); f->dst = (u8)b_(d0, 12, 6); f->slot = (u8)b_(d0, 20, 5); f->dsw = (u16)b_(d1, 0, 12); f->pred = (u8)(d1 >> 31); f->pcond = (u8)(d2 >> 31);
			if (!f->op) { f->sel = (u8)b_(d0, 25, 2); f->ss = (u8)b_(d0, 30, 2); f->sgn = (u8)b_(d1, 12, 1); f->integer = (u8)b_(d1, 13, 1); f->rf = (u8)b_(d1, 14, 1); f->round = (u8)b_(d1, 15, 1); f->fmt = (u8)b_(d1, 16, 6); f->exp = sb_(d1, 24, 6); f->stride = (u8)b_(d2, 0, 8); f->off = sb_(d2, 8, 23); if (b_(d1, 30, 1)) problem("software chip: a short vertex fetch"); }
			else { f->unn = (u8)b_(d0, 25, 1); f->ss = (u8)b_(d0, 26, 6); f->mag = (u8)b_(d1, 12, 2); f->min = (u8)b_(d1, 14, 2); f->mip = (u8)b_(d1, 16, 2); f->comp = (u8)b_(d1, 28, 1); f->reglod = (u8)b_(d1, 29, 1); f->reggrad = (u8)b_(d2, 0, 1); f->bias = (float)sb_(d2, 2, 7) / 16; f->ox = (float)sb_(d2, 16, 5) / 2; f->oy = (float)sb_(d2, 21, 5) / 2; if (f->op == 1 && b_(d2, 14, 2) != 1) problem("software chip: a texture that isn't flat"); }
			continue; }
		Alu *a = &q->a; a->vd = (u8)b_(d0, 0, 6); a->absc = (u8)b_(d0, 7, 1); a->sd = (u8)b_(d0, 8, 6); a->exp = (u8)b_(d0, 15, 1); a->vm = (u8)b_(d0, 16, 4); a->sm = (u8)b_(d0, 20, 4); a->vc = (u8)b_(d0, 24, 1); a->sc = (u8)b_(d0, 25, 1); a->sop = (u8)b_(d0, 26, 6); a->pred = (u8)b_(d1, 28, 1); a->pcond = (u8)b_(d1, 27, 1); a->relreg = (u8)b_(d1, 29, 1); a->vop = (u8)b_(d2, 24, 5);
		if (a->exp) { u8 v = a->vm, s = a->sm; a->c1 = v & s; a->c0 = b_(d0, 14, 1) ? 15 & ~(v | s) : 0; a->vm = v & (u8)~s; a->sm = s & (u8)~v; if (a->vd == 61) p->depth = true; }
		u8 rel0 = d1 >> 31, rel1 = (u8)b_(d1, 30, 1); for (int k = 0; k < 3; k++) { u32 rg = b_(d2, 16 - 8 * k, 8), sw = b_(d1, 16 - 8 * k, 8); a->s[k].temp = (u8)b_(d2, 31 - k, 1); a->s[k].reg = (u8)(a->s[k].temp ? rg & 63 : rg); a->s[k].abs = a->s[k].temp ? rg >> 7 : a->absc; a->s[k].neg = (u8)b_(d1, 26 - k, 1); for (int j = 0; j < 4; j++) a->s[k].sw[j] = (u8)(((sw >> (2 * j)) + (u32)j) & 3); }
		a->s[0].rel = rel0; a->s[1].rel = a->s[0].temp ? rel0 : rel1; a->s[2].rel = a->s[0].temp && a->s[1].temp ? rel0 : rel1;
		if (a->sop >= 42 && a->sop <= 47) { a->sconst = true; u32 sw = b_(d1, 0, 8); a->ctemp = (u8)((a->sop & 1) | b_(d2, 29, 1) << 1 | (sw & 0x3C)); a->s[2].temp = 0; a->s[2].reg = (u8)b_(d2, 0, 8); a->s[2].abs = a->absc; a->both = a->s[2].sw[3] == a->s[2].sw[0]; a->sop &= 62; }
		if ((a->vop >= 24 && a->vop <= 27) || (a->sop >= 35 && a->sop <= 39)) p->kills = true;
	}
	p->len = p->nin - (int)end; free(isf); return p;
}
// ---- textures, straightened once and thrown away when something is copied over them
typedef struct { u32 k[5]; int w, h, levels, fmt; bool tiled; u32 base, mips, pitch, endian, bl, bb; int packed; u32 bytes; u32 *px[14]; float *one[14]; } Tx; static Tx *txs; static int n_txs;
static u32 lg(u32 v) { return v <= 1 ? 0 : 32 - (u32)__builtin_clz(v - 1); } static u32 up(u32 v, u32 a) { return (v + a - 1) / a * a; }
static u32 tiled(u32 x, u32 y, u32 pitch, u32 bb) { u32 outer = ((y >> 5) * (pitch >> 5) + (x >> 5)) << 6, inner = (y >> 1 & 7) << 3 | (x & 7), o = (outer | inner) << bb, bank = y >> 4 & 1, pipe = (x >> 3 & 3) ^ (y >> 3 & 1) << 1; return (y & 1) << 4 | pipe << 6 | bank << 11 | (o & 15) | (o >> 4 & 1) << 5 | (o >> 5 & 7) << 8 | (o >> 8) << 12; }
static u32 stored(const Tx *t, u32 size, u32 lv) { u32 v = (1u << lg(size)) >> lv; if (!v) v = 1; return up((v + (1u << t->bl) - 1) >> t->bl, 32); }
static void dxt(const u8 *s, int fmt, u32 *o)      // one block of 16, its words already in this PC's order
{
	u8 al[16]; memset(al, 255, 16);
	if (fmt != 18) { u8 a[8] = { s[0], s[1] }; for (int i = 1; i < 7; i++) a[i + 1] = (u8)(s[0] > s[1] ? ((7 - i) * s[0] + i * s[1]) / 7 : i < 5 ? ((5 - i) * s[0] + i * s[1]) / 5 : i == 5 ? 0 : 255); u64 b = 0; for (int i = 0; i < 6; i++) b |= (u64)s[2 + i] << (8 * i); for (int i = 0; i < 16; i++) al[i] = a[b >> (3 * i) & 7]; if (fmt == 59) { for (int i = 0; i < 16; i++) o[i] = al[i]; return; } s += 8; }
	u32 c0 = s[0] | (u32)s[1] << 8, c1 = s[2] | (u32)s[3] << 8, q = s[4] | (u32)s[5] << 8 | (u32)s[6] << 16 | (u32)s[7] << 24; int c[4][4]; for (int k = 0; k < 2; k++) { u32 v = k ? c1 : c0; c[k][0] = (int)(v >> 11) * 255 / 31; c[k][1] = (int)(v >> 5 & 63) * 255 / 63; c[k][2] = (int)(v & 31) * 255 / 31; c[k][3] = 255; }
	for (int j = 0; j < 4; j++) { bool four = c0 > c1 || fmt != 18; c[2][j] = four ? (2 * c[0][j] + c[1][j]) / 3 : (c[0][j] + c[1][j]) / 2; c[3][j] = four ? (c[0][j] + 2 * c[1][j]) / 3 : 0; }
	for (int i = 0; i < 16; i++) { const int *k = c[q >> (2 * i) & 3]; o[i] = (u32)k[0] | (u32)k[1] << 8 | (u32)k[2] << 16 | (u32)(fmt == 18 ? k[3] : al[i]) << 24; }
}
static void level(Tx *t, int l)
{
#pragma omp critical(tex)
	if (!t->px[l] && !t->one[l]) {
		int w = t->w >> l, h = t->h >> l; if (w < 1) w = 1; if (h < 1) h = 1; u32 bs = 1u << t->bl, bw = ((u32)w + bs - 1) >> t->bl, bh = ((u32)h + bs - 1) >> t->bl, off = 0, pitch = t->pitch >> t->bl, x0 = 0, y0 = 0, sm = lg((u32)(t->w < t->h ? t->w : t->h)), pk = t->packed ? sm > 4 ? sm - 4 : 0 : 99; u32 from = t->base;
		if ((u32)l >= pk) { u32 wl = lg((u32)t->w), hl = lg((u32)t->h), st = (u32)l - pk; bool wide = wl > (hl > 1 ? hl : 1); if (st < 3) { x0 = wide ? 0 : 16u >> st; y0 = wide ? 16u >> st : 0; } else { u32 o = (1u << ((wide ? wl : hl) - pk)) >> (st - 2); x0 = wide ? o : 0; y0 = wide ? 0 : o; } x0 >>= t->bl; y0 >>= t->bl; }
		if (l && pk) { u32 st = (u32)l < pk ? (u32)l : pk; from = t->mips; for (u32 k = 1; k < st; k++) off += up((stored(t, (u32)t->w, k) * stored(t, (u32)t->h, k)) << t->bb, 4096); pitch = stored(t, (u32)t->w, st); }
		u32 n = 1u << t->bb; u32 *px = NULL; float *one = NULL; bool fl1 = t->fmt == 24 || t->fmt == 22; if (fl1) one = malloc((size_t)w * (size_t)h * 4); else px = malloc((size_t)w * (size_t)h * 4);
		if (!gpu_owns(from + off, pitch * bh * n)) problem("software chip: a texture's level %d at %08X (%dx%d, format %d) isn't in the game's memory", l, from + off, t->w, t->h, t->fmt);
		for (u32 y = 0; y < bh; y++) for (u32 x = 0; x < bw; x++) {
			u32 a = from + off + (t->tiled ? tiled(x + x0, y + y0, pitch, t->bb) : (y * (up(pitch << t->bb, 256)) + x * n)); u8 b[16]; const u8 *m = mem + PHYS + (a & 0x1FFFFFFF); if (t->endian == 1) for (u32 i = 0; i < n; i += 2) b[i] = m[i + 1], b[i + 1] = m[i]; else if (t->endian == 2) for (u32 i = 0; i < n; i += 4) b[i] = m[i + 3], b[i + 1] = m[i + 2], b[i + 2] = m[i + 1], b[i + 3] = m[i]; else memcpy(b, m, n);
			switch (t->fmt) {
			case 6: memcpy(&px[y * (u32)w + x], b, 4); break; case 2: px[y * (u32)w + x] = b[0]; break; case 24: one[y * (u32)w + x] = (float)(b[0] | b[1] << 8) / 65535; break; case 22: { u32 v; memcpy(&v, b, 4); one[y * (u32)w + x] = (float)((double)(v >> 8) / 16777215); break; }
			case 18: case 20: case 59: { u32 o[16]; dxt(b, t->fmt, o); for (u32 j = 0; j < 4; j++) for (u32 i = 0; i < 4; i++) if (y * 4 + j < (u32)h && x * 4 + i < (u32)w) px[(y * 4 + j) * (u32)w + x * 4 + i] = o[j * 4 + i]; break; } } }
		t->one[l] = one; __atomic_store_n(&t->px[l], px, __ATOMIC_RELEASE); if (one) __atomic_store_n(&t->one[l], one, __ATOMIC_RELEASE);
	}
}
static Tx *texture(const u32 *f)
{
	u32 k[5] = { f[0] & 0xFFC00000, f[1] & 0xFFFFF0FF, f[2], f[5] & 0xFFFFF800, 1 }; Tx *t = NULL; for (int i = 0; i < n_txs && !t; i++) if (!memcmp(txs[i].k, k, sizeof k)) t = &txs[i]; if (t) return t;
	if (!txs) txs = calloc(8192, sizeof *txs); for (int i = 0; i < n_txs && !t; i++) if (!txs[i].k[4]) t = &txs[i]; if (!t) { if (n_txs == 8192) { problem("software chip: too many textures"); return &txs[0]; } t = &txs[n_txs++]; }
	memset(t, 0, sizeof *t); memcpy(t->k, k, sizeof k); t->fmt = (int)(f[1] & 63); t->endian = f[1] >> 6 & 3; t->base = f[1] & 0x1FFFF000; t->mips = f[5] & 0x1FFFF000; t->w = (int)(f[2] & 0x1FFF) + 1; t->h = (int)(f[2] >> 13 & 0x1FFF) + 1; t->pitch = (f[0] >> 22 & 511) * 32; t->tiled = f[0] >> 31; t->packed = f[5] >> 11 & 1;
	switch (t->fmt) { case 6: case 22: t->bb = 2; break; case 2: t->bb = 0; break; case 24: t->bb = 1; break; case 18: case 59: t->bb = 3; t->bl = 2; break; case 20: t->bb = 4; t->bl = 2; break; default: problem("software chip: texture format %d", t->fmt); t->bb = 2; } t->bytes = (t->pitch >> t->bl) * up((u32)(t->h + (1 << t->bl) - 1) >> t->bl, 32) << t->bb; if (t->pitch < (u32)t->w) problem("software chip: a texture %d wide with rows of %u", t->w, t->pitch); return t;
}
static void overwritten(u32 a, u32 n) { for (int i = 0; i < n_txs; i++) { Tx *t = &txs[i]; if (t->k[4] && t->base < a + n && a < t->base + t->bytes) { for (int l = 0; l < 14; l++) { free(t->px[l]); free(t->one[l]); } memset(t, 0, sizeof *t); } } }
static inline int wrap(int v, int n, u32 mode) { if (mode == 0) { v %= n; return v < 0 ? v + n : v; } return v < 0 ? 0 : v >= n ? n - 1 : v; }
static inline void texel(const Tx *t, int l, int w, int x, int y, float *o) { if (t->one[l]) { o[0] = t->one[l][y * w + x]; o[1] = o[2] = o[3] = 0; return; } u32 v = t->px[l][y * w + x]; for (int i = 0; i < 4; i++) o[i] = (float)(v >> (8 * i) & 255) * (1 / 255.0f); }
static void sample(Tx *t, const u32 *f, int l, bool lin, float u, float v, float *o)
{
	if (!t->px[l] && !t->one[l]) level(t, l); int w = t->w >> l, h = t->h >> l; if (w < 1) w = 1; if (h < 1) h = 1; u32 cx = f[0] >> 10 & 7, cy = f[0] >> 13 & 7; float x = u * (float)w, y = v * (float)h; if (!(fabsf(x) < 1e9f)) x = 0; if (!(fabsf(y) < 1e9f)) y = 0;
	if (!lin) { texel(t, l, w, wrap((int)floorf(x), w, cx), wrap((int)floorf(y), h, cy), o); return; }
	x -= .5f; y -= .5f; float fx = floorf(x), fy = floorf(y), a = floorf((x - fx) * 256) / 256, b = floorf((y - fy) * 256) / 256; int x0 = wrap((int)fx, w, cx), x1 = wrap((int)fx + 1, w, cx), y0 = wrap((int)fy, h, cy), y1 = wrap((int)fy + 1, h, cy); float c[4][4]; texel(t, l, w, x0, y0, c[0]); texel(t, l, w, x1, y0, c[1]); texel(t, l, w, x0, y1, c[2]); texel(t, l, w, x1, y1, c[3]); for (int i = 0; i < 4; i++) o[i] = (c[0][i] * (1 - a) + c[1][i] * a) * (1 - b) + (c[2][i] * (1 - a) + c[3][i] * a) * b;
}
// ---- one run of a program for four corners or pixels
typedef struct { V4 r[64], ex[64]; I p0, dead; F ps, lod, gh[3], gv[3]; int a0[4], al, at[2][4]; long n, nt; } Run;      // at: which vertex of each stream was read
static inline void put4(V4 *d, int c, F v, I m, bool all) { d->c[c] = all ? v : sel(m, v, d->c[c]); }
static void vfetch(Run *q, const Fetch *f, I m, bool all)
{
	const u32 *k = &R[0x4800 + f->slot * 6 + f->sel * 2]; u32 base = k[0] & 0x1FFFFFFC, end = k[1] >> 2 & 0xFFFFFF; F ix = q->r[f->src].c[f->ss]; float v[4][4];
	for (int j = 0; j < 4; j++) {
		if (!all && !(bits(m) >> j & 1)) { memset(v[j], 0, 16); continue; } i64 i = (i64)floorf(f->round ? ix[j] + .5f : ix[j]); int sn = 95 - f->slot * 3 - f->sel; sn = sn == 3 ? 1 : sn ? -1 : 0; if (sn >= 0) q->at[sn][j] = (int)i; i64 a = i * f->stride + f->off; int nw = f->fmt == 26 || f->fmt == 37 ? 2 : f->fmt == 57 ? 3 : f->fmt == 38 ? 4 : 1; u32 w[4] = { 0 };
		if (a < 0 || a + nw > (i64)end) { static int said; if (said++ < 8) problem("software chip: vertex %lld of a stream of %u words (%u each) isn't there", (long long)i, end, f->stride); } else for (int z = 0; z < nw; z++) { u32 x = *(u32 *)(mem + PHYS + base + (u32)(a + z) * 4); w[z] = (k[1] & 3) == 2 ? __builtin_bswap32(x) : (k[1] & 3) == 1 ? (x << 8 & 0xFF00FF00) | (x >> 8 & 0xFF00FF) : x; }
		float *o = v[j]; int n = 0, by = 0; if (f->fmt == 6) n = 4, by = 8; else if (f->fmt == 25) n = 2, by = 16; else if (f->fmt == 26) n = 4, by = 16; memset(o, 0, 16); if (!n) { for (int z = 0; z < nw; z++) o[z] = fbits(w[z]); if (f->fmt != 36 && f->fmt != 37 && f->fmt != 38 && f->fmt != 57) problem("software chip: vertex format %u", f->fmt); }
		for (int z = 0; z < n; z++) { u32 e = by == 8 ? w[0] >> (8 * z) & 255 : w[z / 2] >> (16 * (z & 1)) & 65535; if (f->sgn) { int s = by == 8 ? (int8_t)e : (int16_t)e; o[z] = f->integer ? (float)s : f->rf ? ((float)s * 2 + 1) / (float)((1 << by) - 1) : fmaxf((float)s / (float)((1 << (by - 1)) - 1), -1); } else o[z] = f->integer ? (float)e : (float)e / (float)((1 << by) - 1); }
		if (f->exp) for (int z = 0; z < 4; z++) o[z] = ldexpf(o[z], f->exp); }
	for (int c = 0; c < 4; c++) { u32 s = f->dsw >> (3 * c) & 7; if (s == 7) continue; put4(&q->r[f->dst], c, s < 4 ? (F){ v[0][s], v[1][s], v[2][s], v[3][s] } : SPLAT(s == 5 ? 1.0f : 0.0f), m, all); }
}
static void tfetch(Run *q, const Fetch *f, I m, bool all, bool ps)
{
	V4 *s = &q->r[f->src]; F co[3] = { s->c[f->ss & 3], s->c[f->ss >> 2 & 3], s->c[f->ss >> 4 & 3] };
	if (f->op == 24) { q->lod = all ? co[0] : sel(m, co[0], q->lod); return; } if (f->op == 25 || f->op == 26) { F *g_ = f->op == 25 ? q->gh : q->gv; for (int i = 0; i < 3; i++) g_[i] = all ? co[i] : sel(m, co[i], g_[i]); return; }
	float dx[2] = { co[0][1] - co[0][0], co[1][1] - co[1][0] }, dy[2] = { co[0][2] - co[0][0], co[1][2] - co[1][0] }; if (!ps) dx[0] = dx[1] = dy[0] = dy[1] = 0; F out[4];
	if (f->op == 18) { out[0] = SPLAT(dx[0]); out[1] = SPLAT(dy[0]); out[2] = SPLAT(dx[1]); out[3] = SPLAT(dy[1]); }
	else if (f->op != 1) { problem("software chip: fetch %u", f->op); return; }
	else {
		const u32 *k = &R[0x4800 + f->slot * 6]; static __thread u32 lk[32][6]; static __thread Tx *lt[32]; static __thread long lg_; extern long tx_gen; if (lg_ != tx_gen) { memset(lt, 0, sizeof lt); lg_ = tx_gen; } Tx *t = lt[f->slot]; if (!t || memcmp(lk[f->slot], k, 24)) {
#pragma omp critical(find)
			t = texture(k); lt[f->slot] = t; memcpy(lk[f->slot], k, 24); }
		u32 mag = f->mag == 3 ? k[3] >> 19 & 3 : f->mag, mn = f->min == 3 ? k[3] >> 21 & 3 : f->min, mip = f->mip == 3 ? k[3] >> 23 & 3 : f->mip; int lo = (int)(k[4] >> 2 & 15), hi = (int)(k[4] >> 6 & 15); float bias = f->bias + (float)sb_(k[4], 12, 10) / 32, W = (float)t->w, H = (float)t->h, base = bias;
		if (f->reggrad) for (int i = 0; i < 2; i++) dx[i] = q->gh[i][0], dy[i] = q->gv[i][0]; if (f->comp || f->reggrad) { float sx = f->unn ? 1 : W, sy = f->unn ? 1 : H, a = hypotf(dx[0] * sx, dx[1] * sy), b = hypotf(dy[0] * sx, dy[1] * sy), d = fmaxf(a, b); u32 an = k[3] >> 25 & 7; if (an) { float n = fminf(a, b), r = (float)(1 << (an - 1)); d = fmaxf(d / r, n); } base += d > 0 ? log2f(d) : -100; }
		float v[4][4]; for (int j = 0; j < 4; j++) { if (!all && !(bits(m) >> j & 1)) { memset(v[j], 0, 16); continue; } float l = base + (f->reglod ? q->lod[j] : 0), u = co[0][j], w = co[1][j]; if (f->unn) u /= W, w /= H; u += f->ox / W; w += f->oy / H; if (!(l > (float)lo)) l = (float)lo; if (l > (float)hi) l = (float)hi; bool lin = (base <= 0 ? mag : mn) == 1; if (mip == 2) l = 0;
			if (mip == 1 && l > (float)(int)l) { int a = (int)l; float fr = l - (float)a, c0[4], c1[4]; sample(t, k, a, lin, u, w, c0); sample(t, k, a + 1, lin, u, w, c1); for (int i = 0; i < 4; i++) v[j][i] = c0[i] + (c1[i] - c0[i]) * fr; } else sample(t, k, (int)(l + (mip == 1 ? 0 : .5f)), lin, u, w, v[j]); }
		u32 sw = k[3] >> 1 & 0xFFF, sg = k[0] >> 2 & 255; if (sg) problem("software chip: a signed texture"); for (int c = 0; c < 4; c++) { u32 z = sw >> (3 * c) & 7; out[c] = z < 4 ? (F){ v[0][z], v[1][z], v[2][z], v[3][z] } : SPLAT(z == 5 ? 1.0f : 0.0f); }
		int e = sb_(k[3], 13, 6); if (e) for (int c = 0; c < 4; c++) out[c] *= ldexpf(1, e); }
	for (int c = 0; c < 4; c++) { u32 z = f->dsw >> (3 * c) & 7; if (z == 7) continue; put4(&q->r[f->dst], c, z < 4 ? out[z] : SPLAT(z == 5 ? 1.0f : 0.0f), m, all); }
}
static inline F sat(F a) { return (F)_mm_min_ps(_mm_max_ps((__m128)a, _mm_setzero_ps()), _mm_set1_ps(1)); }
static void source(const Run *q, const Alu *a, int k, u32 cb, F *o)
{
	F v[4]; if (a->s[k].temp) memcpy(v, q->r[a->s[k].reg].c, sizeof v);
	else if (!a->s[k].rel) { const u32 *c = &R[cb + a->s[k].reg * 4]; for (int i = 0; i < 4; i++) v[i] = SPLAT(fbits(c[i])); }
	else for (int j = 0; j < 4; j++) { int n = a->s[k].reg + (a->relreg ? q->a0[j] : q->al); if (n < 0 || n > 255) { problem("software chip: constant %d", n); n = 0; } const u32 *c = &R[cb + (u32)n * 4]; for (int i = 0; i < 4; i++) v[i][j] = fbits(c[i]); }
	for (int i = 0; i < 4; i++) { F x = v[a->s[k].sw[i]]; if (a->s[k].abs) x = (F)((I)x & 0x7FFFFFFF); o[i] = a->s[k].neg ? -x : x; }
}
#define ONE_(m) sel((I)(m), SPLAT(1), SPLAT(0))
static void alu(Run *q, const Alu *a, u32 cb, I m, bool all)
{
	F s[3][4], v[4]; source(q, a, 0, cb, s[0]); if (a->vop < 8 || a->vop > 10) source(q, a, 1, cb, s[1]); source(q, a, 2, cb, s[2]); const F *A = s[0], *B = s[1], *C = s[2];
	switch (a->vop) {
	case 0: for (int i = 0; i < 4; i++) v[i] = A[i] + B[i]; break; case 1: for (int i = 0; i < 4; i++) v[i] = mul0(A[i], B[i]); break; case 2: for (int i = 0; i < 4; i++) v[i] = sel(A[i] >= B[i], A[i], B[i]); break; case 3: for (int i = 0; i < 4; i++) v[i] = sel(A[i] < B[i], A[i], B[i]); break;
	case 4: for (int i = 0; i < 4; i++) v[i] = ONE_(A[i] == B[i]); break; case 5: for (int i = 0; i < 4; i++) v[i] = ONE_(A[i] > B[i]); break; case 6: for (int i = 0; i < 4; i++) v[i] = ONE_(A[i] >= B[i]); break; case 7: for (int i = 0; i < 4; i++) v[i] = ONE_(A[i] != B[i]); break;
	case 8: for (int i = 0; i < 4; i++) v[i] = A[i] - fl(A[i]); break; case 9: for (int i = 0; i < 4; i++) v[i] = (F)_mm_round_ps((__m128)A[i], _MM_FROUND_TO_ZERO | _MM_FROUND_NO_EXC); break; case 10: for (int i = 0; i < 4; i++) v[i] = fl(A[i]); break; case 11: for (int i = 0; i < 4; i++) v[i] = mul0(A[i], B[i]) + C[i]; break;
	case 12: for (int i = 0; i < 4; i++) v[i] = sel(A[i] == 0, B[i], C[i]); break; case 13: for (int i = 0; i < 4; i++) v[i] = sel(A[i] >= 0, B[i], C[i]); break; case 14: for (int i = 0; i < 4; i++) v[i] = sel(A[i] > 0, B[i], C[i]); break;
	case 15: v[0] = v[1] = v[2] = v[3] = mul0(A[0], B[0]) + mul0(A[1], B[1]) + mul0(A[2], B[2]) + mul0(A[3], B[3]); break; case 16: v[0] = v[1] = v[2] = v[3] = mul0(A[0], B[0]) + mul0(A[1], B[1]) + mul0(A[2], B[2]); break; case 17: v[0] = v[1] = v[2] = v[3] = mul0(A[0], B[0]) + mul0(A[1], B[1]) + C[0]; break;
	case 19: { F x = sel(A[0] >= A[1], A[0], A[1]), y = sel(A[2] >= A[3], A[2], A[3]); v[0] = v[1] = v[2] = v[3] = sel(x >= y, x, y); break; }
	case 24: case 25: case 26: case 27: { I k = { 0 }; for (int i = 0; i < 4; i++) k |= a->vop == 24 ? (I)(A[i] == B[i]) : a->vop == 25 ? (I)(A[i] > B[i]) : a->vop == 26 ? (I)(A[i] >= B[i]) : (I)(A[i] != B[i]); q->dead |= k & m; v[0] = v[1] = v[2] = v[3] = ONE_(k); break; }
	case 28: v[0] = SPLAT(1); v[1] = mul0(A[1], B[1]); v[2] = A[2]; v[3] = B[3]; break;
	default: problem("software chip: vector instruction %u", a->vop); return; }
	F x = C[3], y = C[0], z; if (a->sconst) { F t = q->r[a->ctemp].c[a->s[2].sw[0]]; if (a->absc) t = (F)((I)t & 0x7FFFFFFF); y = a->s[2].neg ? -t : t; if (a->both) x = y; }
	switch (a->sop) {
	case 0: case 44: z = x + y; break; case 1: z = x + q->ps; break; case 2: case 42: z = mul0(x, y); break; case 3: z = mul0(x, q->ps); break; case 5: z = sel(x >= y, x, y); break; case 6: z = sel(x < y, x, y); break; case 7: z = ONE_(x == 0); break; case 8: z = ONE_(x > 0); break; case 9: z = ONE_(x >= 0); break; case 10: z = ONE_(x != 0); break;
	case 11: z = x - fl(x); break; case 12: z = (F)_mm_round_ps((__m128)x, _MM_FROUND_TO_ZERO | _MM_FROUND_NO_EXC); break; case 13: z = fl(x); break; case 14: z = each(x, exp2f); break; case 15: z = each(x, log2f); z = sel(z == SPLAT(-INFINITY), SPLAT(-FLT_MAX), z); break; case 16: z = each(x, log2f); break;
	case 17: z = 1 / x; z = sel(z == SPLAT(INFINITY), SPLAT(FLT_MAX), sel(z == SPLAT(-INFINITY), SPLAT(-FLT_MAX), z)); break; case 18: z = 1 / x; z = sel((I)(z == SPLAT(INFINITY)) | (I)(z == SPLAT(-INFINITY)), SPLAT(0), z); break; case 19: z = 1 / x; break;
	case 20: z = 1 / (F)_mm_sqrt_ps((__m128)x); z = sel(z == SPLAT(INFINITY), SPLAT(FLT_MAX), z); break; case 21: z = 1 / (F)_mm_sqrt_ps((__m128)x); z = sel(z == SPLAT(INFINITY), SPLAT(0), z); break; case 22: z = 1 / (F)_mm_sqrt_ps((__m128)x); break;
	case 23: case 24: for (int j = 0; j < 4; j++) if (bits(m) >> j & 1) { float t = a->sop == 23 ? floorf(x[j] + .5f) : floorf(x[j]); q->a0[j] = (int)(t < -256 ? -256 : t > 255 ? 255 : t); } z = sel(x >= y, x, y); break;
	case 25: case 46: z = x - y; break; case 26: z = x - q->ps; break; case 27: case 28: case 29: case 30: { I t = a->sop == 27 ? (I)(x == 0) : a->sop == 28 ? (I)(x != 0) : a->sop == 29 ? (I)(x > 0) : (I)(x >= 0); q->p0 = (t & m) | (q->p0 & ~m); z = sel(t, SPLAT(0), SPLAT(1)); break; }
	case 35: case 36: case 37: case 38: case 39: { I t = a->sop == 35 ? (I)(x == 0) : a->sop == 36 ? (I)(x > 0) : a->sop == 37 ? (I)(x >= 0) : a->sop == 38 ? (I)(x != 0) : (I)(x == 1); q->dead |= t & m; z = ONE_(t); break; }
	case 40: z = (F)_mm_sqrt_ps((__m128)x); break; case 48: z = each(x, sinf); break; case 49: z = each(x, cosf); break; case 50: z = q->ps; break; default: problem("software chip: scalar instruction %u", a->sop); return; }
	if (a->vc) for (int i = 0; i < 4; i++) v[i] = sat(v[i]); if (a->sc) z = sat(z);
	V4 *d = a->exp ? &q->ex[a->vd] : &q->r[a->vd], *e = a->exp ? d : &q->r[a->sd]; for (int i = 0; i < 4; i++) { if (a->vm >> i & 1) put4(d, i, v[i], m, all); if (a->c1 >> i & 1) put4(d, i, SPLAT(1), m, all); if (a->c0 >> i & 1) put4(d, i, SPLAT(0), m, all); } for (int i = 0; i < 4; i++) if (a->sm >> i & 1) put4(e, i, z, m, all); q->ps = all ? z : sel(m, z, q->ps);
}
static void go(const Prog *p, Run *q, bool ps)
{
	u32 cb = ps ? 0x4400 : 0x4000; const I ALL = { -1, -1, -1, -1 }; q->p0 = q->dead = (I){ 0 }; q->ps = q->lod = SPLAT(0); memset(q->a0, 0, sizeof q->a0); q->al = 0; struct { int done, count; } st[4]; int sp = 0; long steps = 0;
	for (int pc = 0; pc < p->ncf;) {
		const Cf *c = &p->cf[pc]; int next = pc + 1; if (++steps > 100000) { problem("software chip: a shader that never ends"); return; }
		if ((c->op >= 1 && c->op <= 6) || c->op == 13 || c->op == 14) {
			bool pr = c->op >= 5, bo = c->op == 3 || c->op == 4; I on = pr ? (c->cond ? q->p0 : ~q->p0) : ALL; if (bo && (R[0x4900 + c->boolc / 32] >> (c->boolc % 32) & 1) != c->cond) on = (I){ 0 }; int any = bits(on);
			if (any) { for (int i = 0; i < c->n; i++) { const Ins *n = &p->in[c->at + i]; I m = on; if (n->fetch ? n->f.pred : n->a.pred) { m &= (n->fetch ? n->f.pcond : n->a.pcond) ? q->p0 : ~q->p0; if (!bits(m)) continue; } bool all = bits(m) == 15; q->n++; q->nt += n->fetch && n->f.op == 1 ? 1 : 0; if (!n->fetch) alu(q, &n->a, cb, m, all); else if (!n->f.op) vfetch(q, &n->f, m, all); else tfetch(q, &n->f, m, all, ps); } if (c->op == 2 || c->op == 4 || c->op == 6 || c->op == 14) return; }
		} else if (c->op == 7) { u32 lc = R[0x4908 + c->loop]; if (!(lc & 255)) next = c->at; else if (sp == 4) { problem("software chip: loops too deep"); return; } else { st[sp].done = 0; st[sp++].count = (int)(lc & 255); q->al = (int)(lc >> 8 & 255); } }
		else if (c->op == 8) { bool br = c->brk && (c->cond ? bits(q->p0) == 15 : bits(q->p0) == 0); u32 lc = R[0x4908 + c->loop]; if (++st[sp - 1].done < st[sp - 1].count && !br) { next = c->at; q->al += (int8_t)(lc >> 16); } else sp--; }
		pc = next; }
}
// ---- triangles
typedef struct { float p[4]; float a[16][4]; } Vt; typedef struct { double x[3], y[3]; float z[3], iw[3]; const Vt *v[3]; int x0, x1, y0, y1; double area; bool back; } Tri;
long tx_gen; static double chip_time; static long px_done, tri_done; static int chip_bad;
static inline double edge(const Tri *t, int i, double x, double y) { int a = (i + 1) % 3, b = (i + 2) % 3; return (t->x[b] - t->x[a]) * (y - t->y[a]) - (t->y[b] - t->y[a]) * (x - t->x[a]); }
static inline float factor(u32 f, const float *s, const float *d, int c) { switch (f) { case 0: return 0; case 1: return 1; case 4: return s[c]; case 5: return 1 - s[c]; case 6: return s[3]; case 7: return 1 - s[3]; case 8: return d[c]; case 9: return 1 - d[c]; case 10: return d[3]; case 11: return 1 - d[3]; default: return 1; } }
static inline float comb(u32 op, float s, float d, float fs, float fd) { return op == 0 ? s * fs + d * fd : op == 1 ? s * fs - d * fd : op == 2 ? fminf(s, d) : op == 3 ? fmaxf(s, d) : d * fd - s * fs; }
static inline bool passes(u32 fn, u32 a, u32 b) { switch (fn) { case 0: return false; case 1: return a < b; case 2: return a == b; case 3: return a <= b; case 4: return a > b; case 5: return a != b; case 6: return a >= b; default: return true; } }
typedef struct { const Prog *ps; u32 mode, dc, bc, mask, cbase, dbase, pitch; int nint, where; float off, slope; } State;
static long band(const State *s, const Tri *tris, int nt, int y0, int y1)
{
	long done = 0, quads = 0; Run q; memset(&q, 0, sizeof q); const bool coarse = R[0x2203] & 2;
	for (int k = 0; k < nt; k++) {
		const Tri *t = &tris[k]; int by0 = t->y0 > y0 ? t->y0 : y0, by1 = t->y1 < y1 ? t->y1 : y1; if (by0 >= by1) continue; const double inv = 1 / t->area; double sx[3], sy[3]; for (int i = 0; i < 3; i++) { int a = (i + 1) % 3, b = (i + 2) % 3; sx[i] = -(t->y[b] - t->y[a]); sy[i] = t->x[b] - t->x[a]; }
		double zx = 0, zy = 0; for (int i = 0; i < 3; i++) zx += sx[i] * inv * t->z[i], zy += sy[i] * inv * t->z[i]; double zoff = s->off + s->slope * fmax(fabs(zx), fabs(zy));
		for (int y = by0 & ~1; y < by1; y += 2) for (int x = t->x0 & ~1; x < t->x1; x += 2) {
			int cover = 0; double e[4][3]; for (int j = 0; j < 4; j++) { int X = x + (j & 1), Y = y + (j >> 1); bool in = true; for (int i = 0; i < 3; i++) { double v = edge(t, i, X, Y); e[j][i] = v; if (v < 0 || (v == 0 && !(sx[i] > 0 || (sx[i] == 0 && sy[i] > 0)))) in = false; } if (in && X >= t->x0 && X < t->x1 && Y >= by0 && Y < by1) cover |= 1 << j; }
			if (!cover) continue; quads += !coarse; u32 zq[4]; if (s->dc & 2) { for (int j = 0; j < 4; j++) if (cover >> j & 1) { double z = (e[j][0] * t->z[0] + e[j][1] * t->z[1] + e[j][2] * t->z[2]) * inv + zoff; z = z < 0 ? 0 : z > 1 ? 1 : z; zq[j] = (u32)(z * 16777215 + .5); if (!passes(s->dc >> 4 & 7, zq[j], *px_at(s->dbase, s->pitch, x + (j & 1), y + (j >> 1)) >> 8)) cover &= ~(1 << j); } if (!cover) continue; } quads += coarse;
			if (s->ps && (s->mask || s->ps->kills)) {
				F w0, w1, w2; for (int j = 0; j < 4; j++) { double a = e[j][0] * inv * t->iw[0], b = e[j][1] * inv * t->iw[1], c = e[j][2] * inv * t->iw[2], d = 1 / (a + b + c); w0[j] = (float)(a * d); w1[j] = (float)(b * d); w2[j] = (float)(c * d); }
				memset(q.r, 0, sizeof q.r); for (int i = 0; i < s->nint; i++) for (int c = 0; c < 4; c++) q.r[i].c[c] = w0 * t->v[0]->a[i][c] + w1 * t->v[1]->a[i][c] + w2 * t->v[2]->a[i][c]; if (s->where >= 0) { q.r[s->where].c[0] = (F){ (float)x, (float)(x + 1), (float)x, (float)(x + 1) }; if (t->back) q.r[s->where].c[0] = -q.r[s->where].c[0]; q.r[s->where].c[1] = (F){ (float)y, (float)y, (float)(y + 1), (float)(y + 1) }; }      // the pixel's place, below zero on a back side
				memset(q.ex, 0, 4 * sizeof(F)); go(s->ps, &q, true); cover &= ~bits(q.dead); if (!cover) continue; }
			for (int j = 0; j < 4; j++) if (cover >> j & 1) { int X = x + (j & 1), Y = y + (j >> 1); done++; if ((s->dc & 6) == 6) { u32 *d = px_at(s->dbase, s->pitch, X, Y); *d = zq[j] << 8 | (*d & 255); }
				if (s->mask && s->ps) { float o[4], d[4], r[4]; u32 *c = px_at(s->cbase, s->pitch, X, Y); for (int i = 0; i < 4; i++) { float v = q.ex[0].c[i][j]; if (v != v) chip_bad++; o[i] = v > 0 ? v < 1 ? v : 1 : 0; d[i] = (float)(*c >> (8 * i) & 255) / 255; } if (s->bc == 0x00010001) memcpy(r, o, 16); else for (int i = 0; i < 4; i++) { u32 b = i == 3 ? s->bc >> 16 : s->bc; r[i] = comb(b >> 5 & 7, o[i], d[i], factor(b & 31, o, d, i), factor(b >> 8 & 31, o, d, i)); } u32 n = *c; for (int i = 0; i < 4; i++) if (s->mask >> i & 1) { float v = r[i] > 0 ? r[i] < 1 ? r[i] : 1 : 0; n = (n & ~(255u << (8 * i))) | (u32)(v * 255 + .5f) << (8 * i); } *c = n; if (owner) owner[Y * 1280 + X] = owner_now; } } }
	}
#pragma omp atomic
	shader_ins += q.n;
#pragma omp atomic
	shader_tex += q.nt;
	if (s->ps && (s->mask || s->ps->kills)) {
#pragma omp atomic
		chip_ins += quads * s->ps->len; }
	return done;
}
static int clip(const Vt *in, Vt *out)      // against near, far and a wide frame around the picture; a fan of what is left
{
	Vt a[16], b[16]; int n = 3; memcpy(a, in, 3 * sizeof *in); for (int pl = 0; pl < 7 && n; pl++) { int m = 0; float d[16]; for (int i = 0; i < n; i++) { const float *p = a[i].p, g_ = p[3] * 16; d[i] = pl == 0 ? p[3] - 1e-6f : pl == 1 ? p[2] : pl == 2 ? p[3] - p[2] : pl == 3 ? g_ - p[0] : pl == 4 ? g_ + p[0] : pl == 5 ? g_ - p[1] : g_ + p[1]; }
		for (int i = 0; i < n; i++) { int j = (i + 1) % n; if (d[i] >= 0) b[m++] = a[i]; if ((d[i] >= 0) != (d[j] >= 0)) { float t = d[i] / (d[i] - d[j]); Vt *o = &b[m++]; for (int c = 0; c < 68; c++) ((float *)o)[c] = ((float *)&a[i])[c] + (((float *)&a[j])[c] - ((float *)&a[i])[c]) * t; } } n = m; memcpy(a, b, (size_t)n * sizeof *a); }
	memcpy(out, a, (size_t)n * sizeof *a); return n;
}
static u32 *resolved_at; static u32 res_addr, res_w, res_h, res_info; static bool res_depth;      // the last copy out, for whoever wants to look at it
static u32 swap_bytes(u32 v, u32 e) { return e == 2 ? __builtin_bswap32(v) : e == 1 ? (v << 8 & 0xFF00FF00) | (v >> 8 & 0xFF00FF) : v; }
static void copy_out(void)
{
	u32 c = R[0x2318], d = R[0x2319] & 0x1FFFFFFF, pitch = R[0x231A] & 0x3FFF, hgt = R[0x231A] >> 16 & 0x3FFF, info = R[0x231B], tl = R[0x2081], br = R[0x2082], sp = (R[0x2000] & 0x3FFF) / 80, cmd = c >> 20 & 3; int x0 = tl & 0x7FFF, y0 = tl >> 16 & 0x7FFF, x1 = br & 0x7FFF, y1 = br >> 16 & 0x7FFF; bool dep = (c & 7) == 4; u32 base = dep ? R[0x2002] & 0xFFF : R[0x2001] & 0xFFF;
	if (R[0x2000] >> 16 & 3) problem("software chip: more than one sample a pixel"); if (cmd != 3) {
		for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) { u32 v = *px_at(base, sp, x, y); if (info >> 24 & 1) v = (v & 0xFF00FF00) | (v >> 16 & 255) | (v & 255) << 16; if (dep) { } *(u32 *)(mem + PHYS + d + tiled((u32)x, (u32)y, pitch, 2)) = swap_bytes(v, info & 7); }
		overwritten(d, pitch * up((u32)y1, 32) * 4); tx_gen++; resolved_at = (u32 *)(mem + PHYS + d); res_addr = d; res_w = pitch; res_h = hgt; res_info = info; res_depth = dep; }
	if (c & 256) for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) *px_at(R[0x2001] & 0xFFF, sp, x, y) = R[0x231E]; if (c & 512) for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) *px_at(R[0x2002] & 0xFFF, sp, x, y) = R[0x231D];
}
// A copy that is in the console's memory, as a picture. Depth as grey, the nearer the darker.
static void save(const char *file, u32 at, u32 w, u32 h, u32 info, bool dep)
{
	FILE *f = fopen(file, "wb"); if (!f) return; fprintf(f, "P6\n%u %u\n255\n", w, h); for (u32 y = 0; y < h; y++) for (u32 x = 0; x < w; x++) { u32 v = swap_bytes(*(u32 *)(mem + PHYS + at + tiled(x, y, w, 2)), info & 7); u8 o[3]; if (dep) { double z = (double)(v >> 8) / 16777215; z = .06 * 7000 / (7000 - z * (7000 - .06)); u8 k = (u8)(255 * z / (z + 20)); o[0] = o[1] = o[2] = k; } else { if (info >> 24 & 1) v = (v & 0xFF00FF00) | (v >> 16 & 255) | (v & 255) << 16; o[0] = (u8)v; o[1] = (u8)(v >> 8); o[2] = (u8)(v >> 16); } fwrite(o, 1, 3, f); } fclose(f);
}
static void xenos_draw(u32 init, u32 base, bool dma)
{
	if (!EDRAM) EDRAM = calloc(TILES * TILE_PX, 4); u32 mode = R[0x2208] & 7, prim = init & 63, n = init >> 16; if (mode == 6) { copy_out(); return; } if (mode != 4 && mode != 5) return; if (prim == 1 || prim == 8) return; if (prim != 4) { problem("software chip: shape %u", prim); return; } if (!vs_n || !n) return;
	const Prog *vp = program(vs_at, vs_n), *pp = mode == 4 && ps_n ? program(ps_at, ps_n) : NULL; u32 wide = init >> 11 & 1, a = base & 0x1FFFFFFF, hi = 0; u32 *ix = malloc(n * 4); for (u32 i = 0; i < n; i++) { ix[i] = !dma ? i : wide ? g(a + i * 4) : rd16(PHYS + a + i * 2); if (ix[i] > hi) hi = ix[i]; }
	int *slot = malloc((hi + 1) * 4ul); u32 *uni = malloc(n * 4); memset(slot, 255, (hi + 1) * 4ul); int nu = 0; for (u32 i = 0; i < n; i++) if (slot[ix[i]] < 0) { slot[ix[i]] = nu; uni[nu++] = ix[i]; }
	Vt *v = malloc((size_t)(nu + 4) * sizeof *v); u32 pg = R[0x2180]; int nint = (int)(pg >> 20 & 15) + 1; int (*got)[2] = twin ? malloc((size_t)(nu + 4) * sizeof *got) : NULL;
#pragma omp parallel for schedule(dynamic, 64)
	for (int i = 0; i < nu; i += 4) { Run q; memset(&q, 0, sizeof q); memset(q.at, 255, sizeof q.at); for (int j = 0; j < 4; j++) q.r[0].c[0][j] = (float)uni[i + j < nu ? i + j : i]; go(vp, &q, false); if (got) for (int j = 0; j < 4 && i + j < nu; j++) got[i + j][0] = q.at[0][j], got[i + j][1] = q.at[1][j]; for (int j = 0; j < 4 && i + j < nu; j++) { for (int c = 0; c < 4; c++) { v[i + j].p[c] = q.ex[62].c[c][j]; for (int k = 0; k < 16; k++) v[i + j].a[k][c] = q.ex[k].c[c][j]; } }
#pragma omp atomic
		shader_ins += q.n;
	}
	if (tell) { for (int i = 0; i < 48; i++) { const u32 *c = &R[0x4000 + (28 + i) * 4]; if (c[0] | c[1] | c[2] | c[3]) printf("  c%d %g %g %g %g\n", 28 + i, fbits(c[0]), fbits(c[1]), fbits(c[2]), fbits(c[3])); } for (int i = 0; i < 32; i++) { const u32 *c = &R[0x4800 + i * 6]; if ((c[0] & 3) == 2) printf("  t%d %08X %08X %08X %08X %08X %08X  %ux%u format %u\n", i, c[0], c[1], c[2], c[3], c[4], c[5], (c[2] & 0x1FFF) + 1, (c[2] >> 13 & 0x1FFF) + 1, c[1] & 63); } for (int i = 0; i < nu && i < 1200; i++) { printf("  v%u pos %g %g %g %g", uni[i], v[i].p[0], v[i].p[1], v[i].p[2], v[i].p[3]); for (int k = 0; k < nint; k++) printf(" | %g %g %g %g", v[i].a[k][0], v[i].a[k][1], v[i].a[k][2], v[i].a[k][3]); putchar('\n'); } }
	int nt = (int)n / 3, cap = nt * 2 + 64, m = 0; Tri *tr = malloc((size_t)cap * sizeof *tr); typedef struct Pool { struct Pool *next; int n; Vt v[1024]; } Pool; Pool *pool = NULL; float X0 = fbits(R[0x2110]), XS = fbits(R[0x210F]), Y0 = fbits(R[0x2112]), YS = fbits(R[0x2111]), ZS = fbits(R[0x2113]), Z0 = fbits(R[0x2114]); u32 sc = R[0x2205], sb = R[0x2082], st = R[0x2081]; int cx0 = st & 0x7FFF, cy0 = st >> 16 & 0x7FFF, cx1 = sb & 0x7FFF, cy1 = sb >> 16 & 0x7FFF;
	for (int i = 0; i < nt; i++) {
		Vt *p[3]; bool nan = false, plain = true; for (int k = 0; k < 3; k++) { p[k] = &v[slot[ix[i * 3 + k]]]; const float *c = p[k]->p; for (int j = 0; j < 4; j++) if (c[j] != c[j] || fabsf(c[j]) > 1e30f) nan = true; float g_ = c[3] * 16; if (!(c[3] > 1e-6f && c[2] >= 0 && c[2] <= c[3] && fabsf(c[0]) < g_ && fabsf(c[1]) < g_)) plain = false; } if (nan) { chip_bad++; continue; } int cnt = 3; Vt *q[12] = { p[0], p[1], p[2] };
		if (!plain) { Vt in[3] = { *p[0], *p[1], *p[2] }, o[16]; cnt = clip(in, o); if (cnt < 3) continue; if (!pool || pool->n + cnt > 1024) { Pool *nw = malloc(sizeof *nw); nw->next = pool; nw->n = 0; pool = nw; } for (int k = 0; k < cnt; k++) { q[k] = &pool->v[pool->n++]; *q[k] = o[k]; } }
		for (int k = 1; k + 1 < cnt; k++) { if (m == cap) tr = realloc(tr, (size_t)(cap *= 2) * sizeof *tr); Tri *t = &tr[m]; Vt *w[3] = { q[0], q[k], q[k + 1] }; double lx = 1e9, hx = -1e9, ly = 1e9, hy = -1e9; for (int j = 0; j < 3; j++) { double iw = 1.0 / w[j]->p[3], x = X0 + XS * w[j]->p[0] * iw, y = Y0 + YS * w[j]->p[1] * iw; x = floor(x * 16 + .5) / 16; y = floor(y * 16 + .5) / 16; t->x[j] = x; t->y[j] = y; t->z[j] = (float)(Z0 + ZS * w[j]->p[2] * iw); t->iw[j] = (float)iw; t->v[j] = w[j]; lx = fmin(lx, x); hx = fmax(hx, x); ly = fmin(ly, y); hy = fmax(hy, y); }
			double ar = (t->x[1] - t->x[0]) * (t->y[2] - t->y[0]) - (t->y[1] - t->y[0]) * (t->x[2] - t->x[0]); if (ar == 0) continue; bool cw = ar > 0, front = (sc >> 2 & 1) ? cw : !cw; if ((front && (sc & 1)) || (!front && (sc & 2))) continue; if (!cw) { double tx = t->x[1], ty = t->y[1]; float tz = t->z[1], ti = t->iw[1]; const Vt *tv = t->v[1]; t->x[1] = t->x[2]; t->y[1] = t->y[2]; t->z[1] = t->z[2]; t->iw[1] = t->iw[2]; t->v[1] = t->v[2]; t->x[2] = tx; t->y[2] = ty; t->z[2] = tz; t->iw[2] = ti; t->v[2] = tv; ar = -ar; }
			t->area = ar; t->back = !front; t->x0 = (int)fmax(ceil(lx), cx0); t->x1 = (int)fmin(floor(hx) + 1, cx1); t->y0 = (int)fmax(ceil(ly), cy0); t->y1 = (int)fmin(floor(hy) + 1, cy1); if (t->x0 < t->x1 && t->y0 < t->y1) m++; }
	}
	State s = { .ps = pp, .mode = mode, .dc = R[0x2200], .bc = R[0x2201] & 0x1FFF1FFF, .mask = mode == 4 ? R[0x2104] & 15 : 0, .cbase = R[0x2001] & 0xFFF, .dbase = R[0x2002] & 0xFFF, .pitch = (R[0x2000] & 0x3FFF) / 80, .nint = nint, .where = pg >> 18 & 1 ? (int)(R[0x2181] >> 8 & 255) : -1, .off = sc >> 11 & 1 ? fbits(R[0x2381]) : 0, .slope = sc >> 11 & 1 ? fbits(R[0x2380]) / 16 : 0 }; int bn = (cy1 - cy0 + 15) / 16; long done = 0; if (s.dc & 1) problem("software chip: stencil");
	if (m) {
#pragma omp parallel for schedule(dynamic, 1) reduction(+ : done)
		for (int b = 0; b < bn; b++) done += band(&s, tr, m, cy0 + b * 16, cy0 + b * 16 + 16 < cy1 ? cy0 + b * 16 + 16 : cy1);
	}
	if (twin) twin(n, ix, slot, got); free(got); px_done += done; tri_done += m; while (pool) { Pool *x = pool->next; free(pool); pool = x; } free(tr); free(v); free(slot); free(uni); free(ix);
}
// ---- one picture in a file: the registers before it, every write and draw of it, and the memory after it. The processor writes nothing a picture still needs
enum { LOG_VS = 0x10000, LOG_PS, LOG_DRAW, LOG_DRAW_IDX };
#ifdef REPLAY
static u32 (*rlog)[3], rlog_n; static bool rload(const char *file)
{
	FILE *f = fopen(file, "rb"); if (!f) return false; mem = mmap(NULL, 0x20000000, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0); u32 h[6]; if (fread(h, 4, 6, f) != 6 || fread(R, 4, 0x8000, f) != 0x8000) return false; vs_at = h[0]; vs_n = h[1]; ps_at = h[2]; ps_n = h[3]; rlog_n = h[4]; rlog = malloc(rlog_n * 12ul); if (fread(rlog, 12, rlog_n, f) != rlog_n) return false; u32 pg; while (fread(&pg, 4, 1, f) == 1) if (fread(mem + pg * 65536ul, 1, 65536, f) != 65536) return false; fclose(f); return true;
}
#ifndef COMPARE
//   xenos FILE OUT [to=N] [skip=A-B] [list=1] [pixel=X,Y] [draw=N]     draws it; OUT.ppm is the last copy to the screen, OUT_n.ppm every copy. pixel: who paints it. draw: one draw's corners and constants
int main(int argc, char **argv)
{
	if (argc < 3) { puts("xenos FILE OUT [to=N] [skip=A-B] [list=1] [copies=0]"); return 2; } int to = 1 << 30, s0 = -1, s1 = -1, list = 0, copies = 1, X = -1, Y = 0, one = -1; for (int i = 3; i < argc; i++) { if (sscanf(argv[i], "to=%d", &to) == 1 || sscanf(argv[i], "list=%d", &list) == 1 || sscanf(argv[i], "copies=%d", &copies) == 1 || sscanf(argv[i], "pixel=%d,%d", &X, &Y) == 2 || sscanf(argv[i], "draw=%d", &one) == 1) continue; if (sscanf(argv[i], "skip=%d-%d", &s0, &s1) == 2) continue; printf("no setting %s\n", argv[i]); return 2; }
	if (!rload(argv[1])) { puts("no such picture"); return 2; } u32 n = rlog_n, (*l)[3] = rlog;
	int d = 0, c = 0; double t = host(); for (u32 i = 0; i < n; i++) { u32 *e = l[i]; if (e[0] < 0x8000) { R[e[0]] = e[1]; continue; } if (e[0] == LOG_VS) { vs_at = e[1]; vs_n = e[2]; continue; } if (e[0] == LOG_PS) { ps_at = e[1]; ps_n = e[2]; continue; } int k = d++; bool copy = (R[0x2208] & 7) == 6; if (!copy && (k > to || (k >= s0 && k <= s1))) continue;
		long p0 = px_done, t0 = tri_done, i0 = shader_ins, x0 = shader_tex, r0 = chip_ins; int b0 = chip_bad; double h0 = host(); resolved_at = NULL; u32 *at = X >= 0 && EDRAM && !copy ? px_at(R[0x2001] & 0xFFF, (R[0x2000] & 0x3FFF) / 80, X, Y) : NULL, was = at ? *at : 0; tell = k == one; xenos_draw(e[1], e[2], e[0] == LOG_DRAW_IDX); tell = false; if (at && *at != was) printf("%4d paints %d,%d: %08X, was %08X, vs %08X ps %08X, target %u\n", k, X, Y, *at, was, vs_at, ps_at, R[0x2000] & 0x3FFF); if (list && !copy) printf("%4d vs %08X ps %08X %6u corners  %6ld triangles %8ld pixels %9ld steps %8ld textures  chip %9ld%s  %5.2f s  target %u state %X mask %X%s\n", k, vs_at, ps_at, e[1] >> 16, tri_done - t0, px_done - p0, shader_ins - i0, shader_tex - x0, chip_ins - r0, R[0x2203] & 2 ? " coarse" : "", host() - h0, R[0x2000] & 0x3FFF, R[0x2200], R[0x2104], chip_bad > b0 ? "  NOT A NUMBER" : "");
		if (copy && resolved_at) { char q[600]; snprintf(q, sizeof q, "%s_%d.ppm", argv[2], c++); if (list) printf("%4d copy to %08X %ux%u%s\n", k, res_addr, res_w, res_h, res_depth ? " depth" : ""); if (copies) save(q, res_addr, res_w, res_h, res_info, res_depth); if (!res_depth && !(res_info & 7)) { snprintf(q, sizeof q, "%s.ppm", argv[2]); save(q, res_addr, res_w, res_h, res_info, false); } } }
	printf("%d draws, %ld pixels, %ld shader steps and %ld texture reads (each for four pixels or corners); pixel steps on the chip %ld; %d not-a-numbers, %d problems, %.1f s\n", d, px_done, shader_ins, shader_tex, chip_ins, chip_bad, problems, host() - t); return 0;
}
#endif
#else
static u32 (*rec)[3], rec_n, rec_cap; static bool rec_on; static u32 *rec_R; static u32 rec_h[6];
static void note(u32 a, u32 b, u32 c) { if (!rec_on) return; if (rec_n == rec_cap) rec = realloc(rec, (rec_cap = rec_cap ? rec_cap * 2 : 1 << 20) * 12ul); rec[rec_n][0] = a; rec[rec_n][1] = b; rec[rec_n++][2] = c; }
static void rec_start(void) { rec_on = true; rec_n = 0; rec_R = malloc(sizeof R); memcpy(rec_R, R, sizeof R); rec_h[0] = vs_at; rec_h[1] = vs_n; rec_h[2] = ps_at; rec_h[3] = ps_n; }
static void rec_save(const char *file) { rec_on = false; rec_h[4] = rec_n; FILE *f = fopen(file, "wb"); if (!f) return; fwrite(rec_h, 4, 6, f); fwrite(rec_R, 4, 0x8000, f); fwrite(rec, 12, rec_n, f); for (u32 p = 0; p < 0x20000000 / 65536; p++) { const u64 *q = (u64 *)(mem + PHYS + p * 65536ul); bool any = false; for (int i = 0; i < 8192 && !any; i++) any = q[i]; if (any) { fwrite(&p, 4, 1, f); fwrite(q, 1, 65536, f); } } fclose(f); }
// Each draw goes through here. Shadows and the machine's little display are drawn always, as the chosen picture may use an old one; the rest only in the chosen picture
static u32 o_shot; static char o_shot_file[600], o_first[40];      // first=PROGRAM: the picture in which the game first uses it, +N: N pictures later
static u32 pics, o_later;
static void chip(u32 init, u32 base, bool dma)
{
	if (!o_shot || pics >= o_shot) return; bool copy = (R[0x2208] & 7) == 6, now_ = pics == o_shot - 1; if (now_ && !rec_on && !rec) rec_start(); note(dma ? LOG_DRAW_IDX : LOG_DRAW, init, base); double t = host(); if (copy || now_ || !(R[0x2104] & 15) || (R[0x2000] & 0x3FFF) <= 320) { resolved_at = NULL; if (copy && !now_ && (R[0x2318] & 7) != 4 && !(R[0x2318] & 768) && (R[0x2000] & 0x3FFF) > 320) { } else xenos_draw(init, base, dma); }
	if (copy && (R[0x2318] >> 20 & 3) != 3 && (R[0x2318] & 7) != 4 && !(R[0x231B] & 7)) { pics++; if (now_) { char q[640]; snprintf(q, sizeof q, "%s.ppm", o_shot_file); save(q, res_addr, res_w, res_h, res_info, false); snprintf(q, sizeof q, "%s.frame", o_shot_file); rec_save(q); printf("picture %u drawn: %ld pixels, %d not-a-numbers\n", pics, px_done, chip_bad); } }
	chip_time = host() - t; t0 += chip_time;
}
#endif
