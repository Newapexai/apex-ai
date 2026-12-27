#include "bike.h"
#include "sky.h"
enum { PARTS = 40, RANGES = 8, MARKS = 40, BONES = 16 };
typedef struct { char name[17]; v3 pivot; u32 v; int nv, stride, sfirst, sn, nr; struct { int kind, first, n; } r[RANGES]; xf at; bool shown; } part; typedef struct { int n, nm; float scale; part p[PARTS]; u32 idx; struct { char name[17]; v3 at; } m[MARKS]; int pf[9], pr[4], pshock; } model;
static model M[MACHINES], RM, *cur; static int kind_; bike_info bike; static bike_look L; xf bike_rig; static xf world_of[PARTS];
static const float DN[6] = { .16f, .10f, .22f, .30f, .9f, .5f };
static void load(model *m, const char *name)
{
	u32 size; u8 *d = load_packed(name, &size); if (memcmp(d, "RIDE", 4)) die("%s is not a model", name); m->n = (int)rd32(d + 4); m->scale = rdf(d + 8); u32 head = rd32(d + 12), vb = rd32(d + 16), ni = rd32(d + 20); const u8 *q = d + 24; if (m->n > PARTS) die("parts"); u8 *v = (u8 *)gpu_alloc(vb), *i = gpu_alloc((ni * 2 + 3) & ~3u); u8 *sv = d + 24 + head, *si = sv + vb; swap32(sv, vb / 4); swap16(si, ni);
	u8 *t = big_alloc(maxi((int)vb, (int)ni * 2 + 4)); memcpy(t, sv, vb); gpu_copy(v, t, vb); gpu_wrote(v, vb); memcpy(t, si, ni * 2); gpu_copy(i, t, (ni * 2 + 3) & ~3u); gpu_wrote(i, ni * 2); free(t); m->idx = gpu_addr(i);
	for (int k = 0; k < m->n; k++) { part *p = &m->p[k]; memcpy(p->name, q, 16); p->pivot = V3(rdf(q + 16), rdf(q + 20), rdf(q + 24)); p->v = gpu_addr(v) + rd32(q + 28); p->nv = (int)rd32(q + 32); p->stride = (int)rd32(q + 36); int p0 = (int)rd32(q + 40); p->sfirst = (int)rd32(q + 48); p->sn = (int)rd32(q + 52); p->nr = (int)rd32(q + 56); q += 60; if (p->nr > RANGES) die("%s: ranges", name); for (int r = 0; r < p->nr; r++, q += 12) { p->r[r].kind = (int)rd32(q); p->r[r].first = p0 + (int)rd32(q + 4); p->r[r].n = (int)rd32(q + 8); } p->shown = true; p->at.b = M3_ID; p->at.o = p->pivot; }
	q = si + ni * 2; m->nm = (int)rd32(q); q += 4; if (m->nm > MARKS) die("%s: marks", name); for (int k = 0; k < m->nm; k++, q += 28) { memcpy(m->m[k].name, q, 16); m->m[k].at = V3(rdf(q + 16), rdf(q + 20), rdf(q + 24)); } free(d);
}
static int find(const model *m, const char *n) { for (int i = 0; i < m->n; i++) if (!strcmp(m->p[i].name, n)) return i; return -1; }
static v3 mark(const model *m, const char *n) { for (int i = 0; i < m->nm; i++) if (!strcmp(m->m[i].name, n)) return m->m[i].at; die("no mark %s", n); }
static struct { v3 A[BONES], L[BONES]; float wrap[4][3]; } H[2]; static float on_lever[2]; static xf hand_at[2]; static float bone[2][BONES * 3][4]; typedef struct { v3 a, b, c, n; } limb; static limb arm[2], leg[2]; static xf shoe[2], torso_at, helmet_at; static int ph[2], psleeve, pleg, ptorso, phelmet, pshoe;
static const v3 BARC = { 0, -.0345f, -.080f }; static const float GRIP = .0165f;
static float seg2(float cy, float cz, float ay, float az, float by, float bz) { float dy = by - ay, dz = bz - az, t = clampf(((cy - ay) * dy + (cz - az) * dz) / (dy * dy + dz * dz), 0, 1), y = cy - ay - dy * t, z = cz - az - dz * t; return sqrtf(y * y + z * z); }
static void hand_open(int k)      // closes every finger around the grip: each joint turns until the finger touches it
{
	float s = k ? -1 : 1; char n[8]; for (int i = 0; i < BONES; i++) { v3 a = RM.m[i * 2].at, b = RM.m[i * 2 + 1].at; (void)n; a.x *= s; b.x *= s; H[k].A[i] = a; H[k].L[i] = sub(b, a); } static const float RAD[3] = { .0110f, .0103f, .0095f };
	for (int f = 0; f < 4; f++) { float y = H[k].A[1 + f * 3].y, z = H[k].A[1 + f * 3].z, a = .15f; for (int j = 0; j < 3; j++) { float l = len(H[k].L[1 + f * 3 + j]), t = a; while (t < a + 1.75f) { if (seg2(BARC.y, BARC.z, y, z, y - sinf(t) * l, z - cosf(t) * l) < GRIP + RAD[j] * .90f - .0002f * f) break; t += .02f; } t = maxf(t - .02f, a); H[k].wrap[f][j] = t; y -= sinf(t) * l; z -= cosf(t) * l; a = t + (j ? .05f : .12f); } }
}
void bikes_open(void (*tick)(float))
{
	for (int i = 0; i < MACHINES; i++) { char n[16]; strcpy(n, SPEC[i].id); strcat(n, ".bin"); load(&M[i], n); tick((i + 1) / 4.0f); } load(&RM, "rider.bin"); ph[0] = find(&RM, "hand_r"); ph[1] = find(&RM, "hand_l"); psleeve = find(&RM, "sleeve"); pleg = find(&RM, "leg"); ptorso = find(&RM, "torso"); phelmet = find(&RM, "helmet"); pshoe = find(&RM, "shoe"); if (ph[0] < 0 || ph[1] < 0 || psleeve < 0 || pleg < 0 || ptorso < 0 || phelmet < 0 || pshoe < 0 || RM.nm < BONES * 2) die("rider.bin is damaged");
	hand_open(0); hand_open(1);
	static const char *const F[9] = { "steer", "fork_low", "wheel_f", "lever_l", "lever_r", "throttle", "display", "lamp", "arm_f" }, *const B[4] = { "swingarm", "arm_r", "wheel_r", "tail2" }; for (int i = 0; i < MACHINES; i++) { for (int k = 0; k < 9; k++) M[i].pf[k] = find(&M[i], F[k]); for (int k = 0; k < 4; k++) M[i].pr[k] = find(&M[i], B[k]); M[i].pshock = find(&M[i], "shock"); }
	bike_use(0);
}
void bike_use(int k) { kind_ = k; cur = &M[k]; bike.seated = k == SURRON; bike.head_l = mark(cur, "headlight"); bike.tail = mark(cur, "tail"); bike.grip_l0 = mark(cur, "grip_l0"); bike.grip_r0 = mark(cur, "grip_r0"); on_lever[0] = on_lever[1] = 0; bike.steer = (xf){ M3_ID, { 0, 0, 0 } }; }
static float swing(v3 pv, v3 ax, float t) { v3 d = sub(ax, pv); float l = len(d), a = asinf(clampf(d.y / l, -1, 1)); return (asinf(clampf((d.y + t) / l, -1, 1)) - a) * (d.z < 0 ? 1.0f : -1.0f); }
static m3 turn_to(v3 a, v3 b) { v3 c = cross(a, b); float s = len(c), d = clampf(dot(a, b), -1, 1); return s < 1e-5f ? M3_ID : m3axis(mul(c, 1 / s), atan2f(s, d)); }
static void chain(v3 *p, const float *l, v3 to) { v3 root = p[0]; for (int it = 0; it < 8; it++) { p[3] = to; for (int i = 2; i >= 0; i--) p[i] = add(p[i + 1], mul(norm(sub(p[i], p[i + 1])), l[i])); p[0] = root; for (int i = 0; i < 3; i++) p[i + 1] = add(p[i], mul(norm(sub(p[i + 1], p[i])), l[i])); } }
static void two(limb *o, v3 a, v3 c, float l1, float l2, v3 pole)
{
	v3 d = sub(c, a); float dl = len(d), l = clampf(dl, .12f, (l1 + l2) * .997f); v3 n = norm(d); if (dl > (l1 + l2) * .997f) a = mad(c, n, -l); float x = (l1 * l1 - l2 * l2 + l * l) / (2 * l), h = sqrtf(maxf(l1 * l1 - x * x, 1e-6f)); v3 p = norm(mad(pole, n, -dot(pole, n))), b = add(add(a, mul(n, x)), mul(p, h)); o->a = a; o->b = b; o->c = c; o->n = norm(cross(sub(b, a), sub(c, b)));
}
static void put_bone(int k, int i, const m3 *r, v3 p) { v3 o = sub(p, m3v(r, H[k].A[i])); float (*b)[4] = &bone[k][i * 3]; b[0][0] = r->x.x; b[0][1] = r->y.x; b[0][2] = r->z.x; b[0][3] = o.x; b[1][0] = r->x.y; b[1][1] = r->y.y; b[1][2] = r->z.y; b[1][3] = o.y; b[2][0] = r->x.z; b[2][1] = r->y.z; b[2][2] = r->z.z; b[2][3] = o.z; }
static void rider(float dt)
{
	bool st = bike.seated; const model *m = cur; v3 hip = st ? V3(0, .990f - L.crouch * .02f, .285f) : V3(0, 1.075f - L.crouch * .10f, .215f); hip = add(hip, V3(L.sway.x * .45f - L.lean * (st ? .05f : .10f), L.sway.y * .35f, L.sway.z * .45f));
	float fwd = (st ? .46f : .26f) + L.crouch * .22f; m3 tb = m3m(m3x(-fwd), m3z(L.lean * .35f)); torso_at = (xf){ tb, hip }; v3 chest = add(add(hip, m3v(&tb, V3(0, .47f, 0))), mul(L.sway, .4f)), neck = add(hip, m3v(&tb, V3(0, .55f, -.02f))), eye = add(add(neck, V3(0, .145f, -.085f)), mul(L.sway, .6f)); helmet_at = (xf){ m3m(m3z(L.lean * .75f), m3x(-.10f)), eye }; bike.hip = hip; bike.chest = chest; bike.eye = eye;
	for (int k = 0; k < 2; k++) {
		float s = k ? -1 : 1; v3 g0 = xfv(&bike.steer, mark(m, k ? "grip_l0" : "grip_r0")), g1 = xfv(&bike.steer, mark(m, k ? "grip_l1" : "grip_r1")), x = mul(norm(sub(g1, g0)), s), bar = lerp3(g0, g1, st ? .46f : .50f), sh = add(chest, m3v(&tb, V3(s * .185f, -.015f, -.02f)));
		v3 to = sub(bar, sh); to = norm(mad(to, x, -dot(to, x))); v3 fw = V3(0, 0, -1); float an = acosf(clampf(dot(to, fw), -1, 1)), si = sinf(an); v3 f = si < 1e-4f ? to : add(mul(to, sinf(an * .48f) / si), mul(fw, sinf(an * .52f) / si)); f = norm(mad(f, x, -dot(f, x))); m3 tw = m3axis(x, -.06f + (!k && st ? L.thr * .42f : 0)); f = m3v(&tw, f);
		m3 hb = { x, cross(mul(f, -1), x), mul(f, -1) }; xf ht = { hb, sub(bar, m3v(&hb, BARC)) }; hand_at[k] = ht; float pull = k ? L.br : L.bf; on_lever[k] = toward(on_lever[k], pull > .02f ? 1.0f : 0.0f, dt * 7); float ol = smooth(0, 1, on_lever[k]); int lp = m->pf[k ? 3 : 4]; const xf *lv = &world_of[lp < 0 ? 0 : lp]; put_bone(k, 0, &M3_ID, H[k].A[0]);
		for (int fi = 0; fi < 4; fi++) {
			int b = 1 + fi * 3; v3 p = H[k].A[b]; float an3[3]; memcpy(an3, H[k].wrap[fi], 12); float on = fi <= 1 ? ol : 0;
			if (on > 0 && lp >= 0) { v3 q = xfiv(&ht, xfv(lv, st ? V3(s * (.112f - fi * .021f), 0, -.012f) : V3(s * (.100f - fi * .021f + .005f), 0, -.0145f))), ch[4]; q = add(q, V3(0, .002f, -.0135f)); float ls[3]; static const float A0[3] = { .15f, .75f, 1.35f }; ch[0] = V3(0, p.y, p.z); for (int j = 0; j < 3; j++) { ls[j] = len(H[k].L[b + j]); ch[j + 1] = add(ch[j], V3(0, -sinf(A0[j]) * ls[j], -cosf(A0[j]) * ls[j])); } chain(ch, ls, V3(0, q.y - .012f, q.z)); for (int j = 0; j < 3; j++) { v3 d = sub(ch[j + 1], ch[j]); an3[j] = lerpf(an3[j], atan2f(-d.y, -d.z), on); } }
			for (int j = 0; j < 3; j++) { v3 l = H[k].L[b + j]; m3 r = m3x(-(an3[j] - atan2f(-l.y, -l.z))); put_bone(k, b + j, &r, p); p = add(p, m3v(&r, l)); }
		}
		v3 tt = V3(-s * .040f, BARC.y - GRIP - .004f, BARC.z - .022f); if (!k && !st && m->pf[5] >= 0) tt = xfiv(&ht, xfv(&world_of[m->pf[5]], V3(.006f, -.016f, .044f))); v3 pc[4] = { H[k].A[13] }; float tl[3]; for (int j = 0; j < 3; j++) { tl[j] = len(H[k].L[13 + j]); pc[j + 1] = add(pc[j], H[k].L[13 + j]); } chain(pc, tl, tt); for (int j = 0; j < 3; j++) { m3 r = turn_to(norm(H[k].L[13 + j]), norm(sub(pc[j + 1], pc[j]))); put_bone(k, 13 + j, &r, pc[j]); }
		two(&arm[k], sh, xfv(&ht, V3(0, -.004f, .022f)), .305f, .275f, V3(s * .75f, -.62f, .30f));
		v3 ft; float yaw; if (st) { ft = add(mark(m, k ? "peg_l" : "peg_r"), V3(s * .022f, .012f, .045f)); yaw = -s * .12f; } else { float dy = mark(m, "deck_f").y + .001f; ft = k ? V3(-.038f, dy, .015f) : V3(.045f, dy, .235f); yaw = k ? .10f : -.62f; } m3 fb = m3y(yaw); shoe[k] = (xf){ fb, ft };
		two(&leg[k], add(hip, V3(s * .090f, -.015f, 0)), add(ft, m3v(&fb, V3(0, .112f, .042f))), .435f, .43f, V3(s * (st ? .42f : .22f), .25f, -1));
	}
}
void bike_pose(const bike_look *l, float dt)
{
	L = *l; bike_rig = l->rig; const model *m = cur; v3 ax = mul(norm(mark(m, "fork_dir")), -1), fd = mark(m, "fork_dir"), top = mark(m, "head_top"), axf = mark(m, "axle_f"), axr = mark(m, "axle_r"); m3 sb = m3axis(ax, l->steer); bike.steer = (xf){ sb, sub(top, m3v(&sb, top)) }; for (int i = 0; i < m->n; i++) world_of[i] = (xf){ M3_ID, m->p[i].pivot };
	int af = m->pf[8]; float wa = af >= 0 ? swing(m->p[af].pivot, axf, l->tf) : 0;
	for (int k = 0; k < 9; k++) {
		int i = m->pf[k]; if (i < 0) continue; m3 b = M3_ID; v3 p = m->p[i].pivot;
		if (k == 1) p = mad(p, fd, -l->tf); else if (k == 8) b = m3x(wa); else if (k == 2) { b = m3x(-l->spin_f); if (af >= 0) { m3 r = m3x(wa); p = add(m->p[af].pivot, m3v(&r, sub(axf, m->p[af].pivot))); } else p = mad(p, fd, -l->tf); }
		else if (k == 5) b = m3axis(norm(mark(m, "throttle_axis")), l->thr * (kind_ == SURRON ? .95f : .42f)); else if (k == 3) b = m3axis(norm(mark(m, "lever_l_axis")), -.20f * l->br); else if (k == 4) b = m3axis(norm(mark(m, "lever_r_axis")), .20f * l->bf);
		world_of[i] = xfm(bike.steer, (xf){ b, p });
	}
	int pv = m->pr[0] >= 0 ? m->pr[0] : m->pr[1]; m3 s = m3x(swing(m->p[pv].pivot, axr, l->tr)); for (int k = 0; k < 4; k++) { int i = m->pr[k]; if (i < 0) continue; world_of[i] = (xf){ k == 2 ? m3x(-l->spin_r) : s, add(m->p[pv].pivot, m3v(&s, sub(m->p[i].pivot, m->p[pv].pivot))) }; }
	if (m->pshock >= 0) { world_of[m->pshock].b.y.y = 1 - l->tr * 1.6f; world_of[m->pshock].b.z.z = 1 - l->tr * .6f; }
	rider(dt);
}
static void rows(float *D, const xf *t) { D[0] = t->b.x.x; D[1] = t->b.y.x; D[2] = t->b.z.x; D[3] = t->o.x; D[4] = t->b.x.y; D[5] = t->b.y.y; D[6] = t->b.z.y; D[7] = t->o.y; D[8] = t->b.x.z; D[9] = t->b.y.z; D[10] = t->b.z.z; D[11] = t->o.z; }
static bool dark_, shade;
static void look_put(void) { float ex = sky.expo, D[8] = { L.paint.x, L.paint.y, L.paint.z, 0, L.lamp * ex, (.86f * maxf(L.lamp, .3f) + 7.1f * L.brake) * ex, ex, 0 }; gfx_vs(VS_D + 56, D, 2); }
static void draw(const model *m, int i, const xf *local, int sh, int dsh, const float *more, int n4)
{
	const part *p = &m->p[i]; xf w = xfm(L.rig, *local); float D[16]; rows(D, &w); D[12] = m->scale; D[13] = L.ground; D[14] = D[15] = 0; if (shade) gfx_use(dsh); gfx_vs(VS_D, D, 4); if (more) gfx_vs(VS_D + (dsh == S_D_HAND ? 8 : 4), more, n4); gfx_stream(0, p->v, (u32)(p->nv * p->stride));
	if (shade) { gfx_draw_idx(m->idx + (u32)p->sfirst * 2, p->sn); return; }
	for (int r = 0; r < p->nr; r++) { bool dis = p->r[r].kind == 100; float d = dis ? 0 : DN[p->r[r].kind], Q[4] = { d * 2, d, 0, 0 }; gfx_use((dis ? S_DASH : sh) + (dark_ ? 1 : 0)); gfx_bind(1, dis ? TX.dash : TX.dt[p->r[r].kind]); gfx_ps(PS_Q, Q, 1); gfx_draw_idx(m->idx + (u32)p->r[r].first * 2, p->r[r].n); }
}
static void all(void)
{
	for (int i = 0; i < cur->n; i++) draw(cur, i, &world_of[i], S_PART, S_D_PART, NULL, 0);
	if (!L.rider) return;
	const xf id = { M3_ID, { 0, 0, 0 } };
	for (int k = 0; k < 2; k++) { draw(&RM, ph[k], &hand_at[k], S_HAND, S_D_HAND, bone[k][0], BONES * 3); for (int q = 0; q < 2; q++) { const limb *l = q ? &leg[k] : &arm[k]; float J[16] = { l->a.x, l->a.y, l->a.z, 0, l->b.x, l->b.y, l->b.z, 0, l->c.x, l->c.y, l->c.z, 0, l->n.x, l->n.y, l->n.z, 0 }; draw(&RM, q ? pleg : psleeve, &id, S_LIMB, S_D_LIMB, J, 4); } draw(&RM, pshoe, &shoe[k], S_PART, S_D_PART, NULL, 0); }
	if (!L.inside || shade) { draw(&RM, ptorso, &torso_at, S_PART, S_D_PART, NULL, 0); draw(&RM, phelmet, &helmet_at, S_PART, S_D_PART, NULL, 0); }
}
void bike_draw(const view *v) { dark_ = v->dark; shade = false; gfx_state(ST_SOLID); gfx_bind(2, TX.noise); look_put(); all(); }
void bike_shadow(void) { shade = true; all(); }
