// The place: ground, streets, buildings, plants, poles and wires. Loading, streaming, questions from the physics, drawing.
#pragma once
#include "gfx.h"
#include "ride.h"
enum { SURF_LAYERS = 10, WALL_LAYERS = 29, WHITE_WASH = 13 };
typedef struct { tex ga[SURF_LAYERS], gn[SURF_LAYERS], ba[WALL_LAYERS], bn[WALL_LAYERS], ka[6], kn[6], dt[6], win, farwall, deco_a, deco_n, paint, leaf_a, leaf_n, imp_a, imp_n, signs, names, cover, info, roads, tint, horizon, noise, cloud, grain, lamps, height, font, dash, env, sh[3], col, dep; } textures;
extern textures TX;
// what is being drawn: six planes, the eye, where detail levels are measured from
typedef struct { v4 pl[6]; v3 eye, lod; float px; bool dark, wet; float reach; } view;
void view_planes(view *v, const m4 *vp); bool ball_in(const view *v, v3 c, float r); bool box_in(const view *v, v3 lo, v3 hi);
#define DARKER(s) ((s) + (v->dark ? 1 : 0))

void pak_open(void (*tick)(float));
// ground.c
extern float ground_h0, ground_hs;      // height = h0 + hs * 0..1
void ground_open(void (*tick)(float)); void ground_stream(v3 p, bool wait); bool ground_busy(void); bool nets_busy(void);
float base_height(float x, float z); void ground_probe(float x, float z, gnd *o); float ground_height(float x, float z); v3 ground_normal(float x, float z, float e); void node_range(float x, float z, float s, float *lo, float *hi);
void cover_at(float x, float z, float c[4]); void info_at(float x, float z, float c[4]); void tint_at(float x, float z, float c[3]);
bool tile_at(float x, float z, float *paved, float *track, float *micro);      // false while its piece isn't loaded
void terrain_draw(const view *v); void horizon_open(void); void horizon_draw(const view *v);
// roads.c
typedef struct { float d; int road, seg; v2 p, dir; } near_road;
void roads_open(void); bool road_nearest(v2 p, int max_kind, int reach, const char *name, near_road *o); const char *street_at(v2 p);
typedef struct { int road, seg, dirn, max_kind; rng r; } follower; void follow_start(follower *f, v2 p, v2 head); v2 follow_target(follower *f, v2 p, float ahead);
int roads_near(v2 p, float reach, void (*fn)(void *a, v2 p, v2 q, int kind, float width), void *a);
// chunks.c
void chunks_open(void); void chunks_stream(v3 p, bool wait); bool chunks_busy(void); void chunks_draw(const view *v); void chunks_marks(const view *v); void chunks_shadow(const view *v); u32 chunks_stamp(void); int chunks_walls(float x, float z, float r, wall *out, int max);
// plants.c
extern float detail;
void plants_open(void); void trees_draw(const view *v); void trees_far(const view *v); void trees_shadow(const view *v, float reach); int trees_posts(float x, float z, float r, post *out, int max);
void grass_stream(v3 p, bool wait); void grass_draw(const view *v); bool grass_busy(void);
// props.c
void props_open(void); void props_draw(const view *v); void props_shadow(const view *v, float reach); void wires_draw(const view *v, const float colour[4]); void glows_draw(const view *v, float night); int props_posts(float x, float z, float r, post *out, int max);
