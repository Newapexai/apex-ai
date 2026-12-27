// Action camera on the rider: mounts, body damping, vibration, stabilisation, lens and shutter. Port of gopro.gd.
#include "game.h"
camera cam; const char *const MOUNT_NAME[MOUNTS] = { "Chest", "Helmet", "Handlebar", "Follow" };
typedef struct { float x, v; } spring; static spring yaw, pit, rol; static v3 kp, kv, sv, far_; static bool seen; static float t, ovy; static rng R = { 5 };
static float spring_to(spring *s, float g, float w, float z, float dt, bool ang) { int n = maxi(1, (int)ceilf(dt * w / .25f)); float h = dt / n; for (int i = 0; i < n; i++) { float e = ang ? ang_diff(s->x, g) : g - s->x; s->v += (w * w * e - 2 * z * w * s->v) * h; s->x += s->v * h; } if (ang) s->x = wrap_pi(s->x); return s->x; }
void cam_snap(void) { seen = false; cam.yaw = cam.pitch = 0; cam.cut = true; }
void cam_kick(float p, float r) { kv = add(kv, V3(p, rndr(&R, -.3f, .3f) * fabsf(p), r)); }
static float vfov(void) { const float asp = 1.7778f; float al = maxf(.42f * cfg.lens, .02f), rc = sqrtf(1 + asp * asp), k = rc * tanf(asp * al) / tanf(rc * al); cam.alpha = al; return tanf(cfg.fov * DEG * .5f) / k; }
void cam_lens(const ride *r, float dt, float fov_v)
{
	if (fov_v > 0) { cam.tany = tanf(fov_v * DEG * .5f); cam.alpha = .02f; } else cam.tany = vfov(); cam.tanx = cam.tany * 1.7778f;
	float want = cfg.drops && fov_v <= 0 ? clampf(sky.rain * 1.3f + (sky.pud > .4f && r && fabsf(r->v) > 6 ? .35f : 0), 0, 1) : 0; cam.wet = toward(cam.wet, want, dt * (sky.rain > .02f ? .10f : .05f)); if (fov_v > 0) cam.wet = 0;
	float n = sky.night, dim = clampf(n + smooth(.35f, -.02f, sky.sun.y) * .35f + sky.cloud * .12f, 0, 1); cam.shutter = cfg.blur == 0 || fov_v > 0 ? 0 : cfg.blur == 2 ? 1 / 60.0f : lerpf(1 / 900.0f, 1 / 60.0f, dim);
}
void cam_orbit(v3 c, float o, float bob, float dt)
{
	v3 e = add(c, V3(sinf(o) * 2.75f, .42f + .22f * sinf(bob), cosf(o) * 2.75f)); e.y = maxf(e.y, ground_height(e.x, e.z) + .25f); cam.at.b = look_basis(norm(sub(c, e)), V3(0, 1, 0)); cam.at.o = mad(e, cam.at.b.x, -.62f); cam_lens(NULL, dt, 40);
}
void cam_follow(const xf *rig, const ride *r, float dt)
{
	t += dt; dt = minf(dt, .05f); float S = cfg.stabil, sp = fabsf(r->v); int mt = cfg.mount; bool seated = bike.seated;
	v3 acc = V3(-r->lean_v * .05f, 0, r->ax * .011f); int sub_ = 2; for (int i = 0; i < sub_; i++) { float h = dt / sub_; sv = add(sv, mul(sub(mul(sub(acc, cam.sway), 70), mul(sv, 11)), h)); cam.sway = mad(cam.sway, sv, h); }
	// shake: high frequencies of the chassis reach the camera through the harness
	float jerk = r->vy - ovy, amt = cfg.shake * (1 - .90f * S) * (mt == HELMET ? .55f : mt == BARS ? 1.5f : 1), rgh; static const float ROUGH[SURFACES] = { .0006f, .0016f, .0050f, .0055f, .0085f, .0100f, .0120f, .0018f }; ovy = r->vy;
	kv = add(kv, mul(V3(-jerk * .62f, 0, jerk * .7f * noise1(t * 9 + 50)), amt)); rgh = ROUGH[r->surf_r] * (r->air > 0 ? 0 : 1) * minf(sp / 8, 1.6f) * amt;
	kv = add(kv, mul(V3(noise1(t * 31), noise1(t * 27 + 90) * .6f, noise1(t * 29 + 200)), rgh * 62 * dt * 6)); if (r->hit > .35f) kv = add(kv, mul(V3(-minf(r->hit, 1.6f) * .10f, 0, rndr(&R, -.06f, .06f)), amt));
	for (int i = 0; i < 4; i++) { float h = dt / 4; kp = mad(kp, kv, h); kv = add(kv, mul(add(mul(kp, -950), mul(kv, -24)), h)); } kp = V3(clampf(kp.x, -.05f, .05f), clampf(kp.y, -.05f, .05f), clampf(kp.z, -.05f, .05f));
	// slow part: the rider turns, leans and pitches
	static const float RO[4] = { .74f, .34f, 1, 0 }, YA[4] = { .05f, .22f, 0, 0 }; float f = lerpf(1, .42f, S), gr = atanf(r->grade), pitch = gr * .85f + (r->th - gr) * (mt < BARS ? .35f : .9f), roll = cfg.horizon ? 0 : r->lean * RO[mt], yw = r->yaw + clampf(r->ay / maxf(sp, 3), -.8f, .8f) * YA[mt]; if (r->crash > 0) roll = r->lean * .9f;
	// on the rear wheel the body comes up with the machine, but the rider keeps looking down the road
	if (r->wh_t > 0 && mt < BARS) pitch = gr * .85f + (r->th - gr) * .30f;
	if (!seen) { yaw = (spring){ yw, 0 }; pit = (spring){ pitch, 0 }; rol = (spring){ roll, 0 }; seen = true; far_ = add(sub(rig->o, mul(heading(r->yaw), 2.6f)), V3(0, 1.6f, 0)); cam.sway = sv = kp = kv = V3(0, 0, 0); cam.cut = true; }
	float y = spring_to(&yaw, yw, 21 * f, .92f, dt, true), p = spring_to(&pit, pitch, 15 * f, .80f, dt, false), ro = spring_to(&rol, roll, 17 * f, .90f, dt, false); v3 idle = mul(V3(noise1(t * .35f), noise1(t * .31f + 40), noise1(t * .4f + 80)), .011f * (1 - .6f * S));
	cam.look_t -= dt; if (cam.look_t < 0) { float k = minf(dt * 4, 1); cam.yaw -= cam.yaw * k; cam.pitch -= cam.pitch * k; }
	static const float TI[2][4] = { { -.285f, -.48f, -.17f, 0 }, { -.30f, -.49f, -.16f, 0 } }; float tilt = TI[seated][mt]; v3 pos;
	if (mt == FOLLOW) {
		v3 want = add(sub(r->pos, mul(heading(y + cam.yaw), r->crash > 0 ? 3.2f : 2.75f)), V3(0, 1.42f + sinf(-cam.pitch) * 2, 0)); want.y = maxf(want.y, ground_height(want.x, want.z) + .35f); far_ = len(sub(far_, want)) < 9 ? lerp3(far_, want, 1 - expf(-dt * 11)) : want; v3 tg = add(add(r->pos, V3(0, .98f, 0)), mul(heading(r->yaw), .5f)); cam.at = (xf){ look_basis(norm(sub(tg, far_)), V3(0, 1, 0)), far_ };
	} else {
		if (mt == CHEST) pos = xfv(rig, add(add(bike.chest, seated ? V3(0, .118f, .066f) : V3(0, .055f, .030f)), add(cam.sway, V3(0, r->yr * .55f, 0))));
		else if (mt == HELMET) pos = xfv(rig, add(add(bike.eye, V3(0, .03f, .075f)), add(mul(cam.sway, 1.4f), V3(0, r->yr * .75f, 0))));
		else pos = xfv(rig, xfv(&bike.steer, add(mul(add(bike.grip_l0, bike.grip_r0), .5f), seated ? V3(0, .075f, -.15f) : V3(0, .075f, -.17f))));
		cam.at = (xf){ m3m(m3m(m3y(y + idle.y + kp.y), m3z(ro + idle.z + kp.z)), m3m(m3y(cam.yaw), m3x(p + tilt + idle.x + kp.x + cam.pitch))), pos };
	}
	cam_lens(r, dt, 0);
}
