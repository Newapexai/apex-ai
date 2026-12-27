#include "sky.h"
sky_state sky = { .hour = 17.2f, .kind = 1, .speed = 1, .changing = true }; const char *const WEATHER_NAME[WEATHERS] = { "Clear", "Scattered clouds", "Broken clouds", "Overcast", "Light rain", "Heavy rain", "Mist" };
static const float KIND[WEATHERS][4] = { { .12f, 0, 0, 2.5f }, { .38f, 0, 0, 3.5f }, { .60f, 0, .02f, 4.5f }, { .92f, 0, .06f, 4 }, { .95f, .35f, .10f, 4.5f }, { 1, 1, .16f, 7 }, { .70f, 0, .62f, .8f } };
static const s8 NEXT[WEATHERS][4] = { { 0, 1, 1, 6 }, { 0, 1, 2, 2 }, { 1, 2, 3, 3 }, { 2, 3, 4, 4 }, { 3, 3, 5, 2 }, { 4, 4, 3, 4 }, { 0, 1, 3, 1 } }; static rng R = { 77 };
v3 sun_vector(float h)
{
	const float dec = 23 * DEG, la = 47.03f * DEG; float ha = (h - 13.1f) * 15 * DEG, y = sinf(la) * sinf(dec) + cosf(la) * cosf(dec) * cosf(ha), ea = -cosf(dec) * sinf(ha), no = cosf(la) * sinf(dec) - sinf(la) * cosf(dec) * cosf(ha); return norm(V3(ea, y, -no));
}
// ---- the air: light scattered once, plus a little for the rest, by height and by angle from the sun
enum { AZ = 16, EL = 17, ENV = 64 }; static const float EL_Y[EL] = { -.12f, 0, .012f, .028f, .05f, .08f, .12f, .17f, .23f, .30f, .38f, .47f, .57f, .68f, .80f, .92f, 1 };
typedef struct { v3 ray, mie; } air; typedef struct { job j; sky_state in; air a[EL][AZ + 1]; v3 sun; v3 sun_rgb, amb; float cover; float env[ENV * ENV][3]; u8 px[ENV * ENV * 4 * 2]; float env_max; float sh[3][4]; v3 fog_far, fog_sun, mean; bool fresh; } work; static work W; static air shown[EL][AZ + 1]; static v3 shown_sun; static tex env_t[3]; static int env_i; static u32 dome_i; static int dome_n; static bool have;
static const float RE = 6371e3f, RA = 6431e3f; static const v3 BR = { 5.8e-6f, 13.5e-6f, 33.1e-6f }, BO = { .65e-6f, 1.88e-6f, .085e-6f }; static const float BM = 4e-6f;
static v3 exp3(v3 a) { return V3(expf(a.x), expf(a.y), expf(a.z)); }
// heights are kept as "metres above the ground" so that single precision is enough: r - RE = (2 RE h + h h) / (r + RE)
static float up_of(float h0, float c, float t) { float q = 2 * (RE + h0) * c * t + t * t; return h0 + q / (sqrtf((RE + h0) * (RE + h0) + q) + RE + h0); }
static float leave(float h0, float c) { float r = RE + h0, b = r * c, k = (h0 - (RA - RE)) * (r + RA); return -b + sqrtf(maxf(b * b - k, 0)); }
static v3 dens(float h) { return V3(expf(-h / 8000), expf(-h / 1300), maxf(0, 1 - fabsf(h - 25000) / 15000)); }
static void atmosphere(v3 d, v3 sun, float haze, air *o)
{
	const float H0 = 150; d.y = maxf(d.y, .004f); d = norm(d); float t = leave(H0, d.y), prev = 0; v3 sr = { 0, 0, 0 }, sm = sr, acc = sr;
	for (int i = 0; i < 14; i++) {
		float k = (i + 1) / 14.0f, e = t * k * k, s = e - prev, m = prev + s * .5f; prev = e; float h = up_of(H0, d.y, m); v3 q = mul(dens(h), s); acc = add(acc, q);
		float r = RE + h, cs = clampf(((RE + H0) * sun.y + m * dot(d, sun)) / r, -1, 1), sh = smooth(-.02f, .02f, cs + sqrtf(maxf(0, (2 * RE * h + h * h) / (r * r)))); if (sh <= 0) continue;
		float ts = leave(h, cs) / 5; v3 l = acc; for (int u = 0; u < 5; u++) l = add(l, mul(dens(maxf(up_of(h, cs, ts * (u + .5f)), 0)), ts));
		v3 tr = exp3(V3(-(BR.x * l.x + BM * haze * 1.1f * l.y + BO.x * l.z), -(BR.y * l.x + BM * haze * 1.1f * l.y + BO.y * l.z), -(BR.z * l.x + BM * haze * 1.1f * l.y + BO.z * l.z))); sr = add(sr, mul(tr, q.x * sh)); sm = add(sm, mul(tr, q.y * sh));
	}
	float mu = dot(d, sun), pr = .0596831f * (1 + mu * mu), k = 20 * lerpf(1, 14, smooth(0, -.10f, sun.y)), tw = smooth(-.20f, -.10f, sun.y); tw *= tw * (1 - smooth(-.04f, .05f, sun.y)); v3 blue = mul(lerp3(V3(.085f, .080f, .100f), V3(.028f, .052f, .115f), smooth(0, .45f, d.y)), (.8f + .35f * mu) * tw);
	o->ray = add(add(mul(mulv(sr, BR), (pr + .035f) * k), mul(sm, BM * haze * .03f * k)), add(blue, V3(.0008f, .0010f, .0018f))); o->mie = mul(sm, BM * haze * k * (.017921f / .02685f));
}
static float phase(float mu) { float g = 1.6084f - 1.56f * mu; return (1 + mu * mu) * .02685f / (g * sqrtf(g)); }
static v3 look_up(const work *w, v3 d, float saz, float sde)
{
	float y = maxf(d.y, 0), e = 1; int i = 1; while (i < EL - 2 && EL_Y[i + 1] < y) i++; e = clampf((y - EL_Y[i]) / (EL_Y[i + 1] - EL_Y[i]), 0, 1); float l = sqrtf(d.x * d.x + d.z * d.z) + 1e-6f, c = clampf((d.x * saz + d.z * sde) / l, -1, 1), a = acosf(c) / PI * AZ; int j = mini((int)a, AZ - 1); float f = a - j; const air *p = &w->a[i][j], *q = &w->a[i + 1][j];
	v3 r = lerp3(lerp3(p[0].ray, p[1].ray, f), lerp3(q[0].ray, q[1].ray, f), e), m = lerp3(lerp3(p[0].mie, p[1].mie, f), lerp3(q[0].mie, q[1].mie, f), e); return add(r, mul(m, phase(dot(d, w->sun))));
}
static v3 town(v3 d, float night, float haze) { return mul(V3(.0125f, .0082f, .0050f), expf(-maxf(d.y, 0) * 7) * (.55f + .45f * d.x) * night * haze * 2); }
static v3 radiance(const work *w, v3 d, float saz, float sde, bool clouds)
{
	const sky_state *s = &w->in; float haze = 1 + 3 * s->fog + .6f * s->cloud; v3 c = add(look_up(w, d, saz, sde), town(d, s->night, haze));
	if (clouds) {
		float n = vnoise2(d.x / (maxf(d.y, 0) + .15f) * 2.2f + 9, d.z / (maxf(d.y, 0) + .15f) * 2.2f + 5), a = clampf(s->cloud * 1.18f - .10f + (n - .5f) * .8f * (1 - s->cloud), 0, 1) * (1 - expf(-maxf(d.y, .0f) * 9)), mu = maxf(dot(d, w->sun), 0), lit = lerpf(.62f, .05f, s->cloud * s->cloud);
		v3 cc = add(mul(w->sun_rgb, lit * (.55f + (.25f + .75f * mu * mu * mu) * .9f) * .62f), mul(w->amb, lerpf(.85f, .72f, s->cloud))); c = lerp3(c, cc, a * exp2f(-.105f / maxf(d.y, .015f)));
	}
	if (d.y < 0) { float sy = w->sun.y; c = lerp3(c, mul(V3(.055f, .060f, .040f), (.1f * smooth(-.12f, 0, sy) + .012f + 1.2f * maxf(sy, 0) * (1 - .8f * s->cloud * s->cloud) + .25f * maxf(sy, 0) * s->cloud) * 1.4f), smooth(0, -.08f, d.y)); }
	return c;
}
static void light_of(sky_state *s)      // sun or moon, as the PC version sets it
{
	v3 d = s->sun = sun_vector(s->hour); s->night = 1 - smooth(-.09f, .03f, d.y); float el = 93.885f - acosf(clampf(d.y, -1, 1)) / DEG, am = 1 / maxf(d.y + .15f * powf(maxf(el, .1f), -1.253f), .02f), ex = expf(-.055f * am * (1 + s->fog * 2)); v3 tr = mul(exp3(V3(-.055f * am, -.125f * am, -.285f * am)), ex); float up = smooth(-.01f, .05f, d.y), block = 1 - .985f * smooth(.55f, .92f, s->cloud); s->moon = norm(V3(-.35f, .62f, .45f));
	if (d.y > -.01f) { float awb = smooth(4, 14, am), g = tr.y / maxf(tr.x, .001f), b = tr.z / maxf(tr.x, .001f); g = lerpf(g, powf(g, .65f) * .88f + .12f, awb); b = lerpf(b, powf(b, .65f) * .88f + .12f, awb); s->light = d; s->light_rgb = mul(V3(1, powf((g + .055f) / 1.055f, 2.4f), powf((b + .055f) / 1.055f, 2.4f)), 3.4f * tr.x * up * block); }
	else { s->light = s->moon; s->light_rgb = mul(V3(.342f, .507f, 1), .018f * s->night * (1 - .9f * s->cloud)); }
	s->fog_k = (.00016f + .0009f * s->rain + .012f * s->fog * s->fog + .00012f * s->cloud) * 1.4427f;
}
static v3 cloud_amb(const sky_state *s) { v3 a = mul(lerp3(V3(.30f, .37f, .48f), V3(.42f, .42f, .42f), s->cloud), smooth(-.16f, .25f, s->sun.y)); return add(a, mul(V3(.0040f, .0032f, .0032f), .4f + .8f * s->cloud)); }
static v3 sun_rgb(const sky_state *s) { float am, el = 93.885f - acosf(clampf(s->sun.y, -1, 1)) / DEG; am = 1 / maxf(s->sun.y + .15f * powf(maxf(el, .1f), -1.253f), .02f); return mul(exp3(V3(-.055f * am, -.125f * am, -.285f * am)), expf(-.055f * am * (1 + s->fog * 2)) * 3.2f * smooth(-.01f, .05f, s->sun.y)); }
static void run(job *j)
{
	work *w = (work *)j; const sky_state *s = &w->in; float haze = 1 + 3 * s->fog + .6f * s->cloud; w->sun = s->sun; w->sun_rgb = sun_rgb(s); w->amb = cloud_amb(s); float l = sqrtf(w->sun.x * w->sun.x + w->sun.z * w->sun.z) + 1e-6f, sx = w->sun.x / l, sz = w->sun.z / l;
	for (int i = 1; i < EL; i++) for (int a = 0; a <= AZ; a++) { float y = EL_Y[i], h = sqrtf(maxf(1 - y * y, 0)), t = PI * a / AZ, c = cosf(t), q = sinf(t); atmosphere(V3(h * (sx * c - sz * q), y, h * (sz * c + sx * q)), w->sun, haze, &w->a[i][a]); }
	memcpy(w->a[0], w->a[1], sizeof w->a[0]);
	// the reflection picture, a ball seen from above, and the light it sheds
	float mx = 1e-4f; for (int y = 0; y < ENV; y++) for (int x = 0; x < ENV; x++) { float u = (x + .5f) / ENV - .5f, v = (y + .5f) / ENV - .5f, r = u * u + v * v; if (r > .249f) { float k = sqrtf(.249f / r); u *= k; v *= k; r = .249f; } float dy = 1 - 8 * r, m = sqrtf(8 * (1 + dy)); v3 c = radiance(w, norm(V3(u * m, dy, v * m)), sx, sz, true); float *o = w->env[y * ENV + x]; o[0] = c.x; o[1] = c.y; o[2] = c.z; mx = maxf(mx, maxf(c.x, maxf(c.y, c.z))); }
	double av = 0; for (int i = 0; i < ENV * ENV; i++) av += w->env[i][0] + w->env[i][1] + w->env[i][2]; mx = minf(mx, (float)(av / (ENV * ENV * 3)) * 6); w->env_max = mx;
	static float t[2][ENV * ENV][3]; memcpy(t[0], w->env, sizeof t[0]); u8 *o = w->px; int n = ENV; for (int lv = 0; lv < 5; lv++) { for (int i = 0; i < n * n; i++, o += 4) { for (int c = 0; c < 3; c++) o[c] = (u8)(sqrtf(clampf(t[0][i][c] / mx, 0, 1)) * 255 + .5f); o[3] = 255; } int h = n / 2; for (int y = 0; y < h; y++) for (int x = 0; x < h; x++) for (int c = 0; c < 3; c++) t[1][y * h + x][c] = (t[0][y * 2 * n + x * 2][c] + t[0][y * 2 * n + x * 2 + 1][c] + t[0][y * 2 * n + n + x * 2][c] + t[0][y * 2 * n + n + x * 2 + 1][c]) * .25f; memcpy(t[0], t[1], (size_t)(h * h) * 12); n = h; }
	float A[3] = { 0 }, V[3][3] = { { 0 } }; const int N = 400; for (int i = 0; i < N; i++) { float y = 1 - (2 * i + 1.0f) / N, h = sqrtf(1 - y * y), a = i * 2.3999632f; v3 d = V3(h * cosf(a), y, h * sinf(a)), c = radiance(w, d, sx, sz, true); const float *q = &c.x, *e = &d.x; for (int k = 0; k < 3; k++) { A[k] += q[k]; for (int m = 0; m < 3; m++) V[k][m] += q[k] * e[m]; } }
	for (int k = 0; k < 3; k++) { for (int m = 0; m < 3; m++) w->sh[k][m] = V[k][m] * (3.0f / N) * (2 / 3.0f); w->sh[k][3] = A[k] / N; }
	v3 fa = { 0, 0, 0 }, fs = fa, me = fa; for (int i = 0; i < 24; i++) { float a = TAU * i / 24, y = .03f + .05f * (i % 3); v3 d = norm(V3(cosf(a), y, sinf(a))), c = radiance(w, d, sx, sz, true); float t2 = (d.x * sx + d.z * sz) * .5f + .5f, k = t2 * t2 * t2; fs = add(fs, V3(c.x * k, c.y * k, c.z * k)); fa = add(fa, V3(c.x * (1 - t2), c.y * (1 - t2), c.z * (1 - t2))); me = add(me, c); }
	fs = mul(fs, 1 / (24 * .3125f)); fa = mul(fa, 1 / 12.0f); float day = smooth(-.1f, .3f, s->sun.y), fe = .004f + .016f * (1 - s->night) + .85f * day; v3 fl = mul(lerp3(V3(.318f, .420f, .571f), V3(.342f, .367f, .393f), s->cloud), fe); w->fog_far = lerp3(fl, fa, .85f); w->fog_sun = add(lerp3(fl, fs, .85f), mul(w->sun_rgb, .02f * (1 - s->cloud))); w->mean = mul(me, 1 / 24.0f); w->fresh = true;
}
static void take(void)
{
	if (!W.fresh) return; W.fresh = false; memcpy(shown, W.a, sizeof shown); shown_sun = W.sun; memcpy(sky.sh, W.sh, sizeof sky.sh); sky.env_k = W.env_max; sky.fog_far = W.fog_far; sky.fog_sun = W.fog_sun; sky.sky_mean = W.mean; env_i = (env_i + 1) % 3; const u8 *p = W.px; int n = ENV; for (int l = 0; l < 5; l++) { tex_put(env_t[env_i], l, 0, n, p); p += n * n * 4; n /= 2; } tex_wrote(env_t[env_i]); TX.env = env_t[env_i]; have = true;
}
void sky_open(void)
{
	W.j.run = run; for (int i = 0; i < 3; i++) env_t[i] = tex_new(FMT_RGBA8, ENV, ENV, 5, TX_CLAMP, 0);
	u16 ix[EL * AZ * 2 * 6]; int n = 0, w = 2 * AZ + 1; for (int i = 0; i < EL - 1; i++) for (int a = 0; a < 2 * AZ; a++) { u16 b = (u16)(i * w + a), t[6] = { b, (u16)(b + 1), (u16)(b + w), (u16)(b + 1), (u16)(b + w + 1), (u16)(b + w) }; memcpy(ix + n, t, 12); n += 6; } void *g = gpu_alloc((u32)n * 2); gpu_copy(g, ix, (u32)n * 2); gpu_wrote(g, (u32)n * 2); dome_i = gpu_addr(g); dome_n = n;
}
void sky_now(void) { job_wait(&W.j); light_of(&sky); W.in = sky; run(&W.j); take(); }
void sky_jump(int k) { sky.kind = k; const float *q = KIND[k]; sky.cloud = q[0]; sky.rain = q[1]; sky.fog = q[2]; sky.wind = q[3]; sky.wet = q[1] > 0; sky.pud = clampf(q[1] * 1.4f, 0, 1); sky.left = rndr(&R, 150, 330); sky_now(); sky.expo = 0; }
void sky_kind(int k) { sky.kind = k; sky.left = rndr(&R, 200, 360); }
static void expose(float dt, v3 eye)
{
	// what the camera would meter: some sky, and ground in sun and shade
	float c[4]; cover_at(eye.x, eye.z, c); float sh = 1 - .8f * smooth(.3f, .9f, c[0]), s = (sky.light_rgb.x * .3f + sky.light_rgb.y * .6f + sky.light_rgb.z * .1f) * maxf(sky.light.y * .75f + .15f, .05f) * .62f * sh, a = maxf(sky.sh[1][3] + sky.sh[1][1] * .8f, 0) * (.55f + .45f * sh), g = .17f * (s + a), k = sky.sky_mean.x * .3f + sky.sky_mean.y * .6f + sky.sky_mean.z * .1f, lum = g * .62f + k * .38f * (.45f + .55f * sh) + sky.night * .010f;
	float want = lerpf(.218f * (1 + .40f * smooth(.55f, 1, sky.cloud)), .058f, sky.night) / clampf(lum, .05625f, .775f); sky.expo = sky.expo <= 0 ? want : sky.expo * powf(want / sky.expo, minf(dt * 1.6f, 1));
}
void sky_tick(float dt, bool run_, v3 eye)
{
	static const float SP[4] = { 0, 20, 60, 1 }; static float t; sky.phase = fposmod(sky.phase + dt, 40000); sky.strike = 0;
	if (run_) {
		sky.hour = fposmod(sky.hour + dt * SP[sky.speed] / 3600 * (sky.night > .95f && (sky.speed == 1 || sky.speed == 2) ? 2.2f : 1), 24); sky.left -= dt; if (sky.changing && sky.left <= 0) sky_kind(NEXT[sky.kind][rnd_u(&R) & 3]);
		const float *q = KIND[sky.kind]; float r = dt / 45; sky.cloud = toward(sky.cloud, q[0], r); sky.fog = toward(sky.fog, q[2], r * .6f); sky.wind = toward(sky.wind, q[3], r * 5); sky.rain = toward(sky.rain, sky.cloud > .8f ? q[1] : 0, r * 1.3f);
		float dry = (.0016f + .0050f * maxf(sky.sun.y, 0) * (1 - sky.cloud)) * 2.2f; sky.wet = clampf(sky.wet + (sky.rain > .02f ? sky.rain * .06f : -dry) * dt, 0, 1); sky.pud = clampf(sky.pud + (sky.rain > .02f ? sky.rain * .022f : -dry * .6f) * dt, 0, 1);
		sky.flash = maxf(sky.flash - dt * 6, 0); if (sky.rain > .7f && rnd(&R) < dt / 28) { sky.flash = 1; sky.strike = rndr(&R, 900, 4500); }
	}
	light_of(&sky); if (!have) sky_now(); t += dt;
	if (job_state(&W.j) == J_DONE) { W.j.state = J_IDLE; take(); }
	if (job_state(&W.j) == J_IDLE && t > .4f) { t = 0; W.in = sky; job_put(&W.j); }
	expose(dt, eye);
}
void sky_draw(const view *v)
{
	(void)v; float ve[EL * (2 * AZ + 1)][12]; float l = sqrtf(shown_sun.x * shown_sun.x + shown_sun.z * shown_sun.z) + 1e-6f, sx = shown_sun.x / l, sz = shown_sun.z / l; int n = 0;
	for (int i = 0; i < EL; i++) for (int a = 0; a <= 2 * AZ; a++) { float y = EL_Y[i], h = sqrtf(maxf(1 - y * y, 0)), t = PI * (a - AZ) / AZ, c = cosf(t), q = sinf(t); const air *p = &shown[i][a < AZ ? AZ - a : a - AZ]; float o[12] = { h * (sx * c - sz * q), y, h * (sz * c + sx * q), 0, p->mie.x, p->mie.y, p->mie.z, 0, p->ray.x, p->ray.y, p->ray.z, 0 }; memcpy(ve[n++], o, 48); }
	u32 a = dyn_put(ve, sizeof ve); if (!a) return; v3 sr = sun_rgb(&sky), am = mul(cloud_amb(&sky), 1.0f), s = sky.sun; float haze = 1 + 3 * sky.fog + .6f * sky.cloud, th = .90f - 1.08f * sky.cloud, clear = 1 - smooth(.4f, .9f, sky.cloud), sl = maxf(s.y, .12f), fl = sky.flash;
	float Q[7][4] = { { th, minf(1 + .6f * sky.rain + .4f * smooth(.7f, 1, sky.cloud), 1.6f), s.x / sl * .010f, s.z / sl * .010f }, { s.x, s.y, s.z, 19 * (1 - smooth(.6f, .95f, sky.cloud)) }, { sr.x, sr.y, sr.z, 0 }, { am.x, am.y, am.z, sky.cloud }, { fractf(sky.phase * .00022f), fractf(sky.phase * .00013f), sky.night * clear * .05f, fl * .5f }, { sky.moon.x, sky.moon.y, sky.moon.z, 0 }, { .0125f * sky.night * haze * 2, .0082f * sky.night * haze * 2, .0050f * sky.night * haze * 2, 0 } };
	gfx_state(ST_ZTEST); gfx_use(S_SKY); gfx_bind(1, TX.cloud); gfx_bind(2, TX.grain); gfx_ps(PS_Q, Q, 7); gfx_stream(0, a, sizeof ve); gfx_draw_idx(dome_i, dome_n);
}
