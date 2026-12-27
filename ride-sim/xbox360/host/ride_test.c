// The PC version's physics test (game/tests/ride_test.gd) on the C port
#include <stdarg.h>
#include <stdio.h>
#include "../src/ride.h"
void log_line(const char *f, ...) { va_list a; va_start(a, f); vprintf(f, a); va_end(a); puts(""); }
_Noreturn void die(const char *f, ...) { va_list a; va_start(a, f); vprintf(f, a); va_end(a); puts(""); exit(2); }
u8 *load_all(const char *n, u32 *s) { (void)n; (void)s; return 0; }
void *big_alloc(size_t n) { return malloc(n); }
static int fails, surf; static const float DT = 1.0f / 120; typedef float (*shape_fn)(float z); static shape_fn shape;
static float flat(float z) { (void)z; return 0; } static float k8(float z) { return z < -30 ? .08f : 0; } static float k12(float z) { return z < -30 ? .12f : 0; } static float wash(float z) { return .02f * sinf(z * 7); } static float drop(float z) { return z < -40 ? -.5f : 0; } static float climb(float z) { return -.15f * minf(z + 25, 0); } static float jump(float z) { return z > -49 ? clampf(-(z + 45) * .17f, 0, .6f) : 0; } static float slope(float z) { return .12f * z; }
static void gnd_at(float x, float z, gnd *o) { (void)x; *o = (gnd){ 100 + shape(z), surf, 2, 0 }; }
static ride mk(int k, int sf, shape_fn sh) { surf = sf; shape = sh; ride r; ride_init(&r, k); r.probe = gnd_at; ride_place(&r, 0, 0, 0); return r; }
static controls inp(float t, float st, float bf, float br) { controls c = { t, bf, br, st, 0, 0, 0 }; return c; }
static void ok(bool c, const char *f, ...) { if (!c) fails++; printf("  %s ", c ? "ok  " : "FAIL"); va_list a; va_start(a, f); vprintf(f, a); va_end(a); puts(""); }
static bool sane(ride *r) { return isfinite(r->v) && isfinite(r->y) && isfinite(r->th) && isfinite(r->lean) && fabsf(r->th) < 1.6f && fabsf(r->lean) < 1.5f && fabsf(r->y - r->pos.y) < 6; }
#define T(r, ...) do { controls c_ = __VA_ARGS__; ride_tick(&r, DT, &c_); } while (0)
#define RUNUP(r, to) do { int g_ = 0; while (r.v < (to) && g_++ < 3000) T(r, inp(1, 0, 0, 0)); if (g_ >= 3000) { fails++; printf("  FAIL never reached %.0f km/h, %s\n", (to) * 3.6f, r.crash ? r.why : "too slow"); } } while (0)
int main(void)
{
	for (int k = 0; k < 3; k++) {
		printf("%s\n", SPEC[k].id); ride r = mk(k, 0, flat); for (int i = 0; i < 240; i++) T(r, inp(0, 0, 0, 0)); ok(fabsf(ride_travel_f(&r)) < .004f && fabsf(ride_travel_r(&r)) < .004f && fabsf(r.v) < .01f, "stands still at its ride height  f %.1f mm r %.1f mm", ride_travel_f(&r) * 1000, ride_travel_r(&r) * 1000);
		float t = 0, t30 = 0, t50 = 0, am = 0, pit = 0; r = mk(k, 0, flat); while (t < 45) { T(r, inp(1, 0, 0, 0)); t += DT; am = maxf(am, r.ax); pit = maxf(pit, r.th); if (!t30 && r.v > 30 / 3.6f) t30 = t; if (!t50 && r.v > 50 / 3.6f) t50 = t; }
		float top = r.v * 3.6f; printf("  0-30 %.2f s  0-50 %.2f s  top %.1f km/h  peak %.1f m/s2  pitch %.1f deg  battery used %.1f%%\n", t30, t50, top, am, pit / DEG, (1 - r.soc) * 100); static const float E[3][4] = { { 74, 84, 1, 2 }, { 55, 64, 1.7f, 3.4f }, { 62, 73, 2, 4.2f } }; ok(top > E[k][0] && top < E[k][1], "top speed"); ok(t30 > E[k][2] && t30 < E[k][3], "0-30 time");
		for (int w = 0; w < 2; w++) { r = mk(k, 0, flat); RUNUP(r, 40 / 3.6f); r.wet = (float)w; float x0 = r.odo, pm = 0; int n = 0; while (r.v > .05f && n < 3000) { T(r, inp(0, 0, 1, 1)); pm = minf(pm, r.th); n++; } ok(r.odo - x0 < (w ? 21 : 15) && r.odo - x0 > 6 && r.crash == 0, "stops from 40 km/h in %.1f m %s, dive %.1f deg", r.odo - x0, w ? "wet" : "dry", -pm / DEG); }
		static const float SP[] = { 8, 25, 45 }; for (int q = 0; q < 3; q++) { float sp = SP[q]; r = mk(k, 0, flat); RUNUP(r, sp / 3.6f); float ml = 0, h0 = r.path, turned = 0, od = r.odo; for (int i = 0; i < 360; i++) { T(r, inp(clampf((sp / 3.6f - r.v) * 1.5f + .25f, 0, 1), 1, 0, 0)); ml = maxf(ml, r.lean); turned += ang_diff(h0, r.path); h0 = r.path; } ok(sane(&r) && r.crash == 0 && turned > .3f, "full turn at %.0f km/h: lean %.0f deg, radius %.1f m", sp, ml / DEG, (r.odo - od) / maxf(turned, .01f)); }
		static const struct { const char *n; float v; shape_fn s; } C[] = { { "kerb 8 cm at 25 km/h", 25, k8 }, { "kerb 12 cm at 15 km/h", 15, k12 }, { "washboard at 35 km/h", 35, wash }, { "drop of 0.5 m at 30 km/h", 30, drop }, { "climb 15 %", 12, climb }, { "jump 0.6 m at 40 km/h", 40, jump } };
		for (int c = 0; c < 6; c++) { r = mk(k, 1, C[c].s); float hm = 0, ai = 0, vm = 99; bool good = true, re = false; for (int i = 0; i < 1400; i++) { T(r, inp(clampf((C[c].v / 3.6f - r.v) * 2 + .2f, 0, 1), 0, 0, 0)); good = good && sane(&r); hm = maxf(hm, r.hit); ai = maxf(ai, r.air); if (r.v > C[c].v / 3.6f * .95f) re = true; if (re) vm = minf(vm, r.v * 3.6f); } ok(good && r.crash == 0, "%s: slowest %.0f km/h, in the air %.2f s, knock %.2f", C[c].n, vm, ai, hm); }
		for (int q = 0; q < 8; q++) { r = mk(k, q, flat); for (int i = 0; i < 900; i++) T(r, inp(1, i < 500 ? 0 : .8f * signf_(sinf(i * .02f)), 0, 0)); ok(sane(&r) && r.crash == 0, "%s: %.0f km/h, slide %.2f", SURFACE_NAME[q], r.v * 3.6f, r.slide); }
		r = mk(k, 0, slope); for (int i = 0; i < 600; i++) T(r, inp(0, 0, 0, 0)); ok(fabsf(r.v) < .05f, "holds on a slope");
	}
#ifdef WHEELIES
#include "wheelie_test.inc"
#endif
	printf("%d failures\n", fails); return fails != 0;
}
