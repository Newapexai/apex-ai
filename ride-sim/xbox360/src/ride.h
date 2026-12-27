// The three machines and how they ride. Port of the PC version's spec.gd and ride.gd.
#pragma once
#include "base.h"
typedef struct {
	const char *id, *title, *sub; float mass, rider, force, power, vmax, drive_f, regen, wh, base, rf, rr, mu_f, mu_r, h, cg, inertia, trav_f, trav_r, sag_f, sag_r, zc, zr, kt, rider_hz, rider_z, hr, brake_f, brake_r, road, off, lock, lean, roll, a_hi, a_lo, cda, crr, shift; int poles; float gear, wheel_i; int n_modes; struct { const char *name; float force, top; } modes[3]; float radius;
} spec;
enum { SURRON, G2M, G4, MACHINES }; extern const spec SPEC[MACHINES];
enum { ASPHALT, OLD_ASPHALT, GRAVEL, DIRT, GRASS, FOREST, SOIL, PAVING, SURFACES }; extern const char *const SURFACE_NAME[SURFACES];
typedef struct { float h; int surf; float dp, m; } gnd;      // height, surface, distance into paved ground, depth against the road
typedef struct { float thr, bf, br, steer, shift, back, wheelie; } controls;
typedef struct { float x1, z1, x2, z2; } wall; typedef struct { float x, z, r; } post;
typedef struct {
	const spec *s; int kind; v3 pos; float yaw, path, v, lean, lean_v, beta, beta_v, steer, y, vy, th, om, yr, vr, zf, vf, zr, vz, nf, nr, gf, gr, us_f, us_r, fx, fdrive, ax, ay; int surf_f, surf_r; float paved, bowl, grade, air, shift, soc, odo; int mode; float wet; bool assist, drain;
	float crash, crash_side; const char *why; float hit, bottom, spin_f, spin_r, slide, wash, safe_t; v3 safe; float safe_yaw; float ms, kf, kr, cf, cr, a, b, wf, wr, krid, crid;
	// wheelies: seconds and metres on the rear wheel now, the last one's metres, the pull on the bars, angle of balance
	float wh_t, wh_d, wh_gap, wh_done, wh_aim, yank, balance; bool wh_held;
	void (*probe)(float x, float z, gnd *out); const wall *walls; int n_walls; const post *posts; int n_posts;
} ride;
void ride_init(ride *r, int kind); void ride_place(ride *r, float x, float z, float heading); void ride_tick(ride *r, float dt, const controls *in);
static inline v3 heading(float h) { return V3(-sinf(h), 0, -cosf(h)); }
xf ride_frame(const ride *r); float ride_travel_f(const ride *r); float ride_travel_r(const ride *r); float ride_nose(const ride *r);
