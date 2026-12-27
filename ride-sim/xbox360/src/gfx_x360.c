// Drawing on the console, through xsdk.
#include <malloc.h>
#include <stddef.h>
#define SHADER_TABLE
#define XENON
#include "xsdk/gpu.h"
#include "xsdk/present.h"
#include "xsdk/shader.h"
#include "xsdk/text.h"
#include "xsdk/texture.h"
#include "ride360_shaders.h"
#include "gfx.h"
gfx_stats gfx_st;
enum { LOG_TX = 600, RING = 3 << 19, RINGS = 3 };
typedef struct { XsdkTexture t; XsdkSamplerState s; int fmt; } T; static T *tx; static int n_tx = 1;
typedef struct { XsdkShader sh; const XsdkBuiltShader *b; float (*lit)[4]; int lit0, litn; bool tried; } St; static St *stv, *stp;
static u8 *ring; static u32 ring_at, frame = 1, fence_of[RINGS]; static tex bound[32], in_slot[32]; static int cur = -1; static bool vs_new, target_open; static u32 screen_addr; static bool screen_ready; static u32 tw, th;
static u32 out_w = SCREEN_W, out_h = SCREEN_H, pic_y, pic_h = SCREEN_H; static bool chip_up, display_up;      // the screen's own picture, and the part of it the game fills
static volatile u32 *clocks; static u32 done; static float gpu_ms; static int state_now = -1;
static void ok(NTSTATUS s, const char *what) { if (!NT_SUCCESS(s)) die("%s failed: 0x%08X", what, (unsigned)s); }
// The chip takes constants, and the places of vertices, in groups. A group written twice between two draws, first with one new thing and then with another, may
// still show a console's draw the state in between, which no emulator does: in version 1.2 each draw of repeated things (poles, trunks, leaves, tree shadows) began
// that way, and wrong posts and black bands flashed on the screen: the strongest suspect, not proven. So everything is collected here and ready() sends each group that differs once.
// A mesh and its list of places are streams 0 and 3, as streams 0 to 2 are one group.
static const u8 STREAM[2] = { 0, 3 }; static struct { u32 a, n; bool due; } place_of[2];
typedef struct { float chip[256][4], game[VS_ALL][4]; bool due[64], any; int all, lo, hi, lit0, litn; } side; static side V __attribute__((aligned(16))) = { .all = VS_ALL }, P __attribute__((aligned(16))) = { .all = PS_ALL };
static void want(side *s, int at, const float *v, int n) { for (int i = 0; i < n; i++, at++, v += 4) if (memcmp(s->chip[at], v, 16)) { memcpy(s->chip[at], v, 16); s->due[at >> 2] = s->any = true; } }
static void keep(side *s, int f, const void *v, int n) { if (f + n > s->all) die("constants %d to %d", f, f + n); if (!memcmp(s->game[f], v, (size_t)n * 16)) return; memcpy(s->game[f], v, (size_t)n * 16); s->lo = mini(s->lo, f); s->hi = maxi(s->hi, f + n); }
// A shader's own numbers lie after the game's, or in their place if it uses none of the game's: those come back with the next shader
static void own(side *s, const St *q) { if (s->litn && s->lit0 < s->all) { s->lo = mini(s->lo, s->lit0); s->hi = maxi(s->hi, mini(s->all, s->lit0 + s->litn)); } s->lit0 = q->lit0; s->litn = q->litn; }
static void settle(side *s) { for (int i = s->lo; i < s->hi; i++) if (i < s->lit0 || i >= s->lit0 + s->litn) want(s, i, s->game[i], 1); s->lo = s->all; s->hi = 0; }
static void send(side *s)
{
	if (!s->any) return; s->any = false;
	for (int g = 0, e; g < 64; g = e + 1) { for (e = g; e < 64 && e < g + 16 && s->due[e]; e++) s->due[e] = false; if (e > g) { (s == &V ? xsdk_gpu_set_vertex_constants : xsdk_gpu_set_pixel_constants)((u32)g * 4, s->chip[g * 4], (u32)(e - g) * 4); if (e == g + 16) e--; } }
}
static St *stage(const XsdkBuiltShader *b, const char *vs, int row)
{
	St *s = NULL; for (int i = 0; i < S_COUNT * 2; i++) { St *q = i < S_COUNT ? &stv[i] : &stp[i - S_COUNT]; if (q->b == b) return q; } s = b->type == XSDK_SHADER_VERTEX ? &stv[row] : &stp[row];
	s->b = b; ok(xsdk_shader_load(&s->sh, b->container, b->container_bytes), "a shader");
	if (b->literal_count) { u32 lo = 999, hi = 0; for (u32 i = 0; i < b->literal_count; i++) { u32 r = b->literals[i].reg; if (r < lo) lo = r; if (r > hi) hi = r; } s->lit0 = (int)lo; s->litn = (int)(hi - lo + 1); s->lit = memalign(16, (size_t)s->litn * 16); if (!s->lit) die("Out of memory for shaders"); if ((u32)s->litn != b->literal_count) die("%s: its constants have a gap", shader_rows[row].name); for (u32 i = 0; i < b->literal_count; i++) memcpy(s->lit[b->literals[i].reg - lo], b->literals[i].values, 16); }
	if (vs) {
		static const u8 F[] = { XSDK_VERTEX_FLOAT1, XSDK_VERTEX_FLOAT2, XSDK_VERTEX_FLOAT3, XSDK_VERTEX_FLOAT4, XSDK_VERTEX_UBYTE4N, XSDK_VERTEX_BYTE4N, XSDK_VERTEX_UBYTE4, XSDK_VERTEX_USHORT2N, XSDK_VERTEX_SHORT2N, XSDK_VERTEX_SHORT2, XSDK_VERTEX_USHORT4N, XSDK_VERTEX_SHORT4N };
		const layout *l = layout_of(vs, row); XsdkVertexElement e[8]; memset(e, 0, sizeof e); u32 st[XSDK_VERTEX_STREAMS] = { 0 }; for (int i = 0; i < 2; i++) st[STREAM[i]] = l->stride[i];
		for (int k = 0; k < l->n; k++) { vin v = l->v[k]; e[k] = (XsdkVertexElement){ .usage = v.loc == 0 ? XSDK_USAGE_POSITION : v.loc == 1 ? XSDK_USAGE_COLOR : XSDK_USAGE_TEXCOORD, .usage_index = v.loc < 2 ? 0 : v.loc - 2u, .format = F[v.fmt], .stream = STREAM[v.stream], .offset_bytes = v.off, .per_instance = per_instance(l, k) }; }
		ok(xsdk_shader_set_vertex_layout(&s->sh, e, (u32)l->n, st), vs); if (shader_rows[row].vn) ok(xsdk_shader_move_textures(&s->sh, VT_SLOT), "vertex textures");
	}
	return s;
}
static St *pv[S_COUNT], *pp[S_COUNT];
// The first time each thing is asked of the chip the game waits for it, a few milliseconds once each: if a chip ever stops, the log says at what.
static void reach(const char *what) { NTSTATUS s = xsdk_gpu_wait(xsdk_gpu_fence(), 5000); if (!NT_SUCCESS(s)) die("The graphics chip stopped at: %s (0x%08X)", what, (unsigned)s); }
static int trial = -1, n_tried; static void tried(void) { if (trial < 0) return; int t = trial; trial = -1; reach(shader_rows[t].name); n_tried++; log_line("chip: %s", shader_rows[t].name); }
// The chip's 128 registers stay shared as xsdk shares them, 64 for corners and 64 for pixels; no pixel shader here needs more than 62 (tools/shaders.py
// and host/xex_run.c look). Version 1.1 gave pixels 96, and on a real console every third group of 64 corners then came out wrong: torn trees, black cells.
// The display gives 1280x720 wherever it can scale that. On an interlaced output (480i, 1080i) it gives the console's own picture, 640x480: the game
// then draws its last pass at that size, with bars above and below on a 4:3 screen.
static void display(void)
{
	VIDEO_MODE v; memset(&v, 0, sizeof v); VdQueryVideoMode(&v); log_line("output %ux%u%s, %s", (unsigned)v.display_width, (unsigned)v.display_height, v.is_interlaced ? " interlaced" : "", v.is_widescreen ? "wide" : "4:3");
	if (!chip_up) { NTSTATUS s = xsdk_gpu_open(); chip_up = NT_SUCCESS(s); ok(s, "The graphics chip"); } if (display_up) return;
	NTSTATUS s = xsdk_present_open(XSDK_DISPLAY_720P, 3, 2, &out_w, &out_h); display_up = NT_SUCCESS(s); ok(s, "The display"); if (out_w % 32) die("The display wants a picture %u wide", (unsigned)out_w);
	pic_y = 0; pic_h = out_h; if (out_w != SCREEN_W && !v.is_widescreen && out_w * 9 / 16 < out_h) { pic_h = out_w * 9 / 16; pic_y = (out_h - pic_h) / 2; } log_line("display %ux%u, picture %u high", (unsigned)out_w, (unsigned)out_h, (unsigned)pic_h);
}
// Why the game stops, on the screen until a button is pressed. Works whatever state the drawing was left in, as long as the chip itself runs.
void gfx_say(const char *a, const char *b, const char *c, bool (*leave)(void))
{
	if (!chip_up || !display_up) { static bool once; if (once) return; once = true; display(); } if (!NT_SUCCESS(xsdk_text_open())) return; xsdk_gpu_set_resolve_clears(true, true); int big = out_w >= 1280 ? 2 : 1, x = (int)out_w / 14;
	for (int i = 0; i < 30 * 120; i++) {
		if (!screen_ready && !NT_SUCCESS(xsdk_present_begin(&screen_addr, 3000))) return; screen_ready = false;
		xsdk_gpu_set_target(out_w, out_h); xsdk_gpu_resolve(screen_addr, out_w, out_h, 0xFF000000); xsdk_gpu_set_target(out_w, out_h); xsdk_gpu_set_viewport(0, 0, (float)out_w, (float)out_h, 0, 1);
		xsdk_text_draw(x, (int)out_h * 3 / 10, (u32)big, 0xFFFFFFFF, a); xsdk_text_draw(x, (int)out_h * 4 / 10, 1, 0xFFE0E0E0, b); xsdk_text_draw(x, (int)out_h * 6 / 10, 1, 0xFF909090, c);
		xsdk_gpu_resolve(screen_addr, out_w, out_h, 0xFF000000); xsdk_present_end(); if (i > 30 && leave()) return;
	}
}
void gfx_open(void)
{
	display();
	tx = calloc(LOG_TX, sizeof *tx); stv = calloc(S_COUNT, sizeof *stv); stp = calloc(S_COUNT, sizeof *stp);
	for (int i = 0; i < S_COUNT; i++) { pv[i] = stage(shader_built[i][0], shader_rows[i].vs, i); pp[i] = stage(shader_built[i][1], NULL, i); }
	log_line("%d shaders ready", S_COUNT * 2); reach("start"); memset(V.due, 1, 64); memset(P.due, 1, 63); V.any = P.any = true; ring = gpu_alloc(RING * RINGS); clocks = gpu_alloc(4096); log_line("chip ready");
}
int tex_bytes(int f, int w, int h) { int b = ((w + 3) / 4) * ((h + 3) / 4); return f == FMT_DXT1 || f == FMT_DXT5A ? b * 8 : f == FMT_DXT5 ? b * 16 : f == FMT_R8 ? w * h : f == FMT_R16 ? w * h * 2 : w * h * 4; }
static const u8 XF[] = { XSDK_FORMAT_DXT1, XSDK_FORMAT_DXT5, XSDK_FORMAT_R8, XSDK_FORMAT_R8G8B8A8, XSDK_FORMAT_DXT5A, XSDK_FORMAT_R16, XSDK_FORMAT_A8R8G8B8, XSDK_FORMAT_D24S8 };
static void sampler(T *t, int fl, int lv, float bias)
{
	XsdkSampler s = { 0 }; s.mag_filter = s.min_filter = fl & TX_POINT ? XSDK_FILTER_POINT : XSDK_FILTER_LINEAR; s.mip_filter = fl & (TX_POINT | TX_POINTMIP) || lv < 2 ? XSDK_FILTER_POINT : XSDK_FILTER_LINEAR; s.address_u = s.address_v = fl & TX_CLAMP ? XSDK_ADDRESS_CLAMP : XSDK_ADDRESS_WRAP; s.lod_bias = bias; s.max_anisotropy = fl & TX_ANISO ? 2 : 0; xsdk_texture_sampler_state(&t->s, &s);
}
tex tex_new(int f, int w, int h, int lv, int fl, float bias)
{
	if (n_tx == LOG_TX) die("too many textures"); T *t = &tx[n_tx]; t->fmt = f; NTSTATUS s = xsdk_texture_create(&t->t, XF[f], (u32)w, (u32)h, (u32)lv, !(fl & TX_NOTILE)); if (!NT_SUCCESS(s)) die("no memory for a %dx%d texture: 0x%08X", w, h, (unsigned)s); sampler(t, fl, lv, bias); return n_tx++;
}
tex tex_share(tex m, int w, int h) { T *t = &tx[n_tx], *b = &tx[m]; t->fmt = b->fmt; ok(xsdk_texture_init(&t->t, XF[b->fmt], (u32)w, (u32)h, 1, true), "a target"); if (t->t.size_bytes > b->t.size_bytes) die("target too large"); xsdk_texture_attach(&t->t, b->t.texels); t->s = b->s; return n_tx++; }
void tex_put(tex i, int lv, int row, int rows, const void *d) { T *t = &tx[i]; bool bl = t->fmt == FMT_DXT1 || t->fmt == FMT_DXT5 || t->fmt == FMT_DXT5A; int w = maxi(1, (int)t->t.width >> lv); u32 rb = (u32)tex_bytes(t->fmt, w, 1); xsdk_texture_upload_rows(&t->t, (u32)lv, (u32)(bl ? row / 4 : row), (u32)(bl ? (rows + 3) / 4 : rows), d, rb); }
void tex_wrote(tex i) { xsdk_gpu_invalidate(tx[i].t.address, tx[i].t.size_bytes); }
void *gpu_alloc(u32 n) { void *p = (void *)xsdk_gpu_alloc(n); if (!p) die("no graphics memory for %u bytes", (unsigned)n); return p; }
u32 gpu_addr(const void *p) { return xsdk_gpu_address(p); }
void gpu_copy(void *to, const void *from, u32 n) { memcpy(to, from, n); __asm__ volatile("sync" ::: "memory"); }      // by any thread: what it wrote is in memory before it says so
void gpu_wrote(const void *p, u32 n) { __asm__ volatile("sync" ::: "memory"); xsdk_gpu_invalidate(xsdk_gpu_address(p), n); }
// The ring's memory was read three pictures ago and the chip's vertex cache may still hold that: it has to be told each time. It forgets whole pages of 4 KB,
// so each piece begins one, and none that is being read goes with it
u32 dyn_put(const void *d, u32 n) { u32 m = (n + 4095) & ~4095u; if (ring_at + m > RING) return 0; u8 *p = ring + (frame % RINGS) * RING + ring_at; ring_at += m; memcpy(p, d, n); gpu_wrote(p, n); return gpu_addr(p); }
u32 gfx_frame(void) { return frame; } u32 gfx_done(void) { return done; }
void gfx_use(int s) { if (s == cur) return; cur = s; vs_new = true; }
void gfx_bind(int b, tex t) { bound[b] = t; }
void gfx_vs(int f, const void *v, int n) { keep(&V, f, v, n); }
void gfx_ps(int f, const void *v, int n) { keep(&P, f, v, n); }
void gfx_stream(int s, u32 a, u32 n) { if (place_of[s].a == a && place_of[s].n == n) return; place_of[s].a = a; place_of[s].n = n; place_of[s].due = true; }
void gfx_state(int b)
{
	if (b == state_now) return; state_now = b; static struct { bool made; XsdkDepthStencilState d; XsdkBlendState b; XsdkRasterState r; } S[256]; 
	if (!S[b].made) {
		S[b].made = true; XsdkDepthStencil d = { 0 }; d.depth_test = b & (ST_ZTEST | ST_ZWRITE); d.depth_write = b & ST_ZWRITE; d.depth_compare = b & ST_ZTEST ? XSDK_COMPARE_LESS_EQUAL : XSDK_COMPARE_ALWAYS; xsdk_gpu_depth_stencil_state(&S[b].d, &d);
		bool bl = b & (ST_ALPHA | ST_ADD); XsdkBlend q = { XSDK_BLEND_ONE, XSDK_BLEND_ZERO, XSDK_BLEND_OP_ADD, XSDK_BLEND_ONE, XSDK_BLEND_ZERO, XSDK_BLEND_OP_ADD, b & ST_NOCOLOR ? 0u : bl ? 7u : 15u, false }; if (b & ST_ALPHA) q.color_source = q.alpha_source = XSDK_BLEND_SRC_ALPHA, q.color_dest = q.alpha_dest = XSDK_BLEND_ONE_MINUS_SRC_ALPHA; if (b & ST_ADD) q.color_dest = q.alpha_dest = XSDK_BLEND_ONE; xsdk_gpu_blend_state(&S[b].b, &q);
		XsdkRaster r = { 0 }; r.cull = b & ST_CULLFRONT ? XSDK_CULL_FRONT : b & ST_CULL ? XSDK_CULL_BACK : XSDK_CULL_NONE; r.front_clockwise = true; if (b & ST_BIAS) { r.depth_bias = 4e-6f; r.depth_bias_slope = 2.0f; } xsdk_gpu_raster_state(&S[b].r, &r);
	}
	xsdk_gpu_set_depth_stencil(&S[b].d); xsdk_gpu_set_blend(&S[b].b); xsdk_gpu_set_raster(&S[b].r);
}
static void bind(int slot, tex t) { if (in_slot[slot] == t) return; in_slot[slot] = t; xsdk_gpu_set_texture((u32)slot, &tx[t].t, &tx[t].s); }
static void ready(void)
{
	tried(); const ShaderRow *r = &shader_rows[cur]; St *v = pv[cur], *p = pp[cur]; if (!v->tried || !p->tried) { v->tried = p->tried = true; trial = cur; }
	// after an instanced shader's own constant comes the number its first corner has. xsdk leaves writing it to the caller, and without it every quad made from gl_VertexIndex
	// (far trees, rain, lights, dust, wires) shrinks to nothing or flies about. A shader that doesn't have it has a number of its own there, put over it
	static const float first_corner[4];
	if (vs_new) { vs_new = false; xsdk_gpu_set_shaders(&v->sh, &p->sh); own(&V, v); own(&P, p); if (v->sh.instanced && v->lit0 != (int)v->sh.instance_constant + 1) want(&V, (int)v->sh.instance_constant + 1, first_corner, 1); if (v->litn) want(&V, v->lit0, v->lit[0], v->litn); if (p->litn) want(&P, p->lit0, p->lit[0], p->litn); }
	settle(&V); settle(&P); for (int i = 0; i < 2; i++) if (place_of[i].due) { place_of[i].due = false; xsdk_gpu_set_vertices(STREAM[i], place_of[i].a, place_of[i].n); }
	for (int i = 0; i < r->vn; i++) bind(VT_SLOT + i, bound[r->vb[i]]);
	for (int i = 0; i < r->pn; i++) bind(i, bound[r->pb[i]]);
	gfx_st.draws++;
}
static void go(void) { send(&V); send(&P); }
void gfx_draw(int n) { ready(); go(); xsdk_gpu_draw(XSDK_PRIMITIVE_TRIANGLE_LIST, (u32)n); gfx_st.tris += (u32)n / 3; }
void gfx_draw_idx(u32 a, int n) { ready(); go(); gfx_st.tris += (u32)n / 3; while (n > 0) { int k = mini(n, 65535 / 3 * 3); xsdk_gpu_draw_indexed(XSDK_PRIMITIVE_TRIANGLE_LIST, a, (u32)k, false); a += (u32)k * 2; n -= k; } }
// How a corner's number divides into copy and corner: xsdk's own numbers (its src/gpu_draw.c, put_instance_group), but sent together with the rest of their group
static void copies(int step, int first) { const float c[4] = { (float)(1.0 / step), step & (step - 1) ? (float)(0.5 / step) : 0, (float)step, (float)first }; want(&V, (int)pv[cur]->sh.instance_constant, c, 1); go(); }
void gfx_draw_inst(int v, int f, int n) { ready(); for (int m = 65535 / v, k; n > 0; f += k, n -= k) { k = mini(n, m); copies(v, f); xsdk_gpu_draw(XSDK_PRIMITIVE_TRIANGLE_LIST, (u32)(k * v)); gfx_st.tris += (u32)(v / 3 * k); } }
void gfx_repeat(rep *r, const u16 *idx, int n, int c)
{
	u32 *w = malloc((size_t)n * 4); for (int i = 0; i < n; i++) w[i] = idx[i]; u32 b = xsdk_gpu_repeated_index_bytes(w, (u32)n, (u32)c);
	static u8 *pool; static u32 left; b = (b + 63) & ~63u; if (b > left) { left = b > (2u << 20) ? b : 2u << 20; pool = gpu_alloc(left); } XsdkRepeatedIndices q; xsdk_gpu_repeat_indices(&q, (volatile u32 *)pool, w, (u32)n, (u32)c); gpu_wrote(pool, b); pool += b; left -= b; free(w);
	*r = (rep){ q.address, (int)q.index_count, (int)q.step, (int)q.copies, q.indices_32_bit };
}
void gfx_draw_rep(const rep *r, int f, int n) { ready(); for (int k; n > 0; f += k, n -= k) { k = mini(n, r->copies); copies(r->step, f); xsdk_gpu_draw_indexed(XSDK_PRIMITIVE_TRIANGLE_LIST, r->addr, (u32)(k * r->n), r->wide); gfx_st.tris += (u32)(r->n / 3 * k); } }
static void screen(void) { if (screen_ready) return; NTSTATUS s = xsdk_present_begin(&screen_addr, 8000); if (!NT_SUCCESS(s)) die("The display stopped: 0x%08X", (unsigned)s); screen_ready = true; }
static void frame_open(void)
{
	static u32 opened; if (opened == frame) return; opened = frame; u32 k = frame % RINGS; if (fence_of[k]) { ok(xsdk_gpu_wait(fence_of[k], 8000), "The graphics chip's last picture"); }
	for (u32 i = 1; i < RINGS; i++) { u32 f = frame - RINGS + i; if (f < frame && fence_of[f % RINGS] && !xsdk_gpu_fence_done(fence_of[f % RINGS])) break; if (f < frame) done = f; }
	if (frame > RINGS) { volatile u32 *c = clocks + (done % RINGS) * 8; u64 a = xsdk_gpu_clock_value(c), b = xsdk_gpu_clock_value(c + 4); if (b > a && b - a < 498750000ull) gpu_ms = (float)(b - a) * (1.0f / 498750.0f); }
	xsdk_gpu_write_clock(xsdk_gpu_address(clocks + k * 8), false);
}
static float vx, vy, vw, vh; static void open_target(void) { xsdk_gpu_set_target(tw, th); xsdk_gpu_set_viewport(vx - 0.5f, vy - 0.5f, vw, vh, 0, 1); state_now = -1; cur = -1; in_slot[0] = 0; target_open = true; }
void gfx_begin(int w, int h, tex scratch)
{
	stand_by(); tried(); frame_open(); tw = (u32)w; th = (u32)h; vx = vy = 0; vw = (float)w; vh = (float)h; bool last = !scratch && w == SCREEN_W && h == SCREEN_H; if (last) { tw = out_w; th = out_h; vy = (float)pic_y; vw = (float)out_w; vh = (float)pic_h; }
	xsdk_gpu_set_target(tw, th); if (last && pic_h != out_h) { screen(); xsdk_gpu_resolve(screen_addr, out_w, out_h, 0xFF000000); } if (scratch) { xsdk_gpu_resolve_texture(&tx[scratch].t, 0xFF000000); }
	open_target(); memset(in_slot, 0, sizeof in_slot);
}
void gfx_scissor(int x, int y, int w, int h) { xsdk_gpu_set_scissor((u32)x, (u32)y, (u32)w, (u32)h); }
void gfx_resolve(tex c, tex d)
{
	tried(); xsdk_gpu_set_resolve_clears(false, false); if (c) { xsdk_gpu_resolve_texture(&tx[c].t, 0); if (d) xsdk_gpu_set_target(tw, th); } if (d) xsdk_gpu_resolve_depth_texture(&tx[d].t); xsdk_gpu_set_resolve_clears(true, true); target_open = false; cur = -1; state_now = -1; memset(in_slot, 0, sizeof in_slot);
}
void gfx_present(int iv)
{
	(void)iv; tried(); screen(); xsdk_gpu_resolve(screen_addr, out_w, out_h, 0xFF000000); u32 k = frame % RINGS; xsdk_gpu_write_clock(xsdk_gpu_address(clocks + k * 8 + 4), true); fence_of[k] = xsdk_gpu_fence(); xsdk_present_end(); screen_ready = false; frame++; ring_at = 0; target_open = false; cur = -1; state_now = -1;
}
float gfx_gpu_ms(void) { return gpu_ms; }
bool gfx_shot(const char *f) { (void)f; return false; }
