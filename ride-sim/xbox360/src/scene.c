// One picture: shadows, the world, then the lens. The 3D picture's size follows the chip's time so that 30 pictures a second hold.
#include "game.h"
// Widths in steps of 160: only at those does the chip's coarse depth buffer work, and nothing else spares it the shading of what is hidden (xsdk_gpu_hiz_fits)
// The chip's coarse depth test, the only thing that spares hidden pixels, works for widths of whole 160s. BACK held while the game loads takes the others, without it
enum { SIZES = 4, SH = 1024 }; static const s16 WIDE[2][SIZES][2] = { { { 1280, 720 }, { 1120, 632 }, { 960, 544 }, { 800, 448 } }, { { 1248, 704 }, { 1088, 616 }, { 928, 528 }, { 768, 432 } } }, (*SIZE)[2] = WIDE[0]; int scene_size = 1; int scene_skip;      // for tests: parts to leave out
float scene_scale = .875f;
static tex col[SIZES], dep[SIZES], shc; static xf was; static bool have_was; static u32 net_v, net_i; enum { NX = 48, NY = 27 };
typedef struct { tex t; float half, range; v3 c, dir; float row[3][4]; bool made; } smap; static smap M[3] = { { .half = 5.5f, .range = 60 }, { .half = 56, .range = 400 }, { .half = 220, .range = 1500 } }; static float F[VS_D][4], P[32][4];
void scene_open(void)
{
	pad held; pad_read(&held); if (held.down & B_BACK) SIZE = WIDE[1]; log_line("coarse depth %s", SIZE == WIDE[0] ? "on" : "off, BACK was held");
	tex mem = tex_new(FMT_COLOR, 1280, 832, 1, TX_CLAMP | TX_NOTILE, 0), md = tex_new(FMT_DEPTH, 1280, 736, 1, TX_CLAMP | TX_POINT, 0); (void)TX_NOTILE;
	for (int i = 0; i < SIZES; i++) { col[i] = tex_share(mem, SIZE[i][0], SIZE[i][1]); dep[i] = tex_share(md, SIZE[i][0], SIZE[i][1]); } shc = tex_share(mem, SH, SH);
	for (int i = 0; i < 3; i++) TX.sh[i] = M[i].t = tex_new(FMT_DEPTH, SH, SH, 1, TX_CLAMP | TX_POINT, 0);
	static float q[(NX + 1) * (NY + 1)][2]; static u16 ix[NX * NY * 6]; int n = 0; for (int y = 0; y <= NY; y++) for (int x = 0; x <= NX; x++) { float *o = q[y * (NX + 1) + x]; o[0] = x * (2.0f / NX) - 1; o[1] = 1 - y * (2.0f / NY); }
	for (int y = 0; y < NY; y++) for (int x = 0; x < NX; x++) { u16 a = (u16)(y * (NX + 1) + x), t[6] = { a, (u16)(a + 1), (u16)(a + NX + 1), (u16)(a + 1), (u16)(a + NX + 2), (u16)(a + NX + 1) }; memcpy(ix + n, t, 12); n += 6; }
	void *g = gpu_alloc(sizeof q); gpu_copy(g, q, sizeof q); gpu_wrote(g, sizeof q); net_v = gpu_addr(g); g = gpu_alloc(sizeof ix); gpu_copy(g, ix, sizeof ix); gpu_wrote(g, sizeof ix); net_i = gpu_addr(g);
}
static void set4(float *o, v3 a, float w) { o[0] = a.x; o[1] = a.y; o[2] = a.z; o[3] = w; }
static void vs_frame(const m4 *vp) { memcpy(F, vp, 64); gfx_vs(0, F, VS_D); }
static void shadow(int k, v3 c, bool on)
{
	smap *m = &M[k]; v3 d = sky.light; m3 b = look_basis(mul(d, -1), fabsf(d.y) > .98f ? V3(0, 0, 1) : V3(0, 1, 0)); float px = 2 * m->half / SH, x = dot(b.x, c), y = dot(b.y, c); x = floorf(x / px) * px; y = floorf(y / px) * px; float z = dot(b.z, c); xf at = { b, add(add(mul(b.x, x), mul(b.y, y)), mul(b.z, z + m->range * .5f)) };
	m4 v = view_of(&at), p = ortho(2 * m->half, 2 * m->half, 0, m->range), vp = m4m(&p, &v); m->c = c; m->dir = d; m->made = true;
	for (int i = 0; i < 4; i++) { m->row[0][i] = vp.c[i][0] * (SH * .5f) + (i == 3 ? SH * .5f - .5f : 0); m->row[1][i] = vp.c[i][1] * (SH * -.5f) + (i == 3 ? SH * .5f - .5f : 0); m->row[2][i] = vp.c[i][2]; }      // in texels
	static const float BIAS[3] = { .012f, .10f, .55f }; m->row[2][3] -= BIAS[k] / m->range;
	view w = { .eye = cam.at.o, .lod = cam.at.o, .px = 0, .reach = k == 2 ? 220 : k ? 56 : 6 }; view_planes(&w, &vp); gfx_begin(SH, SH, shc); gfx_scissor(1, 1, SH - 2, SH - 2);      // the rim stays empty: beyond a map all is lit
	if (on && !(scene_skip >> 13 & 1)) {
		vs_frame(&vp); gfx_state(ST_ZTEST | ST_ZWRITE | ST_NOCOLOR | ST_BIAS);
		if (!k) { if (!(scene_skip & 1)) bike_shadow(); } else { if (!(scene_skip >> 1 & 1)) chunks_shadow(&w); gfx_state(ST_ZTEST | ST_ZWRITE | ST_NOCOLOR | ST_BIAS); if (k == 1 && !(scene_skip >> 2 & 1)) props_shadow(&w, 56); if (!(scene_skip >> 3 & 1)) trees_shadow(&w, k == 1 ? 56 : 220); }
	}
	gfx_scissor(0, 0, SH, SH); gfx_resolve(0, m->t);
}
bool scene_fit(float ms, float dt)
{
	static float avg, hold, calm; if (ms <= 0) return false; avg = avg <= 0 ? ms : lerpf(avg, ms, minf(dt * 4, 1)); hold -= dt; int was_ = scene_size; calm = avg < 21.5f ? calm + dt : 0; if (hold > 0) return false;
	if (avg > 31) { if (scene_size < SIZES - 1) scene_size = mini(scene_size + (avg > 45 ? 2 : 1), SIZES - 1); else if (detail > .5f) detail -= .125f; else return false; hold = .7f; avg = 0; }
	else if (calm > 4 && (detail < 1 || scene_size > 0)) { if (detail < 1) detail = minf(detail + .125f, 1); else scene_size--; hold = 1.5f; calm = 0; avg = 0; }
	return scene_size != was_;
}
// Water on the lens. Three grids of cells hold at most one drop each; it forms, stays, slides down a little and is gone, and another one follows
static void drops(float wet)
{
	static const struct { float s, k, bend; int nx, ny; } GR[3] = { { 24, .30f, .05f, 43, 24 }, { 11, .38f, .10f, 20, 11 }, { 5, .42f, .20f, 9, 5 } }; static float o[1100][4]; int n = 0; const float t = fposmod(sky.phase, 900);
	for (int g = 0; g < 3; g++) for (int y = -GR[g].ny; y < GR[g].ny; y++) for (int x = -GR[g].nx; x < GR[g].nx; x++) {
		const u32 h = hash2(x * 3 + g, y * 7 + 11); const float a = (float)(h & 65535) * (1 / 65536.0f), b = (float)(h >> 16) * (1 / 65536.0f), k = t * (.05f + .10f * a) + b; const int turn = (int)k;
		if ((float)(hash2((int)(h >> 8), turn) >> 16) * (1 / 65536.0f) > wet * GR[g].k) continue; const float life = k - (float)turn, r = (.10f + .24f * a * a) * smooth(1, .75f, life) * smooth(0, .03f, life); if (r < .012f || n == N_OF(o)) continue;
		float *q = o[n++]; const float e = 1 / GR[g].s; q[0] = ((float)x + .5f + (a - .5f) * .45f) * e; q[1] = ((float)y + .5f + (b - .5f) * .45f + .10f * smooth(.55f, 1, life)) * e; q[2] = r * e; q[3] = GR[g].bend;
	}
	const u32 at = n ? dyn_put(o, (u32)n * 16) : 0; if (at) { gfx_use(S_DROPS); gfx_stream(0, at, (u32)n * 16); gfx_draw_inst(6, 0, n); }
}
static void lens(const scene *s, float dt)
{
	xf c = cam.at; float d[5][4], q[4][4]; memset(d, 0, sizeof d); memset(q, 0, sizeof q); const float n = .06f, f = 7000; int k = scene_size; xf w = have_was && !cam.cut ? was : c;
	// this picture's space seen from the camera one picture ago, x and y already as places on the picture
	const v3 *a[3] = { &w.b.x, &w.b.y, &w.b.z }; const float u[3] = { .5f / cam.tanx, -.5f / cam.tany, 1 }; for (int i = 0; i < 3; i++) { set4(d[i], mul(V3(dot(*a[i], c.b.x), dot(*a[i], c.b.y), dot(*a[i], c.b.z)), u[i]), 0); q[0][i] = dot(*a[i], sub(c.o, w.o)) * u[i]; }
	float rc = sqrtf(1 + 1.7778f * 1.7778f), ng = sky.night; static u32 r = 1; r = r * 1664525u + 1013904223u;
	d[3][0] = cam.tanx; d[3][1] = cam.tany; d[3][2] = cam.alpha; d[3][3] = s->menu ? .16f : .26f * cfg.lens; d[4][0] = rc; d[4][1] = 1 / tanf(rc * cam.alpha); d[4][2] = (r >> 8 & 127) / 128.0f; d[4][3] = (r >> 16 & 127) / 128.0f;
	q[1][0] = 1.0f / SIZE[k][0]; q[1][1] = 1.0f / SIZE[k][1]; q[1][2] = SIZE[k][0]; q[1][3] = SIZE[k][1]; q[2][0] = f / (f - n); q[2][1] = f * n / (f - n); q[2][2] = minf(cam.shutter / maxf(dt, .004f), 1.2f); q[2][3] = 1 - s->dark;
	q[3][0] = cfg.grain * lerpf(.020f, .085f, clampf(ng + .25f * sky.cloud, 0, 1));
	gfx_begin(SCREEN_W, SCREEN_H, 0); gfx_state(0); gfx_use(S_LENS); gfx_bind(1, col[k]); gfx_bind(2, dep[k]); gfx_bind(3, TX.grain); gfx_vs(VS_D, d, 5); gfx_ps(PS_Q, q, 4); gfx_stream(0, net_v, (NX + 1) * (NY + 1) * 8); gfx_draw_idx(net_i, NX * NY * 6); if (cam.wet > .02f) drops(cam.wet); was = c; have_was = true; cam.cut = false;
}
void scene_draw(const scene *s, float dt)
{
	int k = scene_size, W = SIZE[k][0], H = SIZE[k][1]; scene_scale = W / 1280.0f; const xf *c = &cam.at; v3 fwd = mul(c->b.z, -1), e = c->o; float ex = sky.expo, tm = fposmod(sky.phase, 900), night = sky.night, bright = 1 + 3 * sky.flash; m4 v = view_of(c), p = persp(cam.tanx, cam.tany, .06f, 7000), vp = m4m(&p, &v);
	memset(F, 0, sizeof F); set4(F[4], e, tm); F[5][0] = e.x; F[5][2] = e.z; F[5][3] = night; F[6][0] = .86f; F[6][1] = .5f; F[6][2] = sky.wind; F[6][3] = tm; set4(F[7], sky.light, 0); F[8][0] = ground_h0; F[8][1] = ground_hs; F[8][2] = sky.wet; F[8][3] = 2 * cam.tany / H; set4(F[9], c->b.x, 0); set4(F[10], c->b.y, 0); gfx_bind(16, TX.height); gfx_bind(18, TX.noise);
	// shadows: the machine's every picture, the others when they have moved out of place, one at a time
	bool sun = sky.light_rgb.y > 1e-5f; v3 h = norm(V3(fwd.x, 0, fwd.z)), at[3] = { mad(s->r->pos, V3(0, 1, 0), .7f), mad(e, h, 24), mad(e, h, 95) }; static const float FAR_[3] = { 0, 6, 42 }; bool one = false; static int hid; if (hid != scene_skip) { hid = scene_skip; M[1].made = M[2].made = false; } shadow(0, at[0], sun);
	for (int i = 1; i < 3; i++) { smap *m = &M[i]; float dx = m->c.x - at[i].x, dz = m->c.z - at[i].z; bool lost = !m->made || dx * dx + dz * dz > FAR_[i] * FAR_[i] * 16 || dot(m->dir, sky.light) < .995f, due = lost || dx * dx + dz * dz > FAR_[i] * FAR_[i] || dot(m->dir, sky.light) < cosf((i == 1 ? .12f : .3f) * DEG); static u32 st; if (i == 2 && chunks_stamp() != st && !one) { st = chunks_stamp(); due = true; } if (due && (lost || !one)) { shadow(i, at[i], sun); one = true; } }
	set4(P[0], e, tm); set4(P[1], sky.light, night); set4(P[2], mul(sky.light_rgb, ex), 0); for (int i = 0; i < 3; i++) for (int j = 0; j < 4; j++) P[3 + i][j] = sky.sh[i][j] * ex * bright;
	set4(F[25], mul(sky.fog_far, ex * bright), sky.fog_k); set4(F[26], mul(sky.fog_sun, ex * bright), 0); P[8][0] = sky.wet; P[8][1] = sky.pud; P[8][2] = sky.rain; P[8][3] = ex;
	xf hl = xfm(bike_rig, (xf){ m3m(bike.steer.b, m3x(bike.seated ? -.10f : s->r->kind == G2M ? -.02f : -.13f)), xfv(&bike.steer, add(bike.head_l, V3(0, 0, -.04f))) }); static const float EN[MACHINES] = { 44, 24, 31 }; set4(P[9], hl.o, 1 / (46.0f * 46)); set4(P[10], mul(hl.b.z, -1), 1 / (1 - cosf(50 * DEG))); set4(P[11], mul(V3(1, .96f, .90f), s->lamp_on ? EN[s->r->kind] * ex * s->lamp : 0), 1 - P[10][3]);
	set4(P[12], xfv(&bike_rig, add(bike.tail, V3(0, 0, .12f))), s->tail_on ? (.25f + 1.1f * s->brake) * ex : 0); P[13][0] = .062f * 72 * night * ex; P[13][1] = ground_h0; P[13][2] = ground_hs; for (int i = 0; i < 3; i++) memcpy(F[16 + i * 3], M[i].row, 48); P[24][0] = sky.env_k * ex * bright; { v3 a = norm(V3(sky.sun.x, 0, sky.sun.z)); F[27][0] = a.x; F[27][1] = a.z; }
	gfx_begin(W, H, col[k]); vs_frame(&vp); gfx_ps(0, P, 32); gfx_bind(11, TX.lamps); gfx_bind(12, TX.env); for (int i = 0; i < 3; i++) gfx_bind(13 + i, M[i].t);
	view w = { .eye = e, .lod = e, .px = F[8][3], .dark = night > .02f, .wet = sky.wet > .02f, .reach = 0 }; view_planes(&w, &vp);
#define DO(k, x) if (!(scene_skip >> k & 1)) x
	DO(0, bike_draw(&w)); DO(1, chunks_draw(&w)); DO(2, props_draw(&w)); DO(3, trees_draw(&w)); DO(4, grass_draw(&w)); DO(5, terrain_draw(&w)); DO(6, trees_far(&w)); DO(7, horizon_draw(&w)); DO(8, sky_draw(&w)); DO(9, chunks_marks(&w));
	{ v3 a = mul(add(V3(sky.sh[0][3], sky.sh[1][3], sky.sh[2][3]), mul(sky.light_rgb, .25f)), .046f * ex); float q[4] = { sqrtf(minf(a.x * 2, 1)), sqrtf(minf(a.y * 2, 1)), sqrtf(minf(a.z * 2, 1)), 1 }; DO(10, wires_draw(&w, q)); } DO(11, glows_draw(&w, night)); DO(12, fx_draw(&w));
	gfx_resolve(col[k], dep[k]); lens(s, dt);
}
