// Block compression for the converters: gcc -O3 -march=native -shared -fPIC -fopenmp dxt.c -o libdxt.so -lm
#include <math.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32;
static float clampf(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
static u16 to565(const float *c) { int r = (int)(clampf(c[0], 0, 255) * 31 / 255 + .5f), g = (int)(clampf(c[1], 0, 255) * 63 / 255 + .5f), b = (int)(clampf(c[2], 0, 255) * 31 / 255 + .5f); return (u16)(r << 11 | g << 5 | b); }
static void from565(u16 v, float *c) { int r = v >> 11, g = v >> 5 & 63, b = v & 31; c[0] = r << 3 | r >> 2; c[1] = g << 2 | g >> 4; c[2] = b << 3 | b >> 2; }
static float pick(const float p[16][3], const float *w, u16 a, u16 b, u32 *idx, u8 *sel)
{
	float c[4][3]; from565(a, c[0]); from565(b, c[1]); for (int k = 0; k < 3; k++) { c[2][k] = (2 * c[0][k] + c[1][k]) / 3; c[3][k] = (c[0][k] + 2 * c[1][k]) / 3; }
	float e = 0; *idx = 0;
	for (int i = 0; i < 16; i++) { float best = 1e30f; int s = 0; for (int j = 0; j < 4; j++) { float d = 0; for (int k = 0; k < 3; k++) { float q = p[i][k] - c[j][k]; d += w[k] * q * q; } if (d < best) best = d, s = j; } sel[i] = (u8)s; *idx |= (u32)s << (2 * i); e += best; }
	return e;
}
static void color_block(const float p[16][3], const float *w, u16 *out)
{
	float m[3] = { 0 }, c[6] = { 0 }; for (int i = 0; i < 16; i++) for (int k = 0; k < 3; k++) m[k] += p[i][k] / 16;
	for (int i = 0; i < 16; i++) { float x = (p[i][0] - m[0]) * w[0], y = (p[i][1] - m[1]) * w[1], z = (p[i][2] - m[2]) * w[2]; c[0] += x * x; c[1] += x * y; c[2] += x * z; c[3] += y * y; c[4] += y * z; c[5] += z * z; }
	float v[3] = { 1, 1, 1 }; for (int it = 0; it < 6; it++) { float x = c[0] * v[0] + c[1] * v[1] + c[2] * v[2], y = c[1] * v[0] + c[3] * v[1] + c[4] * v[2], z = c[2] * v[0] + c[4] * v[1] + c[5] * v[2], l = fmaxf(fabsf(x), fmaxf(fabsf(y), fabsf(z))); if (l < 1e-6f) break; v[0] = x / l; v[1] = y / l; v[2] = z / l; }
	float lo = 1e30f, hi = -1e30f; int il = 0, ih = 0; for (int i = 0; i < 16; i++) { float d = p[i][0] * v[0] * w[0] + p[i][1] * v[1] * w[1] + p[i][2] * v[2] * w[2]; if (d < lo) lo = d, il = i; if (d > hi) hi = d, ih = i; }
	float A[3], B[3]; for (int k = 0; k < 3; k++) { A[k] = p[ih][k] + (p[il][k] - p[ih][k]) / 16; B[k] = p[il][k] + (p[ih][k] - p[il][k]) / 16; }
	u16 a = to565(A), b = to565(B), ba = a, bb = b; u32 idx, bi = 0; u8 sel[16]; float be = 1e30f;
	for (int it = 0; it < 4; it++) {
		float e = pick(p, w, a, b, &idx, sel); if (e < be) be = e, ba = a, bb = b, bi = idx; else if (it) break;
		static const float W[4] = { 1, 0, 2.f / 3, 1.f / 3 }; float aa = 0, bb_ = 0, ab = 0, xa[3] = { 0 }, xb[3] = { 0 };
		for (int i = 0; i < 16; i++) { float s = W[sel[i]], t = 1 - s; aa += s * s; bb_ += t * t; ab += s * t; for (int k = 0; k < 3; k++) xa[k] += s * p[i][k], xb[k] += t * p[i][k]; }
		float det = aa * bb_ - ab * ab; if (fabsf(det) < 1e-5f) break; for (int k = 0; k < 3; k++) { A[k] = (xa[k] * bb_ - xb[k] * ab) / det; B[k] = (xb[k] * aa - xa[k] * ab) / det; } a = to565(A); b = to565(B);
	}
	if (ba < bb) { u16 t = ba; ba = bb; bb = t; bi ^= 0x55555555u; }
	else if (ba == bb) { bi = 0; if (ba) { if (bb) { bb--; } } else { ba = 1; bi = 0x55555555u; } }
	out[0] = ba; out[1] = bb; out[2] = (u16)bi; out[3] = (u16)(bi >> 16);
}
static void alpha_block(const float *v, u16 *out)
{
	float lo = 255, hi = 0; for (int i = 0; i < 16; i++) { lo = fminf(lo, v[i]); hi = fmaxf(hi, v[i]); }
	int a = (int)(hi + .5f), b = (int)(lo + .5f); uint64_t bits = 0; if (a == b) { if (a < 255) a++; else b--; }
	static const int code[8] = { 0, 2, 3, 4, 5, 6, 7, 1 };
	for (int i = 0; i < 16; i++) { int q = (int)(clampf((a - v[i]) / (float)(a - b), 0, 1) * 7 + .5f); bits |= (uint64_t)code[q] << (3 * i); }
	out[0] = (u16)(a | b << 8); out[1] = (u16)bits; out[2] = (u16)(bits >> 16); out[3] = (u16)(bits >> 32);
}
// fmt 1: DXT1, 5: DXT5, 4: one channel (DXT5A), 2: two channels (DXN). Words are written big-endian, as the console reads them.
void dxt_encode(const u8 *rgba, int w, int h, int fmt, int normal, u8 *out)
{
	int bw = (w + 3) / 4, bh = (h + 3) / 4, words = fmt == 1 || fmt == 4 ? 4 : 8; static const float WC[3] = { .5f, 1.f, .35f }, WN[3] = { .35f, 1.f, .25f };
#pragma omp parallel for schedule(dynamic, 8)
	for (int y = 0; y < bh; y++) for (int x = 0; x < bw; x++) {
		float c[16][3], a[16], r[16], g[16]; u16 o[8];
		for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) { int px = x * 4 + i, py = y * 4 + j; if (px >= w) px = w - 1; if (py >= h) py = h - 1; const u8 *s = rgba + ((size_t)py * w + px) * 4; int k = j * 4 + i; c[k][0] = s[0]; c[k][1] = s[1]; c[k][2] = s[2]; a[k] = s[3]; r[k] = s[0]; g[k] = s[1]; }
		if (fmt == 1) color_block(c, normal ? WN : WC, o); else if (fmt == 5) { alpha_block(a, o); color_block(c, normal ? WN : WC, o + 4); } else if (fmt == 4) alpha_block(r, o); else { alpha_block(r, o); alpha_block(g, o + 4); }
		u8 *d = out + ((size_t)y * bw + x) * words * 2; for (int k = 0; k < words; k++) d[k * 2] = (u8)(o[k] >> 8), d[k * 2 + 1] = (u8)o[k];
	}
}
// IMA ADPCM, one stream a channel: low nibble first
static const int STEP_[89] = { 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767 };
static const int IDX_[8] = { -1, -1, -1, -1, 2, 4, 6, 8 };
void adpcm(const int16_t *in, int n, u8 *out)
{
	int p = 0, k = 0;
	for (int i = 0; i < n; i++) {
		int s = STEP_[k], d = in[i] - p, c = 0; if (d < 0) c = 8, d = -d; if (d >= s) c |= 4, d -= s; if (d >= s >> 1) c |= 2, d -= s >> 1; if (d >= s >> 2) c |= 1;
		int q = s >> 3; if (c & 4) q += s; if (c & 2) q += s >> 1; if (c & 1) q += s >> 2; p += c & 8 ? -q : q; p = p < -32768 ? -32768 : p > 32767 ? 32767 : p; k += IDX_[c & 7]; k = k < 0 ? 0 : k > 88 ? 88 : k;
		if (i & 1) out[i >> 1] |= (u8)(c << 4); else out[i >> 1] = (u8)c;
	}
}
