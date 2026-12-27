// Draws nothing: adds up all that would go to the graphics chip, a line for each shader and picture. The same run on a PC and on an emulated PowerPC must give the same sums (host/test.sh).
#define SHADER_TABLE
#include <malloc.h>
#include <stdio.h>
#include "../src/gfx.h"
gfx_stats gfx_st; typedef struct { int fmt, w, h, lv; double sum; u32 rows; } T; static T tx[600]; static int n_tx = 1, cur; static u8 *base; static u32 used = 256, frame = 1, ring0, ring_at; enum { ARENA = 420 << 20, RING = 6 << 20 };
static float VC[VS_ALL][4], PC[PS_ALL][4]; static u32 st_addr[2], st_len[2]; static const layout *lay; static struct { double v, c, i; u32 draws, tris; } A[S_COUNT]; static tex bound[32]; static FILE *out;
void gfx_open(void) { out = fopen(getenv("SUMS"), "w"); base = calloc(1, ARENA); ring0 = gpu_addr(gpu_alloc(RING * 4)); }
int tex_bytes(int f, int w, int h) { int b = ((w + 3) / 4) * ((h + 3) / 4); return f == FMT_DXT1 || f == FMT_DXT5A ? b * 8 : f == FMT_DXT5 ? b * 16 : f == FMT_R8 ? w * h : f == FMT_R16 ? w * h * 2 : w * h * 4; }
static u32 tex_mem; static int shared;      // bytes on the console: every size of a texture fills whole squares of 32 x 32 blocks, and whole pages of 4 KB
static u32 console_bytes(int f, int w, int h, int lv) { bool bl = f == FMT_DXT1 || f == FMT_DXT5 || f == FMT_DXT5A; u32 s = 0; for (int l = 0; l < lv; l++) { int a = maxi(1, w >> l), b = maxi(1, h >> l); if (bl) { a = (a + 3) / 4; b = (b + 3) / 4; } a = (a + 31) & ~31; b = (b + 31) & ~31; u32 e = (u32)(a * b) * (f == FMT_DXT1 || f == FMT_DXT5A ? 8 : f == FMT_DXT5 ? 16 : f == FMT_R8 ? 1 : f == FMT_R16 ? 2 : 4); s += (e + 4095) & ~4095u; } return s; }
tex tex_new(int f, int w, int h, int lv, int fl, float b) { if (!shared) tex_mem += console_bytes(f, w, h, lv); (void)fl; (void)b; tx[n_tx] = (T){ f, w, h, lv, 0, 0 }; return n_tx++; } tex tex_share(tex m, int w, int h) { shared = 1; tex t = tex_new(tx[m].fmt, w, h, 1, 0, 0); shared = 0; return t; }
void tex_put(tex i, int lv, int row, int rows, const void *d)
{
	T *t = &tx[i]; bool two = t->fmt == FMT_R16 || t->fmt == FMT_DXT1 || t->fmt == FMT_DXT5 || t->fmt == FMT_DXT5A; int n = tex_bytes(t->fmt, maxi(1, t->w >> lv), rows) / (two ? 2 : 1); double s = 0; for (int k = 0; k < n; k++) s += (two ? ((const u16 *)d)[k] : ((const u8 *)d)[k]) * (1 + (k % 1021) * .01); t->sum += s * (1 + row * .001 + lv); t->rows += (u32)rows;
}
void tex_wrote(tex i) { fprintf(out, "T %d %d %dx%d %u %.9g\n", i, tx[i].fmt, tx[i].w, tx[i].h, tx[i].rows, tx[i].sum); tx[i].sum = 0; tx[i].rows = 0; }
void *gpu_alloc(u32 n) { used = (used + 255) & ~255u; if (used + n > ARENA) die("out of graphics memory"); void *p = base + used; used += n; return p; } u32 gpu_addr(const void *p) { return (u32)((const u8 *)p - base); } void gpu_copy(void *to, const void *from, u32 n) { memcpy(to, from, n); } void gpu_wrote(const void *p, u32 n) { (void)p; (void)n; }
u32 dyn_put(const void *d, u32 n) { u32 m = (n + 255) & ~255u; if (ring_at + m > RING) return 0; u32 a = ring0 + (frame & 3) * RING + ring_at; memcpy(base + a, d, n); ring_at += m; return a; } u32 gfx_frame(void) { return frame; } u32 gfx_done(void) { return frame - 1; }
void gfx_use(int s) { cur = s; lay = layout_of(shader_rows[s].vs, s); } void gfx_bind(int b, tex t) { bound[b] = t; } void gfx_vs(int f, const void *v, int n) { memcpy(VC[f], v, (size_t)n * 16); } void gfx_ps(int f, const void *v, int n) { memcpy(PC[f], v, (size_t)n * 16); } void gfx_stream(int s, u32 a, u32 n) { st_addr[s] = a; st_len[s] = n; } static int state_; void gfx_state(int b) { state_ = b; }
static double comp(const vin *v, u32 i)      // one input of one vertex, as the chip takes it from 32-bit words
{
	const u32 *w = (const u32 *)(base + st_addr[v->stream] + i * lay->stride[v->stream] + v->off); double s = 0; float f; int n = v->fmt <= VF_F4 ? v->fmt + 1 : v->fmt >= VF_US4N ? 2 : 1; if ((i + 1) * lay->stride[v->stream] > st_len[v->stream]) die("%s reads past the end of stream %d: %u of %u", shader_rows[cur].name, v->stream, (unsigned)i, (unsigned)(st_len[v->stream] / lay->stride[v->stream]));
	for (int k = 0; k < n; k++) { if (v->fmt <= VF_F4) { memcpy(&f, w + k, 4); s += f * (k + 1.0); } else if (v->fmt <= VF_UB4) for (int b = 0; b < 4; b++) { u8 x = (u8)(w[k] >> (b * 8)); s += (v->fmt == VF_B4N ? (s8)x : x) * (b + 1.0); } else for (int b = 0; b < 2; b++) { u16 x = (u16)(w[k] >> (b * 16)); s += (v->fmt == VF_US2N || v->fmt == VF_US4N ? x : (s16)x) * (b + 1.0 + k * 2) / 256; } } return s;
}
static void sum(u32 idx, u32 verts, bool wide, u32 first, u32 inst)
{
	double s = 0; for (int k = 0; k < lay->n; k++) if (!per_instance(lay, k)) { for (u32 i = 0; i < verts; i += 7) { u32 j = idx ? wide ? ((u32 *)(base + idx))[i] : ((u16 *)(base + idx))[i] : i; s += comp(&lay->v[k], j) * (1 + (i % 101) * .01); } } else for (u32 i = 0; i < inst; i++) s += comp(&lay->v[k], first + i) * (1 + (i % 101) * .01);
	double c = state_; for (int i = 0; i < PS_ALL; i++) for (int k = 0; k < 4; k++) c += PC[i][k] * (1 + i * .1 + k * .3); for (int i = 0; i < VS_ALL; i++) for (int k = 0; k < 4; k++) c += VC[i][k] * (1 + i * .1 + k * .3); const ShaderRow *r = &shader_rows[cur]; for (int i = 0; i < r->pn; i++) c += bound[r->pb[i]] * .01 * i; A[cur].v += s; A[cur].c += c; A[cur].draws++; A[cur].tris += verts / 3 * inst; gfx_st.draws++; gfx_st.tris += verts / 3 * inst;
}
void gfx_draw(int n) { bool in = lay->inst; if (in) die("instanced"); sum(0, (u32)n, false, 0, 1); } void gfx_draw_idx(u32 a, int n) { sum(a, (u32)n, false, 0, 1); } void gfx_draw_inst(int v, int f, int n) { sum(0, (u32)v, false, (u32)f, (u32)n); }
void gfx_repeat(rep *r, const u16 *i, int n, int c) { void *p = gpu_alloc((u32)n * 2 + 2); memcpy(p, i, (size_t)n * 2); *r = (rep){ gpu_addr(p), n, 0, c, false }; } void gfx_draw_rep(const rep *r, int f, int n) { sum(r->addr, (u32)r->n, false, (u32)f, (u32)n); }
void gfx_begin(int w, int h, tex s) { (void)w; (void)h; (void)s; } void gfx_scissor(int x, int y, int w, int h) { (void)x; (void)y; (void)w; (void)h; } void gfx_resolve(tex c, tex d) { (void)c; (void)d; } float gfx_gpu_ms(void) { return 0; } bool gfx_shot(const char *f) { (void)f; return true; }
static void memory(bool say)
{
	static size_t most; struct mallinfo2 m = mallinfo2(); size_t n = m.uordblks + m.hblkhd - ARENA; if (n > most) most = n;
	if (say) log_line("memory: textures %u MB, corners and lists %u MB, the rest at most %u MB", (unsigned)(tex_mem >> 20), (unsigned)((used - RING * 4 + (9u << 19)) >> 20), (unsigned)(most >> 20));
}
void gfx_present(int iv) { (void)iv; for (int i = 0; i < S_COUNT; i++) if (A[i].draws) fprintf(out, "F %u %s %u %u %.9g %.9g\n", (unsigned)frame, shader_rows[i].name, (unsigned)A[i].draws, (unsigned)A[i].tris, A[i].v, A[i].c); memset(A, 0, sizeof A); frame++; ring_at = 0; memory(false); }
void host_memory(void) { memory(true); }
