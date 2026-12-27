// Letters, riding display, menus, map and the machine's own display, all from one sheet of letters and shapes.
#include <stdio.h>
#include "game.h"
#define C(r, g, b, a) ((u32)(r) | (u32)(g) << 8 | (u32)(b) << 16 | (u32)(a) << 24)
enum { INK = 0, MAXV = 24000 }; static const u32 WHITE = C(237, 240, 237, 255), DIM = C(237, 240, 237, 150), ACC = C(250, 158, 51, 255);
typedef struct { u16 code; s16 x, y, w, h, x0, y0, adv; } glyph; static struct { int size, asc, n; glyph *g; } FT[6]; static s16 SHAPE[3][4]; typedef struct { float x, y, u, v; u32 c; } vert; static vert *V; static int nv, TW, TH; static float SX = 1, SY = 1; int ui_page; float ui_fps = 30, ui_cpu_ms;
void ui_open(void)
{
	u32 n; u8 *d = load_all("font.bin", &n); u32 L = rd32(d); const u8 *q = d + 4; int k = (int)rd32(q); q += 4; if (k != 6 || n != L + 4 + (1 << 20)) die("font.bin is damaged");
	for (int i = 0; i < k; i++) { FT[i].size = (s16)rd16(q); FT[i].asc = (s16)rd16(q + 2); FT[i].n = (s16)rd16(q + 6); q += 8; FT[i].g = big_alloc((size_t)FT[i].n * sizeof(glyph)); for (int j = 0; j < FT[i].n; j++, q += 16) { u16 *o = (u16 *)&FT[i].g[j]; for (int e = 0; e < 8; e++) o[e] = rd16(q + e * 2); } }
	for (int i = 0; i < 12; i++) SHAPE[i / 4][i % 4] = (s16)rd16(q + i * 2); TX.font = tex_new(FMT_R8, 1024, 1024, 1, TX_CLAMP, 0); for (int y = 0; y < 1024; y += 128) tex_put(TX.font, 0, y, 128, d + 4 + L + y * 1024); tex_wrote(TX.font); free(d); V = big_alloc(MAXV * sizeof(vert));
}
void ui_begin(int w, int h) { TW = w; TH = h; nv = 0; SX = SY = 1; }
void ui_end(void)
{
	if (!nv) return; float D[4] = { 2.0f / TW, 2.0f / TH, 0, 0 }; gfx_state(ST_ALPHA); gfx_use(S_UI); gfx_bind(1, TX.font); gfx_vs(VS_D, D, 1);
	for (int i = 0; i < nv; i += 3000) { int n = mini(3000, nv - i); u32 a = dyn_put(V + i, (u32)n * 20); if (!a) break; gfx_stream(0, a, (u32)n * 20); gfx_draw(n); } nv = 0;
}
static void tri(float x0, float y0, float x1, float y1, float x2, float y2, u32 c) { if (nv + 3 > MAXV) return; const s16 *s = SHAPE[2]; float u = (s[0] + 2) / 1024.0f, v = (s[1] + 2) / 1024.0f; V[nv++] = (vert){ x0 * SX, y0 * SY, u, v, c }; V[nv++] = (vert){ x1 * SX, y1 * SY, u, v, c }; V[nv++] = (vert){ x2 * SX, y2 * SY, u, v, c }; }
static void quad(float x, float y, float w, float h, float u, float v, float uw, float vh, u32 c)
{
	if (nv + 6 > MAXV) return; x *= SX; y *= SY; w *= SX; h *= SY; const float k = 1 / 1024.0f; vert a = { x, y, u * k, v * k, c }, b = { x + w, y, (u + uw) * k, v * k, c }, d = { x, y + h, u * k, (v + vh) * k, c }, e = { x + w, y + h, (u + uw) * k, (v + vh) * k, c }; vert *o = V + nv; o[0] = a; o[1] = b; o[2] = d; o[3] = b; o[4] = e; o[5] = d; nv += 6;
}
void ui_rect(float x, float y, float w, float h, u32 c) { const s16 *s = SHAPE[2]; quad(x, y, w, h, s[0] + 1, s[1] + 1, 2, 2, c); }
static void disc(float x, float y, float r, u32 c, int soft) { const s16 *s = SHAPE[soft]; quad(x - r, y - r, 2 * r, 2 * r, s[0], s[1], s[2], s[3], c); }
static int next_code(const u8 **p) { const u8 *s = *p; int c = *s++; if (c >= 0xE0 && s[0] && s[1]) { c = (c & 15) << 12 | (s[0] & 63) << 6 | (s[1] & 63); s += 2; } else if (c >= 0xC0 && s[0]) { c = (c & 31) << 6 | (s[0] & 63); s++; } *p = s; return c; }
static const glyph *find(int f, int c) { int a = 0, b = FT[f].n - 1; while (a <= b) { int m = (a + b) / 2, k = FT[f].g[m].code; if (k == c) return &FT[f].g[m]; if (k < c) a = m + 1; else b = m - 1; } return NULL; }
float ui_width(int f, float size, const char *s) { float w = 0; const u8 *p = (const u8 *)s; while (*p) { const glyph *g = find(f, next_code(&p)); if (g) w += g->adv / 16.0f; } return w * size / FT[f].size; }
float ui_text(int f, float size, float x, float y, const char *s, u32 c, int al)      // y is the line the letters stand on; al 0 left, 1 middle, 2 right
{
	float k = size / FT[f].size, w = al ? ui_width(f, size, s) : 0, x0 = x; x -= w * al * .5f; if (k == 1 && SX == 1) { x = floorf(x + .5f); y = floorf(y + .5f); } const u8 *p = (const u8 *)s;
	while (*p) { const glyph *g = find(f, next_code(&p)); if (!g) continue; if (g->w > 1) quad(x + g->x0 * k, y + g->y0 * k, g->w * k, g->h * k, g->x, g->y, g->w, g->h, c); x += g->adv / 16.0f * k; } return x - x0;
}
static u32 fade(u32 c, float a) { return (c & 0xFFFFFF) | (u32)((c >> 24) * clampf(a, 0, 1)) << 24; }
static void shaded(int f, float size, float x, float y, const char *s, u32 c, int al)      // readable over a bright road
{
	static const s8 D[8][2] = { { -2, 0 }, { 2, 0 }, { 0, -2 }, { 0, 2 }, { -1, -1 }, { 1, -1 }, { -1, 1 }, { 1, 2 } }; u32 b = C(0, 0, 0, (c >> 24) * 30 / 255); float k = maxf(size / 40, .6f); for (int i = 0; i < 8; i++) ui_text(f, size, x + D[i][0] * k, y + D[i][1] * k, s, b, al); ui_text(f, size, x, y, s, c, al);
}
// ---- short messages
static char toast[80]; static float toast_t; void ui_toast(const char *s, float t) { snprintf(toast, sizeof toast, "%s", s); toast_t = t; }
void ui_loading(float k, const char *what)
{
	static double last; double n = now_s(); if (n - last < .05 && k != 0) return; last = n; float x = 64, y = SCREEN_H - 76; gfx_begin(SCREEN_W, SCREEN_H, 0); ui_begin(SCREEN_W, SCREEN_H); ui_rect(0, 0, SCREEN_W, SCREEN_H, C(8, 8, 9, 255)); ui_text(F_TITLE, 36, x, y - 34, "Durlești Ride", WHITE, 0); float e = x + ui_text(F_SMALL, 18, x, y - 6, what, DIM, 0); if (k >= 0) { ui_rect(x, y + 14, 420, 3, C(255, 255, 255, 30)); ui_rect(x, y + 14, 420 * clampf(k, 0, 1), 3, ACC); } else ui_text(F_SMALL, 18, e, y - 6, "..." + 2 - (int)(n * 3) % 3, DIM, 0); ui_end(); gfx_present(2);
}
// ---- the riding display
typedef struct { float cx, cy, R, z, c, s; v2 p; } map_ctx;
static void line(float ax, float ay, float bx, float by, float w, u32 c) { float dx = bx - ax, dy = by - ay, l = sqrtf(dx * dx + dy * dy); if (l < .01f) return; dx *= w * .5f / l; dy *= w * .5f / l; tri(ax - dy, ay + dx, ax + dy, ay - dx, bx - dy, by + dx, c); tri(ax + dy, ay - dx, bx + dy, by - dx, bx - dy, by + dx, c); }
static void street(void *a, v2 p, v2 q, int kind, float width)
{
	const map_ctx *m = a; if (kind == 3) return; float x0 = p.x - m->p.x, y0 = p.y - m->p.y, x1 = q.x - m->p.x, y1 = q.y - m->p.y, ax = (x0 * m->c - y0 * m->s) * m->z, ay = (x0 * m->s + y0 * m->c) * m->z, bx = (x1 * m->c - y1 * m->s) * m->z, by = (x1 * m->s + y1 * m->c) * m->z;
	// keep the part inside the circle
	float dx = bx - ax, dy = by - ay, A = dx * dx + dy * dy, B = ax * dx + ay * dy, K = ax * ax + ay * ay - m->R * m->R, d = B * B - A * K; if (A < 1e-6f || d <= 0) return; d = sqrtf(d); float t0 = maxf((-B - d) / A, 0), t1 = minf((-B + d) / A, 1); if (t0 >= t1) return;
	line(m->cx + ax + dx * t0, m->cy + ay + dy * t0, m->cx + ax + dx * t1, m->cy + ay + dy * t1, clampf(width * m->z * .55f, 1.2f, 6), kind ? C(255, 255, 255, 95) : C(255, 255, 255, 200));
}
void ui_hud(const ride *r, float dt)
{
	static float kmh, chk, st_t, st_a; static char name[64]; char b[96]; kmh = lerpf(kmh, fabsf(r->v) * 3.6f, minf(dt * 12, 1)); chk -= dt; st_t -= dt; st_a = toward(st_a, st_t > 0 ? 1 : 0, dt * 1.4f); toast_t -= dt;
	if (chk < 0) { chk = .5f; const char *s = street_at(V2(r->pos.x, r->pos.z)); if (s && *s && strcmp(s, name)) { snprintf(name, sizeof name, "%s", s); st_t = 5; } }
	float mx = SCREEN_W * cfg.edge, my = SCREEN_H * cfg.edge, k = cfg.hud_scale, ex = SCREEN_W - mx, ey = SCREEN_H - my - 26 * k; const u32 w = C(255, 255, 255, 240), g = C(255, 255, 255, 195);
	if (toast_t > 0) shaded(F_TEXT, 23, SCREEN_W / 2.0f, my + 40, toast, fade(C(255, 255, 255, 245), toast_t * 3), 1);
	if (!cfg.hud) return;
	if (cfg.hud_speed) { float un = ui_width(F_TEXT, 21 * k, "km/h"); snprintf(b, sizeof b, "%d", (int)(kmh * (cfg.mph ? .6214f : 1) + .5f)); shaded(F_DIGITS, 72 * k, ex - un - 8 * k, ey - 14 * k, b, w, 2); shaded(F_TEXT, 21 * k, ex, ey - 14 * k, cfg.mph ? "mph" : "km/h", g, 2); }
	if (cfg.hud_battery) { float L = 170 * k; ui_rect(ex - L, ey, L, 4 * k, C(0, 0, 0, 90)); ui_rect(ex - L, ey, L * r->soc, 4 * k, r->soc > .15f ? w : C(255, 115, 51, 255)); snprintf(b, sizeof b, "%d%%", (int)(r->soc * 100 + .5f)); shaded(F_SMALL, 18 * k, ex - L - 10 * k, ey + 8 * k, b, g, 2); shaded(F_SMALL, 18 * k, ex, ey + 26 * k, r->s->modes[r->mode].name, g, 2); }
	if (cfg.hud_street && st_a > .01f && *name) shaded(F_BOLD, 26 * k, mx, SCREEN_H - my, name, fade(w, st_a), 0);
	if (cfg.hud_fps) { snprintf(b, sizeof b, "%.0f fps   GPU %.1f ms   CPU %.1f ms   %d%%", ui_fps, gfx_gpu_ms(), ui_cpu_ms, (int)(scene_scale * 100 + .5f)); shaded(F_SMALL, 18, ex, my + 18, b, g, 2); }
	if (r->wh_t > .3f && r->crash <= 0) {      // on the rear wheel: time, metres, and where the balance lies
		float X = SCREEN_W / 2.0f, Y = my + 84, full = r->balance * 1.25f, p = clampf(ride_nose(r) / full, 0, 1), L = 220; snprintf(b, sizeof b, "%.1f s   %.0f m", r->wh_t, r->wh_d); shaded(F_PANEL, 30, X, Y, b, w, 1); ui_rect(X - L / 2, Y + 14, L, 4, C(0, 0, 0, 100)); ui_rect(X - L / 2 + L * .8f - L * .07f, Y + 14, L * .14f, 4, ACC); ui_rect(X - L / 2 + L * p - 2, Y + 9, 4, 14, w);
	}
	if (cfg.hud_map) {
		float R = 88 * k; map_ctx m = { mx + R, SCREEN_H - my - 40 * k - R, R, .32f * k, cosf(r->yaw), sinf(r->yaw), V2(r->pos.x, r->pos.z) }; disc(m.cx, m.cy, R * 1.03f, C(8, 9, 10, 145), 0); roads_near(m.p, R / m.z, street, &m); float x = m.cx, y = m.cy; tri(x, y - 9, x + 6, y + 7, x, y + 4, ACC); tri(x, y - 9, x, y + 4, x - 6, y + 7, ACC);
	}
}
// ---- menus: each page is run through once a picture; the row in focus takes the buttons
static int focus_, row, rows, stack[8], ns, keep[PAGES]; static float X, Y, W; static struct { bool ok, back; int dx; } act; static float held; static float scroll; static bool first_;
static float line_(float h) { float y = Y; Y += h; return y; }
static bool take_row(float h) { bool f = row == focus_; float y = Y; if (f) { ui_rect(X - 14, y, W + 22, h, C(255, 255, 255, 20)); ui_rect(X - 14, y, 3, h, ACC); } row++; return f; }
static void title(const char *s, const char *sub_) { ui_text(F_TITLE, 36, X, line_(sub_ ? 34 : 50) + 32, s, WHITE, 0); if (sub_) ui_text(F_SMALL, 18, X, line_(38) + 18, sub_, DIM, 0); }
static bool button(const char *s) { bool f = take_row(36); ui_text(F_TEXT, 23, X, line_(36) + 26, s, f ? C(255, 255, 255, 255) : WHITE, 0); if (f && act.ok) { sound_click(SND_MENU); act.ok = false; return true; } return false; }
static bool value(const char *s, const char *v, bool f) { ui_text(F_TEXT, 21, X, Y + 24, s, f ? C(255, 255, 255, 255) : WHITE, 0); ui_text(F_TEXT, 21, X + W, Y + 24, v, f ? ACC : DIM, 2); Y += 34; return f; }
static bool toggle(const char *s, s32 *v) { bool f = value(s, *v ? "On" : "Off", take_row(34)); if (f && (act.ok || act.dx)) { *v = !*v; act.ok = false; act.dx = 0; sound_click(SND_MENU); return true; } return false; }
static bool choice(const char *s, s32 *v, const char *const *names, int n) { bool f = value(s, names[clampi(*v, 0, n - 1)], take_row(34)); int d = act.ok ? 1 : act.dx; if (f && d) { *v = (*v + d + n) % n; act.ok = false; act.dx = 0; sound_click(SND_MENU); return true; } return false; }
enum { AS_PCT, AS_DEG, AS_TIME }; 
static bool slider(const char *s, float *v, float a, float b, float step, int as)
{
	bool f = take_row(34); char t[24]; if (as == AS_TIME) snprintf(t, sizeof t, "%d:%02d", (int)*v, (int)(fractf(*v) * 60)); else snprintf(t, sizeof t, as == AS_DEG ? "%.0f°" : "%.0f%%", as == AS_DEG ? *v : *v * 100); ui_text(F_TEXT, 21, X, Y + 24, s, f ? C(255, 255, 255, 255) : WHITE, 0); ui_text(F_TEXT, 21, X + W, Y + 24, t, f ? ACC : DIM, 2);
	float x = X + W - 190, k = (*v - a) / (b - a); ui_rect(x, Y + 16, 120, 3, C(255, 255, 255, 45)); ui_rect(x, Y + 16, 120 * k, 3, f ? ACC : DIM); disc(x + 120 * k, Y + 17.5f, 6, WHITE, 0); Y += 34; if (f && act.dx) { float n = *v + step * act.dx; if (as == AS_TIME) n = fposmod(n, 24); else n = clampf(roundf(n / step) * step, a, b); act.dx = 0; if (n != *v) { *v = n; return true; } } return false;
}
static void text(const char *s, u32 c, float gap)
{
	char l[200]; int n = 0; float w = 0, sp = ui_width(F_SMALL, 18, " "); const char *p = s;
	while (*p) { char q[80]; int k = 0; while (*p && *p != ' ' && *p != '\n' && k < 79) q[k++] = *p++; q[k] = 0; float a = ui_width(F_SMALL, 18, q); if (n && w + sp + a > W) { ui_text(F_SMALL, 18, X, line_(24) + 18, l, c, 0); n = 0; w = 0; } n += snprintf(l + n, sizeof l - (size_t)n, n ? " %s" : "%s", q); w += (w > 0 ? sp : 0) + a; if (*p == '\n') { ui_text(F_SMALL, 18, X, line_(24) + 18, l, c, 0); n = 0; w = 0; if (p[1] == '\n') { line_(10); p++; } } if (*p) p++; }
	if (n) ui_text(F_SMALL, 18, X, line_(24) + 18, l, c, 0); line_(gap);
}
void ui_show(int p)
{
	if (p == P_MAIN || p == P_PAUSE || p == P_NONE) { ns = 0; if (p) keep[p] = p == P_PAUSE ? 0 : keep[p]; } else if (ui_page && ui_page != p && ns < 8) { keep[ui_page] = focus_; stack[ns++] = ui_page; } if (ui_page == P_NONE) held = .2f; ui_page = p; focus_ = p == P_MAIN || p == P_PAUSE ? keep[p] : 0; scroll = 0; first_ = true;
}
static void back(void) { sound_click(SND_MENU); int p = ns ? stack[--ns] : game_state == ST_PAUSE ? P_PAUSE : P_MAIN; ui_page = p; focus_ = keep[p]; scroll = 0; }
void ui_input(const pad *p, float dt)
{
	memset(&act, 0, sizeof act); if (!ui_page) return; int dy = (p->down & B_DOWN || p->ly < -.55f) - (p->down & B_UP || p->ly > .55f), dx = (p->down & B_RIGHT || p->lx > .55f) - (p->down & B_LEFT || p->lx < -.55f); static int lx, ly; static int reps;
	if (dx != lx || dy != ly) { held = .38f; reps = 0; act.dx = dx; if (dy && rows) focus_ = (focus_ + dy + rows) % rows; } else if (dx || dy) { held -= dt; if (held <= 0) { held = reps++ > 8 ? .035f : .10f; act.dx = dx; if (dy && rows) focus_ = clampi(focus_ + dy, 0, rows - 1); } } lx = dx; ly = dy;
	act.ok = p->hit & B_A; act.back = p->hit & B_B; if (act.back && ui_page != P_MAIN && ui_page != P_PAUSE) { back(); act.back = false; } else if (ui_page == P_PAUSE && (p->hit & (B_START | B_B))) game_resume();
}
static const char *const KEYS[][2] = { { "Right trigger", "gas" }, { "Left trigger", "both brakes, hold to push back" }, { "Left stick", "steer, weight back and forward" }, { "Right stick", "look around" }, { "B, hold", "wheelie" }, { "A", "rear brake" }, { "X", "lights" }, { "Y", "camera mount" }, { "RB", "power mode" }, { "LB", "look behind" }, { "D-pad up, down", "map, display" }, { "Back", "back to the road" }, { "Start", "menu" } };
static const char ABOUT[] = "The map is a real square of 4.1 km: Durlești, the western edge of Chișinău and the forest between them. Streets, buildings, heights, tree cover and street names come from open data. House fronts, yards and small things are filled in.\n\nMap data © OpenStreetMap contributors, Overture Maps Foundation (ODbL). Heights: Copernicus DEM GLO-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA. Canopy height: Meta and World Resources Institute (CC BY 4.0). Land cover: ESA WorldCover 2021 (CC BY 4.0).\n\nSurfaces and leaves from photoscans by Poly Haven, CC0. Barlow typeface, SIL Open Font License. Built with xsdk.\n\nSur-Ron and KuKirin are trademarks of their owners. This game is not connected with them.";
void ui_menu(float dt)
{
	if (!ui_page) return; (void)dt; float mx = maxf(SCREEN_W * cfg.edge, 40), my = maxf(SCREEN_H * cfg.edge, 30); X = mx + 6; W = ui_page == P_ABOUT ? 560 : 420; ui_rect(0, 0, X + W + 40, SCREEN_H, C(9, 10, 10, 208)); Y = my + 8; row = 0; int page = ui_page;
	switch (page) {
	case P_MAIN: { const spec *s = &SPEC[cfg.machine]; title(s->title, s->sub); if (button("Ride")) ui_show(P_PLACE); if (button("Change machine")) ui_show(P_MACHINE); if (button("Time and weather")) ui_show(P_SKY); if (button("Camera")) ui_show(P_CAMERA); if (button("Settings")) ui_show(P_SETTINGS); if (button("Controls")) ui_show(P_KEYS); if (button("About the place")) ui_show(P_ABOUT); if (button("Quit")) game_quit(); if (cfg.best_m[cfg.machine] >= 1) { char b[64]; line_(16); snprintf(b, sizeof b, "Longest wheelie %.0f m, %.1f s", cfg.best_m[cfg.machine], cfg.best_s[cfg.machine]); text(b, DIM, 0); } break; }
	case P_PAUSE: { const char *s = street_at(V2(me.pos.x, me.pos.z)); title("Paused", s && *s ? s : NULL); if (button("Continue")) game_resume(); if (button("Back to the road")) { game_back_to_road(); game_resume(); } if (button("Charge the battery")) { me.soc = 1; ui_toast("Battery full", 1.8f); game_resume(); } if (button("Time and weather")) ui_show(P_SKY); if (button("Camera")) ui_show(P_CAMERA); if (button("Settings")) ui_show(P_SETTINGS); if (button("Controls")) ui_show(P_KEYS); if (button("Garage and places")) game_to_menu(); break; }
	case P_MACHINE:
		title("Machine", NULL); for (int i = 0; i < MACHINES; i++) { bool f = row == focus_; take_row(62); ui_text(F_TEXT, 25, X, Y + 28, SPEC[i].title, i == cfg.machine ? ACC : f ? C(255, 255, 255, 255) : WHITE, 0); ui_text(F_SMALL, 18, X, Y + 52, SPEC[i].sub, DIM, 0); line_(68); if (f && act.ok) { act.ok = false; sound_click(SND_MENU); game_machine(i); } }
		if (cfg.machine == SURRON) choice("Colour", &cfg.paint, PAINT_NAME, 3); break;
	case P_PLACE: title("Start from", NULL); for (int i = 0; i < PLACES; i++) if (button(PLACE_NAME[i])) game_start(i); break;
	case P_SKY: { static const char *const CL[4] = { "Stopped", "1 h = 3 min", "1 h = 1 min", "Real time" }, *const CH[2] = { "Stays", "On its own" }; title("Time and weather", NULL); slider("Time of day", &sky.hour, 0, 24, 1 / 12.0f, AS_TIME); choice("Clock", &cfg.clock, CL, 4); cfg.weather = sky.kind; if (choice("Weather now", &cfg.weather, WEATHER_NAME, WEATHERS)) game_weather(); choice("Weather changes", &cfg.changing, CH, 2); break; }
	case P_CAMERA: { static const char *const BL[3] = { "Off", "Like the camera", "Long shutter" }; title("Camera", NULL); if (choice("Mount", &cfg.mount, MOUNT_NAME, MOUNTS)) cam_snap(); slider("Field of view", &cfg.fov, 80, 150, 1, AS_DEG); slider("Stabilisation", &cfg.stabil, 0, 1, .05f, AS_PCT); slider("Vibration", &cfg.shake, 0, 2, .05f, AS_PCT); toggle("Level horizon", &cfg.horizon); slider("Lens distortion", &cfg.lens, 0, 1, .05f, AS_PCT); choice("Motion blur", &cfg.blur, BL, 3); slider("Sensor noise", &cfg.grain, 0, 1, .05f, AS_PCT); toggle("Drops on the lens", &cfg.drops); toggle("Invert look", &cfg.invert); break; }
	case P_SETTINGS: {      // the last line leaves one kind of thing out of the picture, its shadow too: if a fault goes with it, that is where to look. Not kept for the next start
		static const char *const HIDE[15] = { "Nothing", "Machine", "Houses, fences", "Poles, signs", "Near trees", "Grass", "Ground", "Far trees", "Horizon", "Sky", "Road marks", "Wires", "Lamp glow", "Dust, rain", "All shadows" }; static s32 hide; title("Settings", NULL); if (button("Riding")) ui_show(P_RIDING); if (button("Display while riding")) ui_show(P_HUD); if (button("Sound")) ui_show(P_AUDIO); if (button("Camera")) ui_show(P_CAMERA); if (choice("Test: hide", &hide, HIDE, 15)) { scene_skip = hide ? 1 << (hide - 1) : 0; log_line("hidden: %s", HIDE[hide]); } break; }
	case P_RIDING: title("Riding", NULL); toggle("Skilled rider help", &cfg.assist); text("Keeps braking, gas and lean just inside the grip, and wheelies short of the balance point. Off means you can lock a wheel, slide out and loop.", DIM, 8); toggle("Battery runs down", &cfg.drain); slider("Steering", &cfg.steer, .4f, 1.6f, .05f, AS_PCT); slider("Rumble", &cfg.rumble, 0, 1, .05f, AS_PCT); break;
	case P_HUD: title("Display while riding", NULL); toggle("Show display", &cfg.hud); toggle("Speed", &cfg.hud_speed); toggle("Battery and mode", &cfg.hud_battery); toggle("Street names", &cfg.hud_street); toggle("Map", &cfg.hud_map); toggle("Frame rate", &cfg.hud_fps); toggle("Miles per hour", &cfg.mph); slider("Size", &cfg.hud_scale, .7f, 1.5f, .05f, AS_PCT); slider("Distance from the edge", &cfg.edge, .02f, .10f, .01f, AS_PCT); break;
	case P_AUDIO: title("Sound", NULL); slider("Everything", &cfg.vol, 0, 1, .05f, AS_PCT); slider("Motor", &cfg.v_motor, 0, 1.5f, .05f, AS_PCT); slider("Tyres and suspension", &cfg.v_tyres, 0, 1.5f, .05f, AS_PCT); slider("Wind", &cfg.v_wind, 0, 1.5f, .05f, AS_PCT); slider("Surroundings", &cfg.v_world, 0, 1.5f, .05f, AS_PCT); break;
	case P_KEYS: title("Controls", NULL); for (int i = 0; i < N_OF(KEYS); i++) { ui_text(F_SMALL, 18, X, Y + 18, KEYS[i][0], WHITE, 0); ui_text(F_SMALL, 18, X + 150, Y + 18, KEYS[i][1], DIM, 0); line_(27); } line_(10); text("Wheelie: hold B and give gas from about 10 km/h. Ease the gas to stay at the mark on the scale. A touches the rear brake and brings the front down.", DIM, 0); break;
	case P_ABOUT: title("About the place", NULL); text(ABOUT, DIM, 0); break;
	default: break;
	}
	rows = page == ui_page ? row : rows; if (focus_ >= maxi(row, 1)) focus_ = 0; float y = SCREEN_H - my - 4, x = X; bool top = page == P_MAIN || page == P_PAUSE;
	if (row) { disc(x + 9, y - 6, 11, C(72, 150, 60, 255), 0); ui_text(F_SMALL, 17, x + 9, y, "A", WHITE, 1); x += 26 + ui_text(F_SMALL, 18, x + 26, y, "Select", DIM, 0) + 22; }
	if (!top || page == P_PAUSE) { disc(x + 9, y - 6, 11, C(176, 48, 40, 255), 0); ui_text(F_SMALL, 17, x + 9, y, "B", WHITE, 1); ui_text(F_SMALL, 18, x + 26, y, page == P_PAUSE ? "Continue" : "Back", DIM, 0); }
	if (toast_t > 0 && game_state != ST_RIDE) toast_t -= dt;
}
// ---- what the machine's own display shows, drawn into a small picture
static void digit(int n, float px, float py, float w, float h, u32 on, u32 off)
{
	static const u8 SEG[10] = { 63, 6, 91, 79, 102, 109, 125, 7, 127, 111 }; const float t = h * .13f, o = t * .384f, P[7][4] = { { 0, 0, w, 0 }, { w, 0, w, h / 2 }, { w, h / 2, w, h }, { 0, h, w, h }, { 0, h / 2, 0, h }, { 0, 0, 0, h / 2 }, { 0, h / 2, w, h / 2 } };
	for (int k = 0; k < 7; k++) {
		bool lit = n >= 0 && SEG[n] >> k & 1; if (!lit && !(off >> 24)) continue; float ax = P[k][0], ay = P[k][1], bx = P[k][2], by = P[k][3], l = sqrtf((bx - ax) * (bx - ax) + (by - ay) * (by - ay)), dx = (bx - ax) / l, dy = (by - ay) / l, qx = -dy * t * .5f, qy = dx * t * .5f; ax += dx * o; ay += dy * o; bx -= dx * o; by -= dy * o; float h2 = t * .5f;
		float q[6][2] = { { ax, ay }, { ax + dx * h2 + qx, ay + dy * h2 + qy }, { bx - dx * h2 + qx, by - dy * h2 + qy }, { bx, by }, { bx - dx * h2 - qx, by - dy * h2 - qy }, { ax + dx * h2 - qx, ay + dy * h2 - qy } }; for (int i = 0; i < 6; i++) { q[i][0] += px + (h - q[i][1]) * .10f; q[i][1] += py; } for (int i = 1; i < 5; i++) tri(q[0][0], q[0][1], q[i][0], q[i][1], q[i + 1][0], q[i + 1][1], lit ? on : off);
	}
}
static void number(int v, int n, float x, float y, float w, float h, float gap, u32 c, u32 off) { int p = 1; for (int i = 1; i < n; i++) p *= 10; for (int i = 0; i < n; i++, p /= 10) { int q = v / p; digit(q > 0 || i == n - 1 ? q % 10 : -1, x + i * (w + gap), y, w, h, c, off); } }
void dash_draw(const ride *r, bool lamp)
{
	static const s16 S[MACHINES][2] = { { 400, 122 }, { 400, 208 }, { 512, 190 } }; char b[32]; gfx_begin(256, 128, 0); ui_begin(256, 128); SX = 256.0f / S[r->kind][0]; SY = 128.0f / S[r->kind][1]; ui_rect(0, 0, S[r->kind][0], S[r->kind][1], C(0, 0, 0, 255));
	if (r->soc > 0) {
		int v = (int)(fabsf(r->v + r->us_r) * 3.6f * (cfg.mph ? .6214f : 1) + .5f); v = mini(v, 99); const char *un = cfg.mph ? "mph" : "km/h"; const u32 w = C(235, 245, 255, 255), gy = C(153, 178, 204, 255), blue = C(38, 128, 255, 255), gr = C(51, 255, 115, 255);
		if (r->kind == G4) {
			number(v, 2, 182, 26, 52, 108, 26, w, 0); ui_text(F_PANEL, 24, 348, 134, un, gy, 0); ui_text(F_PANEL, 30, 20, 40, "KuKirin", blue, 0); ui_rect(20, 54, 104, 4, blue); ui_text(F_PANEL, 20, 20, 92, "GEAR", gy, 0); snprintf(b, sizeof b, "%d", r->mode + 1); ui_text(F_PANEL, 40, 76, 98, b, gr, 0); for (int i = 0; i < 3; i++) ui_rect(20 + i * 36, 114, 30, 10, i <= r->mode ? gr : C(15, 41, 23, 255));
			for (int i = 0; i < 10; i++) ui_rect(20 + i * 40, 160, 33, 16, r->soc * 10 > i + .05f ? r->soc > .25f ? C(51, 230, 102, 255) : C(255, 64, 26, 255) : C(13, 18, 20, 255)); snprintf(b, sizeof b, "%.1f V", 49.5f + 17.7f * powf(r->soc, .8f) - r->fdrive * r->v * .00075f); ui_text(F_PANEL, 24, 356, 48, b, w, 0); snprintf(b, sizeof b, "%.1f km", r->odo / 1000); ui_text(F_PANEL, 24, 356, 80, b, w, 0); if (lamp) disc(430, 104, 7, C(77, 178, 255, 255), 0);
		} else if (r->kind == G2M) {
			number(v, 2, 116, 44, 54, 104, 28, w, C(9, 10, 11, 255)); ui_text(F_PANEL, 24, 270, 146, un, w, 0); snprintf(b, sizeof b, "%d", r->mode + 1); ui_text(F_PANEL, 46, 66, 118, b, w, 0); for (int i = 0; i < 5; i++) ui_rect(128 + i * 26, 172, 20, 14, r->soc * 5 > i + .1f ? w : C(13, 13, 15, 255)); snprintf(b, sizeof b, "%.1f", r->odo / 1000); ui_text(F_PANEL, 26, 270, 74, b, w, 0); ui_text(F_PANEL, 18, 270, 98, "KM", w, 0); if (lamp) ui_text(F_PANEL, 20, 60, 66, "LED", C(77, 178, 255, 255), 0);
		} else {
			const u32 c = C(204, 237, 255, 255); number(v, 2, 20, 14, 36, 66, 20, c, C(5, 6, 7, 255)); ui_text(F_PANEL, 22, 138, 82, un, c, 0); ui_text(F_PANEL, 24, 138, 34, r->mode ? "SPORT" : "ECO", r->mode ? C(255, 115, 38, 255) : C(77, 255, 115, 255), 0); number(clampi((int)(r->soc * 100 + .5f), 0, 99), 2, 246, 18, 18, 34, 11, c, 0); ui_text(F_PANEL, 24, 306, 52, "%", c, 0); for (int i = 0; i < 10; i++) ui_rect(212 + i * 17, 66, 13, 16, r->soc * 10 > i + .05f ? c : C(8, 9, 10, 255));
		}
	}
	ui_end(); gfx_resolve(TX.dash, 0);
}
