// Riding physics: suspension, tyres and weight transfer in the plane of the machine, lean and grip across it.
// Height, pitch and wheels are integrated at 600 Hz, everything else once per tick of 1/120 s.
#include "ride.h"
enum { SUB = 5 };
const spec SPEC[MACHINES] = {
	{ "surron", "Sur-Ron Light Bee X", "72 V 35 Ah  ·  10 kW peak  ·  59 kg", 59, 76, 960, 8600, 22.4f, 0, 55, 2520, 1.254f, .311f, .311f, 9, 11, .84f, -.055f, 13.5f, .200f, .200f, .058f, .056f, .32f, .62f, 95000, 2.6f, .35f, .30f, 1250, 760, .90f, 1.26f, .78f, .86f, 5.2f, 7.6f, 5.6f, .62f, 1.25f, .15f, 4, 7.6f, 5.2f, 2, { { "ECO", .46f, .60f }, { "SPORT", 1, 1 } }, .40f },
	{ "g2m", "KuKirin G2 Master", "52 V 20.8 Ah  ·  2 × 1000 W  ·  33 kg", 33, 76, 500, 2950, 16.9f, .5f, 62, 1082, 1.022f, .1275f, .1275f, 5.6f, 5.6f, .93f, .03f, 8.8f, .055f, .050f, .016f, .017f, .42f, .85f, 105000, 2.1f, .10f, .42f, 520, 420, .88f, 1.06f, .72f, .62f, 6.2f, 5.0f, 3.7f, .74f, 1.15f, .15f, 15, 1, 3.4f, 3, { { "1", .40f, .42f }, { "2", .70f, .72f }, { "3", 1, 1 } }, .36f },
	{ "g4", "KuKirin G4", "60 V 20 Ah  ·  2000 W  ·  37 kg", 37, 76, 400, 3900, 19.6f, 0, 48, 1200, 1.050f, .140f, .140f, 4.6f, 7.4f, .94f, .03f, 9.4f, .060f, .055f, .018f, .019f, .45f, .85f, 98000, 2.1f, .10f, .42f, 520, 440, .95f, .88f, .70f, .64f, 5.7f, 5.2f, 3.8f, .74f, 1, .15f, 15, 1, 4.0f, 3, { { "1", .42f, .38f }, { "2", .70f, .68f }, { "3", 1, 1 } }, .36f },
};
// per surface: grip dry, grip wet, rolling resistance, small roughness in metres
static const float MU[] = { .98f, .92f, .60f, .68f, .56f, .55f, .52f, .88f }, MUW[] = { .68f, .62f, .52f, .43f, .36f, .40f, .34f, .54f }, CRR[] = { .014f, .017f, .030f, .028f, .050f, .052f, .070f, .018f }, ROUGH[] = { .0006f, .0016f, .0050f, .0055f, .0085f, .0100f, .0120f, .0018f };
const char *const SURFACE_NAME[SURFACES] = { "asphalt", "worn asphalt", "gravel", "dirt track", "grass", "forest floor", "ploughed soil", "paving" };
static float rough[4096];
void ride_init(ride *r, int kind)
{
	if (rough[0] == 0) { rng g = { 3 * 2654435761u }; for (int i = 0; i < 4096; i++) rough[i] = rndr(&g, -1, 1); }
	memset(r, 0, sizeof *r); const spec *s = r->s = &SPEC[kind]; r->kind = kind; r->mode = s->n_modes - 1; r->soc = 1; r->assist = r->drain = true; r->crash_side = 1; r->why = "";
	r->ms = s->mass - s->mu_f - s->mu_r; float tot = r->ms + s->rider; r->a = s->base * .5f + s->cg; r->b = s->base * .5f - s->cg;      // distances from the centre of mass to the axles
	r->wf = tot * G * r->b / s->base; r->wr = tot * G * r->a / s->base; r->kf = r->wf / s->sag_f; r->kr = r->wr / s->sag_r; r->cf = 2 * s->zc * sqrtf(r->kf * tot * r->b / s->base); r->cr = 2 * s->zr * sqrtf(r->kr * tot * r->a / s->base) * .62f;
	r->krid = s->rider * (TAU * s->rider_hz) * (TAU * s->rider_hz); r->crid = 2 * .42f * s->rider * TAU * s->rider_hz;
}
void ride_place(ride *r, float x, float z, float h)
{
	const spec *s = r->s; r->pos = V3(x, 0, z); r->yaw = r->path = h; r->v = r->lean = r->lean_v = r->beta = r->beta_v = r->steer = r->vy = r->om = r->vr = r->vf = r->vz = r->us_f = r->us_r = r->fx = r->crash = r->wash = r->shift = r->air = r->slide = r->yr = r->ax = r->ay = 0; r->wh_t = r->wh_d = r->wh_done = r->yank = 0;
	v3 f = heading(h); gnd c; r->probe(x + f.x * s->base * .5f, z + f.z * s->base * .5f, &c); float hf = c.h; r->probe(x - f.x * s->base * .5f, z - f.z * s->base * .5f, &c); float hr = c.h;
	r->gf = hf; r->gr = hr; r->zf = hf + s->rf - (r->wf + s->mu_f * G) / s->kt; r->zr = hr + s->rr - (r->wr + s->mu_r * G) / s->kt; r->th = atan2f(hf - hr, s->base); r->grade = (hf - hr) / s->base; r->y = (hf * r->b + hr * r->a) / s->base + s->h; r->pos.y = (hf + hr) * .5f; r->safe = r->pos; r->safe_yaw = h; r->spin_f = r->spin_r = 0;
}
static float grip(const ride *r, int k) { float m = lerpf(MU[k], MUW[k], clampf(r->wet * 1.3f, 0, 1)); return m * (k <= 1 || k == PAVING ? r->s->road : r->s->off); }
// height the axle really follows: a round tyre bridges small dips and climbs edges before reaching them
static gnd profile(const ride *r, float x, float z, v3 f, float rad)
{
	static const float K[] = { -.66f, -.36f, .36f, .66f }, S[] = { .248736f, .067047f, .067047f, .248736f }; gnd c, q; r->probe(x, z, &c);
	for (int i = 0; i < 4; i++) { float d = K[i] * rad; r->probe(x + f.x * d, z + f.z * d, &q); c.h = maxf(c.h, q.h - rad * S[i]); }
	return c;
}
static float bumps(float d, int k) { float u = d / (k != PAVING ? .085f : .10f); int i = ifloor(u); float t = u - i; t = t * t * (3 - 2 * t); return lerpf(rough[i & 4095], rough[(i + 1) & 4095], t) * ROUGH[k] + rough[(i / 13) & 4095] * ROUGH[k] * .5f; }
static void fall(ride *r, const char *w) { if (r->crash > 0) return; r->crash = .001f; r->why = w; r->crash_side = signf_(r->lean + .001f + r->beta); r->hit = 2; }
static void collide(ride *r, v3 d)
{
	const spec *s = r->s; const float lim = 2040; if (fabsf(r->pos.x) > lim || fabsf(r->pos.z) > lim) { r->pos.x = clampf(r->pos.x, -lim, lim); r->pos.z = clampf(r->pos.z, -lim, lim); r->v = toward(r->v, 0, .6f); }
	v3 f = heading(r->yaw); float R = s->radius; static const float K[] = { .42f, -.35f };
	for (int i = 0; i < 2; i++) {
		float cx = r->pos.x + f.x * s->base * K[i], cz = r->pos.z + f.z * s->base * K[i], nx = 0, nz = 0, pen = 0;
		for (int j = 0; j < r->n_walls; j++) { wall w = r->walls[j]; float ex = w.x2 - w.x1, ez = w.z2 - w.z1, px = cx - w.x1, pz = cz - w.z1, t = clampf((px * ex + pz * ez) / maxf(ex * ex + ez * ez, 1e-6f), 0, 1), qx = px - ex * t, qz = pz - ez * t, l = sqrtf(qx * qx + qz * qz); if (l < R && R - l > pen && l > 1e-4f) { pen = R - l; nx = qx / l; nz = qz / l; } }
		for (int j = 0; j < r->n_posts; j++) { post p = r->posts[j]; float qx = cx - p.x, qz = cz - p.z, l = sqrtf(qx * qx + qz * qz), rr = p.r + R * (p.r < .3f ? .75f : 1); if (l < rr && rr - l > pen && l > 1e-4f) { pen = rr - l; nx = qx / l; nz = qz / l; } }
		if (pen <= 0) continue;
		r->pos.x += nx * pen; r->pos.z += nz * pen; float vx = d.x * r->v, vz = d.z * r->v, vn = vx * nx + vz * nz; if (vn >= 0) continue;
		r->hit = maxf(r->hit, -vn * .35f); if (-vn > 6) { fall(r, "crashed"); return; }
		float keep = 1 - .10f * minf(-vn, 3); vx = (vx - nx * vn * 1.18f) * keep; vz = (vz - nz * vn * 1.18f) * keep; float nv = sqrtf(vx * vx + vz * vz); if (vx * f.x + vz * f.z < 0) { r->v = -minf(nv, 1.2f); return; }
		r->v = nv; if (nv > .3f) { float np = atan2f(-vx, -vz); r->path = wrap_pi(r->path + ang_diff(r->path, np) * .6f); d = heading(r->path); r->lean_v += clampf(ang_diff(r->yaw, np), -.5f, .5f) * 1.5f; }
	}
}
static void tumble(ride *r, float dt)
{
	const spec *s = r->s; r->crash += dt; r->v = toward(r->v, 0, dt * 7); v3 d = heading(r->path); r->pos = mad(r->pos, d, r->v * dt); gnd c; r->probe(r->pos.x, r->pos.z, &c); r->pos.y = c.h; r->surf_r = r->surf_f = c.surf; r->lean += ang_diff(r->lean, r->crash_side * 1.38f) * minf(dt * 6, 1); r->th = lerpf(r->th, atanf(r->grade), minf(dt * 7, 1));
	r->y = c.h + s->h; r->zf = r->zr = c.h + s->rf; r->yr = lerpf(r->yr, 0, dt * 5); r->beta += r->crash_side * dt * r->v * .12f; r->yaw = r->path + r->beta; r->us_f = r->us_r = r->fdrive = r->nf = r->nr = 0; r->slide = clampf(r->v / 6, 0, 1); r->steer = lerpf(r->steer, r->crash_side * .4f, dt * 3); r->wh_t = r->wh_d = 0; collide(r, d);
}
// the force that reaches the road; us becomes the slip speed afterwards
static float tyre(const ride *r, float F, float lim, float *us, float dt, float mi)
{
	lim = maxf(lim, 0); float u = *us; if (fabsf(u) < .02f && fabsf(F) <= lim) { *us = 0; return F; }
	float fr = lim * .90f * (fabsf(u) > .02f ? signf_(u) : signf_(F)), n = u + (F - fr) / mi * dt; if (u * n < 0 || (fabsf(n) < .05f && fabsf(F) <= lim)) { *us = 0; return clampf(F, -lim, lim); }
	if (r->v > 0) n = maxf(n, -r->v);
	*us = minf(n, 14); return fr;
}
// nose up against the road, and the heights of both ends of the frame above their rest: far from level the machine turns about its wheel
float ride_nose(const ride *r) { return r->th - atanf(r->grade); }
static void ends(const ride *r, float n, float *front, float *back) { const spec *s = r->s; float c = cosf(n), q = sinf(n), g = r->th - n; *front = r->y + r->a * (g + q) - (s->h - s->rf) * c - s->rf; *back = r->y - r->b * (g + q) - (s->h - s->rr) * c - s->rr; }
static float grip_left(const ride *r, float cap) { float q = r->fx / maxf((r->nf + r->nr) * maxf(cap / G, .1f), 50); return sqrtf(maxf(1 - q * q, 0)); }
void ride_tick(ride *r, float dt, const controls *in)
{
	const spec *s = r->s; r->hit = r->bottom = 0; if (r->crash > 0) { tumble(r, dt); return; }
	const float tot = s->mass + s->rider, thr = clampf(in->thr, 0, 1), bf = clampf(in->bf, 0, 1), br = clampf(in->br, 0, 1), want = clampf(in->steer, -1, 1), mdf = s->modes[r->mode].force, mdt = s->modes[r->mode].top;
	// ---- the rider moves: back when braking, forward under power
	float tsh = clampf(r->ax * .030f, -.8f, .8f) * s->shift / .15f + in->shift * s->shift * -1; r->shift += (clampf(tsh * .15f / maxf(s->shift, .01f), -1, 1) * s->shift - r->shift) * minf(dt * 5, 1);
	bool wheelie = in->wheelie > .1f; if (wheelie) { r->shift += (-s->shift - r->shift) * minf(dt * 9, 1); if ((!r->wh_held || (r->wh_t <= 0 && r->yank <= -.7f)) && r->nf > 0) { r->yank = .55f; r->wh_held = true; } } else r->wh_held = false; r->yank = maxf(r->yank - dt, -1);
	// ---- ground under both wheels
	v3 f = heading(r->yaw); const float half = s->base * .5f; gnd pf = profile(r, r->pos.x + f.x * half, r->pos.z + f.z * half, f, s->rf), pr = profile(r, r->pos.x - f.x * half, r->pos.z - f.z * half, f, s->rr); r->surf_f = pf.surf; r->surf_r = pr.surf; r->paved = pr.dp; r->bowl = pf.m;
	float sp = fabsf(r->v), g1f = pf.h + bumps(r->odo, r->surf_f) * minf(sp * .5f, 1), g1r = pr.h + bumps(r->odo - s->base, r->surf_r) * minf(sp * .5f, 1), ds = maxf(sp * dt, 1e-4f);
	float sf = sp > .7f ? clampf((g1f - r->gf) / ds, -.8f, .8f) * signf_(r->v) : (g1f - g1r) / s->base, sr = sp > .7f ? clampf((g1r - r->gr) / ds, -.8f, .8f) * signf_(r->v) : (g1f - g1r) / s->base; r->grade += ((g1f - g1r) / s->base - r->grade) * minf(dt * 8, 1);
	if (fabsf(g1f - r->gf) > .6f) r->gf = g1f;
	if (fabsf(g1r - r->gr) > .6f) r->gr = g1r;
	// ---- motor and brakes
	float muf = grip(r, r->surf_f), mur = grip(r, r->surf_r), top = s->vmax * mdt * (.93f + .07f * smooth(0, .5f, r->soc)), tv = powf(thr, 1.25f), full = minf(s->force * lerpf(.55f, 1, mdf), s->power * lerpf(mdf, 1, .2f) / maxf(sp, .5f)) * clampf((top * 1.05f - r->v) / (top * .10f), 0, 1) * smooth(0, .03f, r->soc), pull = full * tv, tame = 0;
	if (r->v < -.05f) pull *= .4f;
	const float slope = atanf(r->grade), hf_ = s->h - s->rf, hr_ = s->h - s->rr; float nose = r->th - slope, back = r->b + s->rider / tot * r->shift * 1.6f; r->balance = atanf(back / hr_);
	if (r->assist && thr > .04f && sp > .8f && (wheelie || (r->wh_t > 0 && nose > .06f))) {
		// a practised rider holds it just short of the balance point, on the throttle and the rear brake
		float c = cosf(nose), q = sinf(nose), arm = (s->rr + hr_ * c + r->b * q) * .94f * (1 - s->drive_f), hold = tot * G * (back * c - hr_ * q) / arm, can = full * arm * .5f / (tot * G * hr_);      // only the rear motor pushes; can: how far short of balance it is strong enough to hold
		float aim = wheelie ? r->balance - minf(lerpf(.03f, .17f, thr), can) + in->shift * .03f : 0; r->wh_aim = r->wh_t > 0 ? toward(r->wh_aim, aim, dt * (wheelie ? 2.5f : .8f)) : aim;
		float cmd = hold + ((r->wh_aim - nose) * 2700 - r->om * 230) / arm; pull = clampf(cmd, 0, minf(full, maxf(pull, hold * 1.35f + 60))); tame = clampf(-cmd, 0, s->brake_r);
	} else if (r->assist) { float lim = minf(.21f + .50f * maxf(in->shift, 0), r->balance * .9f); pull *= 1 - smooth(lim * .55f, lim, nose + r->om * .22f); if (in->shift > .3f) tame = clampf((nose + r->om * .2f - r->balance * .95f) * 3000, 0, s->brake_r); }
	r->fdrive = pull; float regen = s->regen * (thr < .02f && r->v > .6f ? 1 : 0) * smooth(.5f, 3, r->v), df = pull * s->drive_f - regen * s->drive_f, dr = (pull - regen) * (1 - s->drive_f);
	float side = clampf(fabsf(r->ay) / maxf(G * minf(muf, mur), .1f), 0, .96f), circ = sqrtf(1 - side * side), Bf = bf * s->brake_f, Br = maxf(br * s->brake_r, tame);
	if (r->assist) { Bf = minf(Bf, maxf(r->nf * muf * circ * .93f, 30)); Br = minf(Br, maxf(r->nr * mur * circ * .93f, 20)); Bf *= 1 - .75f * smooth(.05f, .16f, -nose - r->om * .15f); df = minf(df, r->nf * muf * circ * .97f); dr = minf(dr, maxf(r->nr * mur * circ * .985f, 0)); }
	float sg = sp > .05f ? signf_(r->v) : 0, Ff = tyre(r, df - Bf * sg, r->nf * muf * circ, &r->us_f, dt, s->wheel_i * (s->drive_f > 0 ? 1 : .45f)), Fr = tyre(r, dr - Br * sg, r->nr * mur * circ, &r->us_r, dt, s->wheel_i); r->fx = Ff + Fr;
	// ---- vertical motion, pitch, wheels and rider
	const float h = dt / SUB, I = s->inertia, ct = 260, g0f = r->gf, g0r = r->gr, a = r->a, b = r->b, heave = r->yank > 0 ? tot * G * b * .62f : 0, dgf = (g1f - g0f) / dt, dgr = (g1r - g0r) / dt; float sNf = 0, sNr = 0;
	for (int i = 0; i < SUB; i++) {
		float k = (i + 1.0f) / SUB; r->gf = lerpf(g0f, g1f, k); r->gr = lerpf(g0r, g1r, k);
		float tf = r->gf + s->rf - r->zf, tr = r->gr + s->rr - r->zr, Nf = tf > 0 ? maxf(s->kt * tf + ct * (dgf - r->vf), 0) : 0, Nr = tr > 0 ? maxf(s->kt * tr + ct * (dgr - r->vz), 0) : 0;
		// compression measured from the loaded rest position
		float n = r->th - slope, cn = cosf(n), sn = sinf(n), af = a * cn + hf_ * sn, ab = b * cn - hr_ * sn, up = n > 0 ? s->rr + hr_ * cn + b * sn : s->rf + hf_ * cn - a * sn, yf, yb; ends(r, n, &yf, &yb); float xf = r->zf - s->rf - yf + (r->wf + s->mu_f * G) / s->kt, xr = r->zr - s->rr - yb + (r->wr + s->mu_r * G) / s->kt, dxf = r->vf - (r->vy + af * r->om), dxr = r->vz - (r->vy - ab * r->om);
		float Sf = r->wf + r->kf * xf + r->cf * (dxf > 0 ? dxf : dxf * 1.25f), Sr = r->wr + r->kr * xr + r->cr * (dxr > 0 ? dxr : dxr * 1.25f), ef = xf - (s->trav_f - s->sag_f), er = xr - (s->trav_r - s->sag_r);
		if (ef > 0) { Sf += ef * 160000 + dxf * 420; r->bottom = maxf(r->bottom, dxf * .35f); } else if (Sf < 0) Sf = xf < -s->sag_f ? maxf(Sf, -900) : 0;
		if (er > 0) { Sr += er * 160000 + dxr * 420; r->bottom = maxf(r->bottom, dxr * .35f); } else if (Sr < 0) Sr = xr < -s->sag_r ? maxf(Sr, -900) : 0;
		float Fl = clampf(s->rider * G - r->krid * r->yr - r->crid * r->vr, s->rider_z < .3f ? 0 : -150, s->rider * G * 5);      // legs push, they hardly pull
		float acc = (Sf + Sr - Fl) / r->ms - G; r->vy += acc * h; r->om += ((Sf * af - Sr * ab) + r->fx * up * .94f - Fl * r->shift * 1.6f * cn - r->om * 26 + heave * clampf((r->balance * .85f - n - r->om * .10f) * 5, 0, 1)) / I * h; r->vr += (Fl / s->rider - G - acc) * h; r->y += r->vy * h; r->th += r->om * h; r->yr = clampf(r->yr + r->vr * h, -.42f, .20f);
		if (r->yr <= -.42f || r->yr >= .20f) r->vr *= .5f;
		r->vf += ((Nf - Sf) / s->mu_f - G) * h; r->vz += ((Nr - Sr) / s->mu_r - G) * h; r->zf += r->vf * h; r->zr += r->vz * h; sNf += Nf; sNr += Nr;
	}
	r->nf = sNf / SUB; r->nr = sNr / SUB; r->hit = r->nf + r->nr > 0 ? maxf(fabsf(r->nf - r->wf) / 4200, fabsf(r->nr - r->wr) / 4200) : 0; r->air = r->nf + r->nr < 5 ? r->air + dt : 0;
	// ---- along the road
	float crr = (CRR[r->surf_f] + CRR[r->surf_r]) * .5f * s->crr, drag = .5f * 1.2f * s->cda * r->v * fabsf(r->v) + (r->nf + r->nr) * crr * smooth(0, .4f, sp) * signf_(r->v), F = r->fx - drag - (r->nf * sf + r->nr * sr);
	if (sp < .35f && thr < .02f && r->air <= 0) { r->v = in->back > 0 ? toward(r->v, -.75f, dt * 1.5f) : toward(r->v, 0, dt * 2.5f); r->ax = 0; }
	else { float nv = r->v + F / tot * dt; if ((bf > 0 || br > 0) && nv * r->v < 0) nv = 0; r->ax += ((nv - r->v) / dt - r->ax) * minf(dt * 14, 1); r->v = nv; }
	if (r->v < 0) r->v = maxf(r->v, -3);
	// ---- across the road
	sp = fabsf(r->v); float Nn = (r->nf + r->nr) / (tot * G), cap = G * minf(muf, mur) * clampf(Nn, 0, 1.4f), tl = tanf(s->lock), ac = lerpf(s->a_hi, s->a_lo, clampf(sp / 20, 0, 1)) * (r->wh_t > 0 ? .5f : 1), at = want * minf(r->v * r->v * tl / s->base, ac);
	if (r->assist) { float m = cap * .88f * maxf(grip_left(r, cap), .35f); at = clampf(at, -m, m); }
	if (r->air > .05f) at = r->ay;
	float goal = clampf(atanf(at / G), -s->lean, s->lean), w = s->roll * lerpf(.75f, 1, smooth(1, 5, sp)); r->lean_v += (w * w * (goal - r->lean) - 2 * .88f * w * r->lean_v) * dt; r->lean += r->lean_v * dt;
	float need = G * tanf(r->lean), got = clampf(need, -cap, cap), ex = maxf(fabsf(need) - cap, 0); r->ay += (got - r->ay) * minf(dt * 20, 1);
	float turn = r->ay / maxf(sp, .6f) * (r->v >= 0 ? 1 : -1); if (sp < 1.2f) turn = lerpf(want * r->v * tl / s->base, turn, smooth(.5f, 1.2f, sp));
	r->path = wrap_pi(r->path + turn * dt);
	// rear steps out when it spins or locks while leaning
	float loose = clampf(fabsf(r->us_r) / 2.5f, 0, 1) * smooth(2, 6, sp), push = r->air <= 0 ? signf_(r->lean) * clampf(fabsf(need) / 4, 0, 1) * loose * 7.5f + signf_(r->lean) * ex * .55f + rough[(int)(r->odo * 2) & 4095] * loose * 1.6f : 0;
	r->beta_v += (push - r->beta * lerpf(34, 9, loose) - r->beta_v * lerpf(9, 4, loose)) * dt; r->beta += r->beta_v * dt; r->yaw = wrap_pi(r->path + r->beta);
	r->slide = maxf(ex / maxf(cap, 1), fabsf(r->us_r) / maxf(sp, 4)); if (fabsf(r->beta) > .1f) r->v -= signf_(r->v) * fabsf(sinf(r->beta)) * cap * .5f * dt;
	r->wash = maxf(r->wash + (ex / maxf(cap, 1) * 2.2f + (r->us_f < -.75f * sp && sp > 4 ? 1.2f : 0) - .8f) * dt, 0);
	if (!r->assist && (r->wash > .45f || fabsf(r->beta) > .95f)) fall(r, "slid out");
	// the bars: what the turn needs, plus the short counter-steer that starts it
	float dst = sp > 1 ? atanf(turn * s->base / maxf(sp, .6f)) : want * s->lock * .8f, cs = -clampf(r->lean_v * .055f, -.09f, .09f) * smooth(3, 9, sp) - r->beta * .75f; r->steer += (clampf(dst * lerpf(1, .8f, clampf(sp / 15, 0, 1)) + cs, -s->lock, s->lock) - r->steer) * minf(dt * 14, 1);
	// ---- move
	v3 d = heading(r->path); float cg = cosf(atanf(r->grade)); r->pos = mad(r->pos, d, r->v * cg * dt); r->odo += sp * dt; r->pos.y = (r->gf + r->gr) * .5f; collide(r, d);
	r->spin_f = fmodf(r->spin_f + (r->v + r->us_f) * dt / s->rf, TAU * 64); r->spin_r = fmodf(r->spin_r + (r->v + r->us_r) * dt / s->rr, TAU * 64);
	if (r->drain) r->soc = maxf(r->soc - (maxf(pull * maxf(r->v + r->us_r, .3f) / .82f, 0) + 12 - regen * sp * .4f) * dt / 3600 / s->wh, 0);
	nose = ride_nose(r); if (r->nf < 5 && r->nr > 15 && nose > .12f) { r->wh_t += dt; r->wh_d += sp * dt; r->wh_gap = 0; } else if (r->wh_t > 0 && (r->wh_gap += dt) > .12f) { r->wh_done = r->wh_t > .5f ? r->wh_d : 0; r->wh_t = r->wh_d = 0; }
	if (nose > 1.25f) fall(r, "looped out");
	if (nose < -1.0f) fall(r, "over the bars");
	r->safe_t += dt; if (r->safe_t > 1.5f && r->air <= 0 && r->paved > .3f && r->slide < .2f) { r->safe_t = 0; r->safe = r->pos; r->safe_yaw = r->path; }
}
// where the frame is drawn: origin on the ground plane of the unloaded model. On one wheel it swings about that wheel, not about the middle
xf ride_frame(const ride *r)
{
	const spec *s = r->s; float n = ride_nose(r), q = sinf(n), c = cosf(n), half = s->base * .5f, dx = n > 0 ? s->rr * q - half * (1 - c) : half * (1 - c) + s->rf * q; v3 f = heading(r->yaw);
	xf o = { m3m(m3m(m3y(r->yaw), m3z(r->lean)), m3x(r->th)), V3(r->pos.x + f.x * dx, r->y + s->cg * (r->th - n + q) - s->h * c, r->pos.z + f.z * dx) }; return o;
}
float ride_travel_f(const ride *r) { float f, b; ends(r, ride_nose(r), &f, &b); return r->zf - r->s->rf + (r->wf + r->s->mu_f * G) / r->s->kt - f; }
float ride_travel_r(const ride *r) { float f, b; ends(r, ride_nose(r), &f, &b); return r->zr - r->s->rr + (r->wr + r->s->mu_r * G) / r->s->kt - b; }
