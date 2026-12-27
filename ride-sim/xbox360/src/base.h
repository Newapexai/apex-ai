// Small shared toolbox: types, vectors, random numbers, unpacking, big-endian files.
#pragma once
#include <math.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64; typedef int8_t s8; typedef int16_t s16; typedef int32_t s32; typedef int64_t s64;
#define PI 3.14159265358979f
#define TAU 6.28318530717959f
#define G 9.81f
#define N_OF(a) ((int)(sizeof(a) / sizeof(a[0])))
#define DEG (PI / 180.0f)

// ---- numbers
static inline float minf(float a, float b) { return a < b ? a : b; }
static inline float maxf(float a, float b) { return a > b ? a : b; }
static inline int mini(int a, int b) { return a < b ? a : b; }
static inline int maxi(int a, int b) { return a > b ? a : b; }
static inline float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static inline int clampi(int x, int a, int b) { return x < a ? a : x > b ? b : x; }
static inline float lerpf(float a, float b, float t) { return a + (b - a) * t; }
static inline float smooth(float a, float b, float x) { float t = clampf((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }
static inline float signf_(float x) { return x > 0 ? 1.0f : x < 0 ? -1.0f : 0.0f; }
static inline float toward(float a, float b, float d) { return fabsf(b - a) <= d ? b : a + (b > a ? d : -d); }
static inline float fposmod(float a, float b) { float r = fmodf(a, b); return r < 0 ? r + b : r; }
static inline float wrap_pi(float a) { a = fmodf(a + PI, TAU); return a < 0 ? a + PI : a - PI; }
static inline float ang_diff(float a, float b) { return wrap_pi(b - a); }
static inline float fractf(float x) { return x - floorf(x); }
static inline int ifloor(float x) { return (int)floorf(x); }

// ---- vectors; x east, y up, z south, as on the PC
typedef struct { float x, y; } v2; typedef struct { float x, y, z; } v3; typedef struct { float x, y, z, w; } v4;
static inline v3 V3(float x, float y, float z) { v3 r = { x, y, z }; return r; }
static inline v2 V2(float x, float y) { v2 r = { x, y }; return r; }
static inline v3 add(v3 a, v3 b) { return V3(a.x + b.x, a.y + b.y, a.z + b.z); }
static inline v3 sub(v3 a, v3 b) { return V3(a.x - b.x, a.y - b.y, a.z - b.z); }
static inline v3 mul(v3 a, float s) { return V3(a.x * s, a.y * s, a.z * s); }
static inline v3 mulv(v3 a, v3 b) { return V3(a.x * b.x, a.y * b.y, a.z * b.z); }
static inline v3 mad(v3 a, v3 b, float s) { return V3(a.x + b.x * s, a.y + b.y * s, a.z + b.z * s); }
static inline float dot(v3 a, v3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline v3 cross(v3 a, v3 b) { return V3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static inline float len(v3 a) { return sqrtf(dot(a, a)); }
static inline v3 norm(v3 a) { float l = len(a); return l > 1e-12f ? mul(a, 1.0f / l) : V3(0, 0, 0); }
static inline v3 lerp3(v3 a, v3 b, float t) { return V3(lerpf(a.x, b.x, t), lerpf(a.y, b.y, t), lerpf(a.z, b.z, t)); }
static inline float dist2(v2 a, v2 b) { float x = a.x - b.x, y = a.y - b.y; return sqrtf(x * x + y * y); }
// a rotation (columns x y z) and a place
typedef struct { v3 x, y, z; } m3; typedef struct { m3 b; v3 o; } xf;
static const m3 M3_ID = { { 1, 0, 0 }, { 0, 1, 0 }, { 0, 0, 1 } };
static inline v3 m3v(const m3 *m, v3 v) { return V3(m->x.x * v.x + m->y.x * v.y + m->z.x * v.z, m->x.y * v.x + m->y.y * v.y + m->z.y * v.z, m->x.z * v.x + m->y.z * v.y + m->z.z * v.z); }
static inline v3 m3tv(const m3 *m, v3 v) { return V3(dot(m->x, v), dot(m->y, v), dot(m->z, v)); }
static inline m3 m3m(m3 a, m3 b) { m3 r = { m3v(&a, b.x), m3v(&a, b.y), m3v(&a, b.z) }; return r; }
static inline v3 xfv(const xf *t, v3 v) { return add(m3v(&t->b, v), t->o); }
static inline v3 xfiv(const xf *t, v3 v) { return m3tv(&t->b, sub(v, t->o)); }
static inline xf xfm(xf a, xf b) { xf r = { m3m(a.b, b.b), xfv(&a, b.o) }; return r; }
m3 m3axis(v3 axis, float a); m3 m3x(float a); m3 m3y(float a); m3 m3z(float a);
m3 look_basis(v3 forward, v3 up);
xf xf_mix(xf a, xf b, float t);
typedef struct { float c[4][4]; } m4;      // columns, as the shaders take them
m4 m4m(const m4 *a, const m4 *b); v4 m4p(const m4 *a, v3 p);
m4 view_of(const xf *cam); m4 persp(float tanx, float tany, float n, float f); m4 ortho(float w, float h, float n, float f);

// ---- random
typedef struct { u32 s; } rng;
static inline u32 rnd_u(rng *r) { r->s ^= r->s << 13; r->s ^= r->s >> 17; r->s ^= r->s << 5; return r->s; }
static inline float rnd(rng *r) { return (float)(rnd_u(r) >> 8) * (1.0f / 16777216.0f); }
static inline float rndr(rng *r, float a, float b) { return a + (b - a) * rnd(r); }
static inline u32 hash2(int x, int y) { u32 h = (u32)x * 0x9E3779B1u ^ (u32)y * 0x85EBCA77u; h ^= h >> 15; h *= 0x2C1B3C6Du; h ^= h >> 12; h *= 0x297A2D39u; return h ^ h >> 15; }
float vnoise2(float x, float y); float noise1(float t);      // 0..1 and -1..1

// ---- bytes; every file is big-endian like the console
static inline u32 rd32(const void *p) { const u8 *b = p; return (u32)b[0] << 24 | (u32)b[1] << 16 | (u32)b[2] << 8 | b[3]; }
static inline u16 rd16(const void *p) { const u8 *b = p; return (u16)(b[0] << 8 | b[1]); }
static inline float rdf(const void *p) { union { u32 u; float f; } q = { rd32(p) }; return q.f; }
void swap32(void *p, size_t words); void swap16(void *p, size_t halves);      // file order to the processor's; nothing to do on the console
int inflate_raw(const u8 *in, u32 in_len, u8 *out, u32 out_len);      // bytes made, or -1

// ---- the machine under us: plat.c for both, plat_x360.c and host/plat_host.c for the rest
void log_line(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
double now_s(void); void sleep_ms(int ms);
typedef struct file file; file *f_open(const char *name); u32 f_size(file *); void f_read(file *, u32 at, void *to, u32 n);      // in the folder Media; any thread
u8 *load_all(const char *name, u32 *size);      // the same; dies when it is missing
u8 *load_packed(const char *name, u32 *size);      // u32 length, then deflated
bool save_put(const char *name, const void *data, u32 n); u32 save_get(const char *name, void *data, u32 max);      // beside the program
void *big_alloc(size_t n);      // never NULL
_Noreturn void die(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
typedef struct job { void (*run)(struct job *); int state; struct job *next; } job; enum { J_IDLE, J_WAITING, J_RUNNING, J_DONE };
static inline int job_state(const job *j) { return __atomic_load_n(&j->state, __ATOMIC_ACQUIRE); }      // J_DONE seen here means all the job wrote can be seen too: the console's cores do not promise that by themselves
void jobs_start(int workers); void job_put(job *j); void job_wait(job *j); void job_now(job *j); void job_wait_all(void); void jobs_wake(void); void stand_by(void);
#include <pthread.h>
void place_thread(int k);      // worker k, or -1 for sound, picks its processor
typedef struct { bool on; float lx, ly, rx, ry, lt, rt; u32 down, hit; } pad;      // sticks -1..1 up positive, hit: pressed since the last look
enum { B_UP = 1, B_DOWN = 2, B_LEFT = 4, B_RIGHT = 8, B_START = 16, B_BACK = 32, B_LS = 64, B_RS = 128, B_LB = 256, B_RB = 512, B_A = 0x1000, B_B = 0x2000, B_X = 0x4000, B_Y = 0x8000 };
void pad_read(pad *p); void pad_rumble(float low, float high); bool guide_open(void);
void audio_start(void (*mix)(float *left, float *right, int n));      // 48 kHz, 256 at a time, on its own thread
