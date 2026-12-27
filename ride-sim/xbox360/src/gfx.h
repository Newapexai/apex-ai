// Drawing, the same calls on the console (gfx_x360.c, through xsdk) and in the PC test build (host/gfx_gl.c).
// Clip space is y up with depth 0 to 1, a texture's first row is v = 0, front faces turn clockwise. Data is in the processor's own words.
#pragma once
#include "base.h"
#include "shader_table.h"
enum { SCREEN_W = 1280, SCREEN_H = 720 };
enum { FMT_DXT1, FMT_DXT5, FMT_R8, FMT_RGBA8, FMT_DXT5A, FMT_R16, FMT_COLOR, FMT_DEPTH };      // the first five as in textures.pak
enum { TX_CLAMP = 1, TX_POINT = 2, TX_ANISO = 4, TX_NOTILE = 8, TX_POINTMIP = 16 };
typedef int tex;      // 0 is none
void gfx_open(void);
tex tex_new(int fmt, int w, int h, int levels, int flags, float bias);
tex tex_share(tex memory, int w, int h);      // a smaller target in another's memory
void tex_put(tex t, int level, int row, int rows, const void *data);
void tex_wrote(tex t);      // after the last tex_put
int tex_bytes(int fmt, int w, int h);      // one level
// memory the chip reads. Written through gpu_copy or volatile words, then gpu_wrote
void *gpu_alloc(u32 bytes); u32 gpu_addr(const void *p); void gpu_copy(void *to, const void *from, u32 bytes); void gpu_wrote(const void *p, u32 bytes);
u32 dyn_put(const void *data, u32 bytes);      // for this frame only; the address, 0 if the frame's share is spent
u32 gfx_frame(void), gfx_done(void);      // the frame being made and the last one the chip has finished
// what the next draws use
void gfx_use(int shader); void gfx_bind(int binding, tex t); void gfx_vs(int first, const void *vec4s, int n); void gfx_ps(int first, const void *vec4s, int n); void gfx_stream(int stream, u32 addr, u32 bytes);
enum { ST_ZTEST = 1, ST_ZWRITE = 2, ST_CULL = 4, ST_CULLFRONT = 8, ST_ALPHA = 16, ST_ADD = 32, ST_NOCOLOR = 64, ST_BIAS = 128, ST_SOLID = ST_ZTEST | ST_ZWRITE | ST_CULL };
void gfx_state(int bits);
enum { VS_D = 28, PS_Q = 32, VS_ALL = 88, PS_ALL = 40 };      // where each draw's own constants begin
void gfx_draw(int verts); void gfx_draw_idx(u32 index_addr, int count); void gfx_draw_inst(int verts, int first, int count);
typedef struct { u32 addr; int n, step, copies; bool wide; } rep;      // a mesh's indices, repeated for instances
void gfx_repeat(rep *r, const u16 *idx, int n, int copies); void gfx_draw_rep(const rep *r, int first, int count);
void gfx_begin(int w, int h, tex scratch);      // a new picture, cleared to far when scratch, a colour target of that size, is given
void gfx_scissor(int x, int y, int w, int h);      // until the next gfx_begin
void gfx_resolve(tex color, tex depth);      // copies it out; ends the picture
void gfx_present(int interval);      // the picture goes to the screen
float gfx_gpu_ms(void);      // the chip's time for the last finished frame, 0 if unknown
typedef struct { u32 draws, tris; } gfx_stats; extern gfx_stats gfx_st;
bool gfx_shot(const char *file);      // PC only

