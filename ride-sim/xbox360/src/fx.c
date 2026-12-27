// Rain around the camera, splashes on the ground, dust and spray thrown up by the wheels. Port of fx.gd.
#include "game.h"
enum { DROPS = 6000, SPLASHES = 1000, PUFFS = 300 }; typedef struct { v3 p, v; float age, life, size, turn, seed; bool spray; } puff; static puff P[PUFFS]; static int np; static u32 seeds; static v3 ego; static float due[2][2]; static rng R = { 4 }; static v3 slope; static float gy;
void fx_open(void) { float *s = big_alloc(DROPS * 16); for (int i = 0; i < DROPS * 4; i++) s[i] = rnd(&R); void *g = gpu_alloc(DROPS * 16); gpu_copy(g, s, DROPS * 16); gpu_wrote(g, DROPS * 16); seeds = gpu_addr(g); free(s); }
static void born(v3 p, v3 dir, float spread, float lo, float hi, bool spray)
{
	if (np == PUFFS) return; v3 d = norm(add(norm(dir), mul(V3(rndr(&R, -1, 1), rndr(&R, -1, 1), rndr(&R, -1, 1)), spread))); puff *q = &P[np++]; *q = (puff){ add(p, mul(V3(rndr(&R, -1, 1), rnd(&R), rndr(&R, -1, 1)), .05f)), mul(d, rndr(&R, lo, hi)), 0, spray ? .42f : 1.5f, spray ? rndr(&R, .03f, .11f) : rndr(&R, .7f, 1.6f), rnd(&R) * TAU, rnd(&R), spray };
}
void fx_tick(const ride *r, float dt)
{
	v3 f = heading(r->path); ego = lerp3(ego, mul(f, r->v), minf(dt * 6, 1)); v3 n = ground_normal(r->pos.x, r->pos.z, 3); slope = V3(-n.x / n.y, 0, -n.z / n.y); gy = r->pos.y;
	for (int i = 0; i < np;) { puff *p = &P[i]; p->age += dt; if (p->age >= p->life) { P[i] = P[--np]; continue; } float sp = len(p->v), damp = maxf(sp - 1.8f * dt, 0) / maxf(sp, 1e-4f); p->v = mul(p->v, damp); p->v.y += (p->spray ? -9.8f : .12f) * dt; p->p = mad(p->p, p->v, dt); if (!p->spray) { p->p.x += sky.wind * .86f * .12f * dt; p->p.z += sky.wind * .5f * .12f * dt; } i++; }
	static const float LOOSE[SURFACES] = { 0, .03f, .75f, 1, 0, .12f, .8f, 0 }; v3 h = heading(r->yaw); float sp = fabsf(r->v);
	for (int w = 0; w < 2; w++) {
		int k = w ? r->surf_r : r->surf_f; bool gnd = (w ? r->nr : r->nf) > 40; float us = fabsf(w ? r->us_r : r->us_f); v3 p = mad(r->pos, h, r->s->base * (w ? -.5f : .5f) - .10f); p.y = w ? r->gr : r->gf;
		float q = LOOSE[k] * (1 - r->wet) * clampf((sp - 2) / 9 + us * .35f, 0, 1); if (gnd && q > .04f && r->crash <= 0) { due[w][0] += dt * 40 * q; while (due[w][0] > 1) { due[w][0]--; born(add(p, V3(0, .03f, 0)), add(mul(h, -1), V3(0, .6f, 0)), .6f, .3f, 1.4f, false); } }
		float s = clampf(r->wet * 1.2f - .25f + sky.pud * smooth(-.004f, -.02f, r->bowl), 0, 1) * clampf((sp - 2.5f) / 8, 0, 1) * (k == GRASS || k == FOREST || k == SOIL ? .3f : 1); if (gnd && s > .05f) { due[w][1] += dt * 150 * s; while (due[w][1] > 1) { due[w][1]--; born(add(p, V3(0, .05f, 0)), add(mul(h, -.5f), V3(0, .9f, 0)), .42f, 1.2f, 1.4f + sp * .22f, true); } }
	}
}
void fx_draw(const view *v)
{
	(void)v; float e = sky.expo, day = 1 - sky.night; v3 a = V3(sky.sh[0][3], sky.sh[1][3], sky.sh[2][3]), l = add(mul(a, 1.1f), mul(sky.light_rgb, .30f));
	if (np) {
		static float I[PUFFS][8]; for (int i = 0; i < np; i++) { const puff *p = &P[i]; float k = p->age / p->life, al = k < .12f ? k / .12f : k < .5f ? lerpf(1, .45f, (k - .12f) / .38f) : lerpf(.45f, 0, (k - .5f) / .5f), *o = I[i]; o[0] = p->p.x; o[1] = p->p.y; o[2] = p->p.z; o[3] = p->size * (p->spray ? 1 : .18f + .82f * k); o[4] = p->turn; o[5] = al; o[6] = p->seed * 7; o[7] = p->spray; }
		u32 at = dyn_put(I, (u32)np * 32); if (at) { v3 du = mulv(l, mul(V3(.34f, .285f, .215f), e)), sp = mul(l, .55f * e); float Q[8] = { sqrtf(minf(du.x, 1)), sqrtf(minf(du.y, 1)), sqrtf(minf(du.z, 1)), 1, sqrtf(minf(sp.x, 1)), sqrtf(minf(sp.y, 1)), sqrtf(minf(sp.z, 1)), 1 }; gfx_state(ST_ZTEST | ST_ALPHA); gfx_use(S_PUFF); gfx_bind(1, TX.noise); gfx_ps(PS_Q, Q, 2); gfx_stream(0, at, (u32)np * 32); gfx_draw_inst(6, 0, np); }
	}
	if (sky.rain > .02f) {
		float k = clampf(sky.rain, 0, 1), g = lerpf(.16f, .72f, day), D[4] = { ego.x, ego.y, ego.z, 0 }, Q[4] = { g * .94f, g, g * 1.03f, 1 }; gfx_state(ST_ZTEST | ST_ALPHA); gfx_stream(0, seeds, DROPS * 16); gfx_use(S_RAIN); gfx_vs(VS_D, D, 1); gfx_ps(PS_Q, Q, 1); gfx_draw_inst(6, 0, (int)(700 + (DROPS - 700) * k));
		float D2[4] = { slope.x, 0, slope.z, gy + .01f }, g2 = lerpf(.12f, .60f, day), Q2[4] = { g2, g2, g2, 1 }; gfx_use(S_SPLASH); gfx_vs(VS_D, D2, 1); gfx_ps(PS_Q, Q2, 1); gfx_draw_inst(6, 0, (int)(150 + (SPLASHES - 150) * k));
	}
}
