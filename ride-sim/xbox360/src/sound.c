// Mixes the machine, tyres, wind and surroundings from loops by what the physics is doing. Port of sound.gd with its own small mixer.
#include <stdio.h>
#include "game.h"
enum { MARKS = 16 }; typedef struct { job j; char name[25]; int rate, ch, n; const u8 *d; bool marked; int pr[MARKS][2], ix[MARKS][2]; } snd; static snd *S_; static int ns; enum { B_MOTOR, B_TYRES, B_WIND, B_WORLD, B_MAIN, BUSES };
enum { L_M0, L_M1, L_M2, L_INV, L_CHAIN, L_ASPH, L_ROUGH, L_GRAV, L_DIRT, L_GRASS, L_PAV, L_WET, L_KNOBS, L_SKID, L_BRAKE, L_WLOW, L_WMID, L_WHIGH, L_HELMET, L_LEAVES, L_CITY, L_RLIGHT, L_RHEAVY, LOOPS, SHOTS = 8, BIRDS = 7, CRICKS = 5, V_SHOT = LOOPS, V_BIRD = V_SHOT + SHOTS, V_CRICK = V_BIRD + BIRDS, VOICES = V_CRICK + CRICKS };
static const char *const LN[LOOPS] = { "", "", "", "inverter", "chain", "tyre_asphalt", "tyre_rough", "tyre_gravel", "tyre_dirt", "tyre_grass", "tyre_paving", "tyre_wet", "knobs", "skid", "brake", "wind_low", "wind_mid", "wind_high", "rain_helmet", "leaves", "city", "rain_light", "rain_heavy" };
static const u8 LB_[LOOPS] = { 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3 };
typedef struct { const snd *s; int bus; bool loop; float vol, pan, pitch; u32 start; float at; } order; static order want[VOICES]; static float bus_to[BUSES]; static volatile bool playing[VOICES]; static pthread_mutex_t mx = PTHREAD_MUTEX_INITIALIZER;      // what the game asks for; copied by the mixer
// ---- the mixer, on its own thread
static const s16 STEP[89] = { 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767 }; static const s8 TURN[8] = { -1, -1, -1, -1, 2, 4, 6, 8 };
typedef struct { const snd *s; u32 start; int at; bool on, loop, ending; int left; float frac, step, gl, gr; int pr[2], ix[2]; float h[2][4]; } voice; static voice Vo[VOICES];
static inline void feed(voice *v)      // the next sample of each channel
{
	const snd *s = v->s; if (v->at >= s->n) { if (v->loop) { v->at = 0; v->pr[0] = v->pr[1] = v->ix[0] = v->ix[1] = 0; } else { for (int c = 0; c < s->ch; c++) { float *h = v->h[c]; h[0] = h[1]; h[1] = h[2]; h[2] = h[3]; h[3] = 0; } if (++v->left > 4) v->on = false; return; } }
	for (int c = 0; c < s->ch; c++) {
		int b = s->d[c * (s->n >> 1) + (v->at >> 1)], q = v->at & 1 ? b >> 4 : b & 15, st = STEP[v->ix[c]], d = st >> 3; if (q & 4) d += st; if (q & 2) d += st >> 1; if (q & 1) d += st >> 2; int p = v->pr[c] + (q & 8 ? -d : d); p = p > 32767 ? 32767 : p < -32768 ? -32768 : p; v->pr[c] = p; int x = v->ix[c] + TURN[q & 7]; v->ix[c] = x < 0 ? 0 : x > 88 ? 88 : x; float *h = v->h[c]; h[0] = h[1]; h[1] = h[2]; h[2] = h[3]; h[3] = (float)p * (1 / 32768.0f);
	}
	v->at++;
}
// A sound can only be unpacked from its beginning. So that a loop can start further in without the mixer unpacking seconds of it at once, a worker goes
// through every sound after the start and notes the state at 16 places. Until then a loop starts at its beginning.
static void mark(job *j)
{
	snd *s = (snd *)j; voice v = { .s = s, .on = true }; for (int k = 0; k < MARKS; k++) { memcpy(s->pr[k], v.pr, sizeof v.pr); memcpy(s->ix[k], v.ix, sizeof v.ix); int to = (int)((s64)s->n * (k + 1) / MARKS); if (k < MARKS - 1) while (v.at < to) feed(&v); } __atomic_store_n(&s->marked, true, __ATOMIC_RELEASE);
}
static void start_at(voice *v, float at)
{
	const snd *s = v->s; int k = clampi((int)(at * MARKS), 0, MARKS - 1); if (k && __atomic_load_n(&s->marked, __ATOMIC_ACQUIRE)) { v->at = (int)((s64)s->n * k / MARKS); memcpy(v->pr, s->pr[k], sizeof v->pr); memcpy(v->ix, s->ix[k], sizeof v->ix); } for (int i = 0; i < 3 && v->on; i++) feed(v);
}
static void one_voice(voice *v, const order *o, float *L, float *R, int n)
{
	float pn = clampf(o->pan, -1, 1), a = o->vol * sqrtf(.5f * (1 - .8f * pn)) * 1.41421f, b = o->vol * sqrtf(.5f * (1 + .8f * pn)) * 1.41421f, da = (a - v->gl) / n, db = (b - v->gr) / n, st = clampf(o->pitch, .04f, 4) * v->s->rate / 48000.0f, ds = (st - v->step) / n; float ga = v->gl, gb = v->gr, f = v->frac, s = v->step; bool two = v->s->ch == 2;
	for (int i = 0; i < n; i++) {
		s += ds; f += s; while (f >= 1) { f -= 1; feed(v); if (!v->on) { v->gl = v->gr = 0; return; } } ga += da; gb += db; const float *h = v->h[0]; float c1 = .5f * (h[2] - h[0]), c2 = h[0] - 2.5f * h[1] + 2 * h[2] - .5f * h[3], c3 = .5f * (h[3] - h[0]) + 1.5f * (h[1] - h[2]), x = ((c3 * f + c2) * f + c1) * f + h[1], y = x;
		if (two) { h = v->h[1]; c1 = .5f * (h[2] - h[0]); c2 = h[0] - 2.5f * h[1] + 2 * h[2] - .5f * h[3]; c3 = .5f * (h[3] - h[0]) + 1.5f * (h[1] - h[2]); y = ((c3 * f + c2) * f + c1) * f + h[1]; } L[i] += x * ga; R[i] += y * gb;
	}
	v->gl = a; v->gr = b; v->step = st; v->frac = f;
}
typedef struct { float b0, b1, a1, a2, z[2][2]; } lowpass; static void lp_set(lowpass *p, float hz) { float w = TAU * hz / 48000, c = cosf(w), al = sinf(w) * .70711f, a0 = 1 + al; p->b1 = (1 - c) / a0; p->b0 = p->b1 * .5f; p->a1 = -2 * c / a0; p->a2 = (1 - al) / a0; }
static void lp_run(lowpass *p, float *x, float *z, int n) { float a = z[0], b = z[1]; for (int i = 0; i < n; i++) { float in = x[i], o = p->b0 * in + a; a = p->b1 * in - p->a1 * o + b; b = p->b0 * in - p->a2 * o; x[i] = o; } z[0] = a; z[1] = b; if (fabsf(z[0]) < 1e-15f) z[0] = z[1] = 0; }
static void mix(float *OL, float *OR, int n)
{
	enum { N = 256 }; static order o[VOICES]; static float bt[BUSES], bn[BUSES], late[2][N], gain = 1, bl[BUSES][2][N]; static lowpass lm, lw; static bool ready; if (!ready) { ready = true; lp_set(&lm, 11000); lp_set(&lw, 9000); }
	pthread_mutex_lock(&mx); memcpy(o, want, sizeof o); memcpy(bt, bus_to, sizeof bt); pthread_mutex_unlock(&mx); memset(bl, 0, sizeof bl);
	for (int i = 0; i < VOICES; i++) {
		voice *v = &Vo[i]; const order *q = &o[i]; if (q->start != v->start || q->s != v->s) { if (v->on && v->gl + v->gr > .002f) { order f = *q; f.vol = 0; one_voice(v, &f, bl[q->bus][0], bl[q->bus][1], n); } *v = (voice){ .s = q->s, .start = q->start, .loop = q->loop, .on = q->s != NULL }; if (v->on) { v->step = q->pitch * v->s->rate / 48000.0f; start_at(v, q->at); if (i >= V_SHOT && !q->at) { float pn = q->pan; v->gl = q->vol * sqrtf(.5f * (1 - .8f * pn)) * 1.41421f; v->gr = q->vol * sqrtf(.5f * (1 + .8f * pn)) * 1.41421f; } } }
		if (v->on && (q->vol > .0008f || v->gl > 1e-5f || v->gr > 1e-5f || !v->loop)) one_voice(v, q, bl[q->bus][0], bl[q->bus][1], n); playing[i] = v->on;
	}
	lp_run(&lm, bl[B_MOTOR][0], lm.z[0], n); lp_run(&lm, bl[B_MOTOR][1], lm.z[1], n); lp_run(&lw, bl[B_WIND][0], lw.z[0], n); lp_run(&lw, bl[B_WIND][1], lw.z[1], n);
	float m[2][N], top = 0; for (int c = 0; c < 2; c++) for (int i = 0; i < n; i++) { float k = (i + 1.0f) / n, x = 0; for (int b = 0; b < B_MAIN; b++) x += bl[b][c][i] * (bn[b] + (bt[b] - bn[b]) * k); x = (x + bl[B_MAIN][c][i]) * (bn[B_MAIN] + (bt[B_MAIN] - bn[B_MAIN]) * k); m[c][i] = x; float a = fabsf(x); if (a > top) top = a; } memcpy(bn, bt, sizeof bn);
	// never past full scale: the piece already waiting is turned down before the loud one arrives
	static float need; float w = top > .9f ? .9f / top : 1, g = minf(minf(w, need > 0 ? need : 1), gain + .012f); for (int i = 0; i < n; i++) { float k = gain + (g - gain) * (i + 1.0f) / n; OL[i] = clampf(late[0][i] * k, -1, 1); OR[i] = clampf(late[1][i] * k, -1, 1); } gain = g; need = w; memcpy(late, m, sizeof late);
}
// ---- the game's side
static order now[VOICES]; static float vol[LOOPS]; static const snd *knock[5], *rattle[3], *thunder[3], *cricket[3], *bird[6][3], *bell, *crash_, *click_, *menu_, *motor[MACHINES][3]; static v3 where[VOICES]; static float unit_[VOICES], reach_[VOICES], base_[VOICES]; static rng R = { 99 }; static float hit, bump, cool, bird_t = 1, gain_, storm[4][2], surf[SURFACES]; static int last_h = -1, kind;
static const snd *get(const char *n) { for (int i = 0; i < ns; i++) if (!strcmp(S_[i].name, n)) return &S_[i]; die("no sound %s", n); }
static const snd *getn(const char *f, int i) { char b[32]; snprintf(b, sizeof b, "%s_%d", f, i); return get(b); }
void sound_open(void)
{
	u8 *d = load_all("sounds.pak", NULL); ns = (int)rd32(d); if (ns > 200) die("sounds.pak is damaged"); S_ = big_alloc((size_t)ns * sizeof(snd)); for (int i = 0; i < ns; i++) { const u8 *q = d + 4 + i * 40; memcpy(S_[i].name, q, 24); S_[i].name[24] = 0; S_[i].rate = (int)rd32(q + 24); S_[i].ch = (int)rd32(q + 28); S_[i].n = (int)rd32(q + 32); S_[i].d = d + rd32(q + 36); S_[i].marked = false; S_[i].j.run = mark; job_put(&S_[i].j); }
	for (int i = 3; i < LOOPS; i++) now[i] = (order){ get(LN[i]), LB_[i], true, 0, 0, 1, 1, rnd(&R) }; for (int m = 0; m < MACHINES; m++) { char b[24]; snprintf(b, sizeof b, "motor_%s", SPEC[m].id); for (int i = 0; i < 3; i++) motor[m][i] = getn(b, i); }
	for (int i = 0; i < 5; i++) knock[i] = getn("knock", i); static const char *const BN[6] = { "bird_sparrow", "bird_tit", "bird_dove", "bird_blackbird", "bird_swift", "bird_nightingale" }; for (int i = 0; i < 3; i++) { rattle[i] = getn("rattle", i); thunder[i] = getn("thunder", i); cricket[i] = getn("cricket", i); for (int k = 0; k < 6; k++) bird[k][i] = getn(BN[k], i); }
	bell = get("bell"); crash_ = get("crash"); click_ = get("click"); menu_ = get("ui"); for (int i = V_CRICK; i < VOICES; i++) where[i] = V3(1e6f, 0, 0); kind = -1; sound_machine(cfg.machine); audio_start(mix);
}
void sound_machine(int k) { if (k == kind) return; kind = k; for (int i = 0; i < 3; i++) now[L_M0 + i] = (order){ motor[k][i], B_MOTOR, true, 0, 0, 1, now[L_M0 + i].start + 1, rnd(&R) }; }
static void one(const snd *s, float v, int bus, float pitch) { for (int i = V_SHOT; i < V_BIRD; i++) if (!playing[i] && now[i].start == Vo[i].start) { now[i] = (order){ s, bus, false, v, 0, pitch, now[i].start + 1, 0 }; return; } }
static void put3(int i, const snd *s, bool loop, v3 at, float v, float pitch, float unit, float reach, float from) { now[i] = (order){ s, B_WORLD, loop, 0, 0, pitch, now[i].start + 1, from }; where[i] = at; base_[i] = v; unit_[i] = unit; reach_[i] = reach; }
void sound_click(int k) { one(k == SND_CLICK ? click_ : menu_, k == SND_CLICK ? .35f : .18f, B_MAIN, 1); }
void sound_note(const ride *r) { hit = maxf(hit, r->hit + r->bottom * 1.2f); bump = maxf(bump, fabsf(r->vf - r->vy) + fabsf(r->vz - r->vy)); if (r->crash > 0 && r->crash < .012f) one(crash_, 1, B_TYRES, 1); }
static void set(int i, float v, float pitch, float k, float dt) { vol[i] = lerpf(vol[i], v, minf(dt * k, 1)); now[i].vol = vol[i]; now[i].pitch = pitch; }
static float db(float d) { return powf(10, d / 20); }
void sound_tick(const ride *r, const controls *in, float dt, int near_)
{
	bool run = game_state == ST_RIDE; dt = minf(dt, .1f); gain_ = toward(gain_, run, dt * 2); float g = gain_, sp = fabsf(r->v), gnd = r->air < .03f && r->crash <= 0, B[BUSES] = { cfg.v_motor, cfg.v_tyres, cfg.v_wind, cfg.v_world * (game_state == ST_PAUSE ? .45f : 1), cfg.vol };
	// motor
	static const float REF[2][3] = { { 60, 150, 290 }, { 55, 130, 270 } }; const float *rf = REF[kind != SURRON]; float fe = fabsf(r->v + r->us_r) / (TAU * r->s->rr) * r->s->gear * r->s->poles, ld = clampf(r->fdrive / r->s->force, 0, 1), rg = r->fdrive <= 0 && sp > 1.5f ? .30f : 0, a = smooth(2, 26, fe) * (.10f + .90f * maxf(powf(ld, .65f), rg)) * lerpf(.75f, 1.15f, clampf(fe / 300, 0, 1)) * (kind == SURRON ? 1.05f : .86f) * g * (r->crash <= 0), lf = logf(maxf(fe, 1)), l0 = logf(rf[0]), l1 = logf(rf[1]), l2 = logf(rf[2]), w[3] = { 0, 0, 0 };
	if (lf <= l0) w[0] = 1; else if (lf < l1) { float q = (lf - l0) / (l1 - l0) * PI / 2; w[0] = cosf(q); w[1] = sinf(q); } else if (lf < l2) { float q = (lf - l1) / (l2 - l1) * PI / 2; w[1] = cosf(q); w[2] = sinf(q); } else w[2] = 1;
	for (int i = 0; i < 3; i++) set(L_M0 + i, a * w[i], fe / rf[i], 18, dt); set(L_INV, (.05f + .22f * ld) * g * smooth(.02f, .4f, r->fdrive / 60), 1, 12, dt); set(L_CHAIN, kind == SURRON ? .30f * clampf(sp / 16, 0, 1) * (.6f + .4f * ld) * g : 0, clampf(sp / 9, .1f, 2.6f), 10, dt);
	// tyres
	static const s8 TY[SURFACES] = { L_ASPH, L_ROUGH, L_GRAV, L_DIRT, L_GRASS, L_GRASS, L_DIRT, L_PAV }; static const float LV[6] = { .55f, .75f, 1.15f, 1.05f, 1, .80f }; float by[6] = { 0 }; for (int i = 0; i < SURFACES; i++) { surf[i] = lerpf(surf[i], i == r->surf_r, minf(dt * 9, 1)); by[TY[i] - L_ASPH] += surf[i]; } if (r->wh_t <= 0) { surf[r->surf_f] = lerpf(surf[r->surf_f], 1, minf(dt * 2, 1)); }
	float tv = powf(clampf(sp / 17, 0, 1.3f), 1.15f) * gnd * g * (r->wh_t > 0 ? .7f : 1), hard = surf[0] + surf[1] + surf[7], sl = clampf(fabsf(r->us_r) / 3 + fabsf(r->us_f) / 3 + r->slide * .5f - .1f, 0, 1) * smooth(.6f, 3, sp + fabsf(r->us_r)) * g; if (r->crash > 0) sl = clampf(sp / 6, 0, 1) * g;
	for (int i = 0; i < 6; i++) set(L_ASPH + i, LV[i] * by[i] * tv + (i == L_GRAV - L_ASPH ? sl * (1 - minf(hard, 1)) * .6f : 0), i == 5 ? minf(sp / 5, 4) : .70f + .030f * sp, 16, dt);
	static const float KN[MACHINES] = { .65f, .30f, 0 }; set(L_KNOBS, KN[kind] * hard * clampf(sp / 9, 0, 1) * gnd * g, maxf(sp / (kind == SURRON ? 7 : 5.3f), .1f), 14, dt); set(L_WET, r->wet * hard * powf(clampf(sp / 14, 0, 1.2f), 1.3f) * gnd * g * .9f, .8f + sp * .02f, 8, dt); set(L_SKID, sl * hard * (1 - .7f * r->wet) * .9f, .85f + .12f * clampf(sp / 10, 0, 1), 20, dt); set(L_BRAKE, clampf(maxf(in->bf, in->br), 0, 1) * smooth(.4f, 4, sp) * .34f * g * gnd, .75f + sp * .022f, 14, dt);
	// knocks from the suspension and the frame
	cool -= dt; if (hit > .24f && cool <= 0 && run) { float v = clampf(hit, 0, 1.5f); one(knock[rnd_u(&R) % 5], clampf(v * .75f, .05f, 1), B_TYRES, rndr(&R, .88f, 1.14f) * (kind == SURRON ? .82f : 1.08f)); if (v > .5f) one(rattle[rnd_u(&R) % 3], v * .4f, B_TYRES, rndr(&R, .85f, 1.2f)); cool = .085f; } else if (bump > 1.5f && cool <= 0 && run && rnd(&R) < .5f) { one(rattle[rnd_u(&R) % 3], clampf(bump * .05f, .02f, .32f), B_TYRES, rndr(&R, .8f, 1.3f)); cool = .12f; } hit = bump = 0;
	// wind at the microphone; a head wind counts
	v3 hd = heading(r->path); float ax = hd.x * r->v * g - .86f * sky.wind * .55f, az = hd.z * r->v * g - .5f * sky.wind * .55f, u = sqrtf(ax * ax + az * az) / 22, foam = cfg.mount == CHEST ? .75f : 1; set(L_WLOW, clampf(powf(u, 1.9f) * 2.1f, 0, 1.5f) * foam, .85f + u * .35f, 5, dt); set(L_WMID, clampf(powf(u, 2.1f) * 1.5f, 0, 1.3f) * foam, .80f + u * .45f, 5, dt); set(L_WHIGH, clampf(powf(u, 2.8f) * 1.1f, 0, 1) * foam, .85f + u * .35f, 5, dt);
	// surroundings
	v3 cp = cam.at.o; float day = 1 - sky.night, tr = clampf(near_ / 6.0f, .15f, 1); set(L_LEAVES, clampf(sky.wind / 7, .05f, 1) * (.25f + .75f * tr) * .75f, 1, 1.2f, dt); set(L_CITY, .30f + .25f * clampf((cp.x + 400) / 1600, 0, 1) * (.4f + .6f * day), 1, 1, dt); set(L_RLIGHT, clampf(sky.rain * 2, 0, .8f) * (1 - .4f * sky.rain), 1, 1.5f, dt); set(L_RHEAVY, clampf(sky.rain * 1.2f - .25f, 0, 1), 1, 1.5f, dt); set(L_HELMET, cfg.mount < 2 ? clampf(sky.rain * 1.1f, 0, .8f) : 0, 1, 1.5f, dt);
	bird_t -= dt; if (bird_t < 0) {
		float hr = sky.hour, act = day * (1 - clampf(sky.rain * 2.5f, 0, 1)) * (hr < 9 || hr > 18.5f ? 1.4f : .8f); bird_t = rndr(&R, .7f, 3.4f) / maxf(act, .25f);
		if (act > .12f || (sky.night > .7f && sky.rain < .1f && rnd(&R) < .3f)) { static const s8 PICK[7] = { 0, 0, 1, 1, 2, 3, 4 }; int k = sky.night > .5f ? 5 : PICK[rnd_u(&R) % 7]; if (k == 3 && hr <= 18 && hr >= 9) k = 4; float an = rnd(&R) * TAU, ds = rndr(&R, 10, 48); v3 q = add(add(cp, V3(cosf(an) * ds, 0, sinf(an) * ds)), mul(hd, r->v * 1.2f)); q.y = base_height(q.x, q.z) + (k == 4 ? 22 : rndr(&R, 3, 9)); for (int i = V_BIRD + 1; i < V_CRICK; i++) if (!playing[i] && now[i].start == Vo[i].start) { put3(i, bird[k][rnd_u(&R) % 3], false, q, db(rndr(&R, -15, -6)), rndr(&R, .93f, 1.08f), 7, 80, 0); break; } }
	}
	float cr = sky.night * (1 - clampf(sky.rain * 3, 0, 1)); for (int i = V_CRICK; i < VOICES; i++) { if (cr < .05f) { base_[i] = 0; continue; } float ox = where[i].x - cp.x, oz = where[i].z - cp.z; if (ox * ox + oz * oz > 34 * 34) { float an = rnd(&R) * TAU, ds = rndr(&R, 7, 28); v3 q = add(add(cp, V3(cosf(an) * ds, 0, sinf(an) * ds)), mul(hd, minf(r->v, 12))); q.y = base_height(q.x, q.z) + .1f; put3(i, cricket[(i - V_CRICK) % 3], true, q, 0, rndr(&R, .94f, 1.05f), 3, 38, rndr(&R, .01f, .9f)); } base_[i] = cr * .55f; }
	int h = (int)sky.hour; if (h != last_h && last_h >= 0 && (h == 8 || h == 12 || h == 18)) put3(V_BIRD, bell, false, add(cp, V3(160, 20, -120)), db(-4), 1, 60, 900, 0); last_h = h;
	for (int i = V_BIRD; i < VOICES; i++) { v3 d = sub(where[i], cp); float l = len(d); now[i].vol = base_[i] * minf(unit_[i] / maxf(l, .1f), 1) * maxf(1 - l / maxf(reach_[i], 1), 0); now[i].pan = l > .1f ? dot(d, cam.at.b.x) / l : 0; }
	if (sky.strike > 0) for (int i = 0; i < 4; i++) if (storm[i][0] <= 0) { storm[i][0] = sky.strike / 343; storm[i][1] = sky.strike; break; }
	for (int i = 0; i < 4; i++) if (storm[i][0] > 0 && (storm[i][0] -= dt) <= 0) one(thunder[clampi((int)((storm[i][1] - 900) / 1200), 0, 2)], clampf(1500 / storm[i][1], .15f, 1), B_WORLD, rndr(&R, .85f, 1.05f));
	pthread_mutex_lock(&mx); memcpy(want, now, sizeof want); memcpy(bus_to, B, sizeof B); pthread_mutex_unlock(&mx);
}