// ---- vertex layouts: for each vertex shader, where its inputs lie
enum { VF_F1, VF_F2, VF_F3, VF_F4, VF_UB4N, VF_B4N, VF_UB4, VF_US2N, VF_S2N, VF_S2, VF_US4N, VF_S4N };
typedef struct { u8 loc, fmt, stream, off; } vin; typedef struct { const char *vs; u8 stride[2]; bool inst; int n; vin v[8]; } layout;
#ifdef SHADER_TABLE
#define BUILD_A { 0, VF_S4N, 0, 0 }, { 1, VF_B4N, 0, 8 }, { 2, VF_UB4N, 0, 12 }, { 3, VF_F2, 0, 16 }
#define PROP_I { 4, VF_F4, 1, 0 }, { 5, VF_F4, 1, 16 }
#define PLANT_A { 0, VF_S4N, 0, 0 }, { 1, VF_B4N, 0, 8 }, { 2, VF_S2N, 0, 12 }, { 3, VF_UB4N, 0, 16 }, { 4, VF_F4, 1, 0 }, { 5, VF_F4, 1, 16 }
#define PART_A { 0, VF_S4N, 0, 0 }, { 1, VF_B4N, 0, 8 }, { 2, VF_UB4N, 0, 12 }, { 3, VF_UB4N, 0, 16 }, { 4, VF_S2N, 0, 20 }
#define FARTREE { 0, VF_F4, 0, 0 }, { 1, VF_UB4N, 0, 16 }, { 2, VF_F1, 0, 20 }
static const layout layouts[] = {      // the first whose name begins the shader's
	{ "terrain", { 32 }, false, 5, { { 0, VF_F2, 0, 0 }, { 1, VF_S4N, 0, 8 }, { 2, VF_S2N, 0, 16 }, { 3, VF_UB4, 0, 20 }, { 4, VF_US4N, 0, 24 } } },
	{ "wall_inst", { 24, 32 }, true, 6, { BUILD_A, PROP_I } }, { "wall", { 24 }, false, 4, { BUILD_A } }, { "far_wall", { 24 }, false, 4, { BUILD_A } },
	{ "pane", { 24 }, false, 5, { { 0, VF_S4N, 0, 0 }, { 1, VF_B4N, 0, 8 }, { 2, VF_UB4N, 0, 12 }, { 3, VF_US2N, 0, 16 }, { 4, VF_UB4N, 0, 20 } } }, { "shop", { 24 }, false, 5, { { 0, VF_S4N, 0, 0 }, { 1, VF_B4N, 0, 8 }, { 2, VF_UB4N, 0, 12 }, { 3, VF_US2N, 0, 16 }, { 4, VF_UB4N, 0, 20 } } },
	{ "deco", { 24 }, false, 4, { { 0, VF_S4N, 0, 0 }, { 1, VF_UB4, 0, 8 }, { 2, VF_UB4N, 0, 12 }, { 3, VF_F2, 0, 16 } } },
	{ "leaf", { 20, 32 }, true, 6, { PLANT_A } }, { "bark", { 20, 32 }, true, 6, { PLANT_A } }, { "far_tree", { 24 }, true, 3, { FARTREE } },
	{ "grass", { 20, 16 }, true, 5, { { 0, VF_F4, 0, 0 }, { 1, VF_B4N, 0, 16 }, { 2, VF_S4N, 1, 0 }, { 3, VF_UB4N, 1, 8 }, { 4, VF_B4N, 1, 12 } } },
	{ "part", { 24 }, false, 5, { PART_A } }, { "dash", { 24 }, false, 5, { PART_A } }, { "limb", { 32 }, false, 6, { PART_A, { 5, VF_S2N, 0, 24 } } }, { "hand", { 32 }, false, 7, { PART_A, { 5, VF_UB4, 0, 24 }, { 6, VF_UB4N, 0, 28 } } },
	{ "d_part", { 24 }, false, 1, { { 0, VF_S4N, 0, 0 } } }, { "d_limb", { 32 }, false, 2, { { 0, VF_S4N, 0, 0 }, { 5, VF_S2N, 0, 24 } } }, { "d_hand", { 32 }, false, 3, { { 0, VF_S4N, 0, 0 }, { 5, VF_UB4, 0, 24 }, { 6, VF_UB4N, 0, 28 } } },
	{ "d_wall_inst", { 24, 32 }, true, 6, { BUILD_A, PROP_I } }, { "d_wall", { 24 }, false, 4, { BUILD_A } }, { "d_tree", { 20, 32 }, true, 6, { PLANT_A } }, { "d_far_tree", { 24 }, true, 3, { FARTREE } },
	{ "land", { 16 }, false, 2, { { 0, VF_F3, 0, 0 }, { 1, VF_B4N, 0, 12 } } }, { "far_box", { 8, 32 }, true, 4, { { 0, VF_B4N, 0, 0 }, { 1, VF_B4N, 0, 4 }, { 2, VF_F4, 1, 0 }, { 3, VF_F4, 1, 16 } } },
	{ "sign", { 24, 32 }, true, 6, { BUILD_A, PROP_I } }, { "lamp_head", { 24, 32 }, true, 6, { BUILD_A, PROP_I } },
	{ "wire", { 32 }, true, 2, { { 0, VF_F4, 0, 0 }, { 1, VF_F4, 0, 16 } } }, { "glow", { 32 }, true, 2, { { 0, VF_F4, 0, 0 }, { 1, VF_F4, 0, 16 } } }, { "puff", { 32 }, true, 2, { { 0, VF_F4, 0, 0 }, { 1, VF_F4, 0, 16 } } }, { "rain", { 16 }, true, 1, { { 0, VF_F4, 0, 0 } } }, { "splash", { 16 }, true, 1, { { 0, VF_F4, 0, 0 } } },
	{ "sky", { 48 }, false, 3, { { 0, VF_F4, 0, 0 }, { 1, VF_F4, 0, 16 }, { 2, VF_F4, 0, 32 } } }, { "lens", { 8 }, false, 1, { { 0, VF_F2, 0, 0 } } }, { "drops", { 16 }, true, 1, { { 0, VF_F4, 0, 0 } } }, { "ui", { 20 }, false, 3, { { 0, VF_F2, 0, 0 }, { 1, VF_F2, 0, 8 }, { 2, VF_UB4N, 0, 16 } } },
};
// instances of single-stream shaders step once an instance; in the others only stream 1 does
static inline const layout *layout_of(const char *vs, int row) { for (int i = 0; i < N_OF(layouts); i++) if (!strncmp(vs, layouts[i].vs, strlen(layouts[i].vs))) return &layouts[i]; die("no vertex layout for %s (%d)", vs, row); }
static inline bool per_instance(const layout *l, int k) { return l->inst && (l->v[k].stream == 1 || !l->stride[1]); }
#endif
