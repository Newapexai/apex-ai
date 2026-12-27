#include "base.h"
m3 m3axis(v3 a, float t)
{
	float c = cosf(t), s = sinf(t), k = 1 - c;
	m3 r = { { c + a.x * a.x * k, a.x * a.y * k + a.z * s, a.x * a.z * k - a.y * s }, { a.x * a.y * k - a.z * s, c + a.y * a.y * k, a.y * a.z * k + a.x * s }, { a.x * a.z * k + a.y * s, a.y * a.z * k - a.x * s, c + a.z * a.z * k } };
	return r;
}
m3 m3x(float a) { return m3axis(V3(1, 0, 0), a); }
m3 m3y(float a) { return m3axis(V3(0, 1, 0), a); }
m3 m3z(float a) { return m3axis(V3(0, 0, 1), a); }
m3 look_basis(v3 f, v3 up) { v3 z = norm(mul(f, -1)), x = norm(cross(up, z)); m3 r = { x, cross(z, x), z }; return r; }
xf xf_mix(xf a, xf b, float t)
{
	// between two ticks 1/120 s apart the straight mix, squared up again, is a rotation
	xf r; r.o = lerp3(a.o, b.o, t); v3 z = norm(lerp3(a.b.z, b.b.z, t)), y = lerp3(a.b.y, b.b.y, t); r.b.x = norm(cross(y, z)); r.b.z = z; r.b.y = cross(z, r.b.x); return r;
}
m4 m4m(const m4 *a, const m4 *b) { m4 r; for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) r.c[j][i] = a->c[0][i] * b->c[j][0] + a->c[1][i] * b->c[j][1] + a->c[2][i] * b->c[j][2] + a->c[3][i] * b->c[j][3]; return r; }
v4 m4p(const m4 *a, v3 p) { v4 r = { a->c[0][0] * p.x + a->c[1][0] * p.y + a->c[2][0] * p.z + a->c[3][0], a->c[0][1] * p.x + a->c[1][1] * p.y + a->c[2][1] * p.z + a->c[3][1], a->c[0][2] * p.x + a->c[1][2] * p.y + a->c[2][2] * p.z + a->c[3][2], a->c[0][3] * p.x + a->c[1][3] * p.y + a->c[2][3] * p.z + a->c[3][3] }; return r; }
m4 view_of(const xf *c)
{
	m4 r = { { { c->b.x.x, c->b.y.x, c->b.z.x, 0 }, { c->b.x.y, c->b.y.y, c->b.z.y, 0 }, { c->b.x.z, c->b.y.z, c->b.z.z, 0 }, { -dot(c->b.x, c->o), -dot(c->b.y, c->o), -dot(c->b.z, c->o), 1 } } }; return r;
}
m4 persp(float tx, float ty, float n, float f) { m4 r = { { { 1 / tx, 0, 0, 0 }, { 0, 1 / ty, 0, 0 }, { 0, 0, f / (n - f), -1 }, { 0, 0, n * f / (n - f), 0 } } }; return r; }
m4 ortho(float w, float h, float n, float f) { m4 r = { { { 2 / w, 0, 0, 0 }, { 0, 2 / h, 0, 0 }, { 0, 0, 1 / (n - f), 0 }, { 0, 0, n / (n - f), 1 } } }; return r; }
static float cell(int x, int y) { return (float)(hash2(x, y) >> 8) * (1.0f / 16777216.0f); }
float vnoise2(float x, float y)
{
	int i = ifloor(x), j = ifloor(y); float a = x - i, b = y - j; a = a * a * (3 - 2 * a); b = b * b * (3 - 2 * b);
	return lerpf(lerpf(cell(i, j), cell(i + 1, j), a), lerpf(cell(i, j + 1), cell(i + 1, j + 1), a), b);
}
float noise1(float t) { int i = ifloor(t); float f = t - i, a = cell(i, 771) * 2 - 1, b = cell(i + 1, 771) * 2 - 1; return a * f * (1 - f) * (1 - f) * 4 - b * (1 - f) * f * f * 4; }
void swap32(void *p, size_t n)
{
#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
	u32 *w = p; for (size_t i = 0; i < n; i++) w[i] = __builtin_bswap32(w[i]);
#else
	(void)p; (void)n;
#endif
}
void swap16(void *p, size_t n)
{
#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
	u16 *w = p; for (size_t i = 0; i < n; i++) w[i] = __builtin_bswap16(w[i]);
#else
	(void)p; (void)n;
#endif
}

// ---- inflate (RFC 1951) with a table lookup of 10 bits and a slow path for longer codes
typedef struct { u16 fast[1024]; u16 count[16], sym[288]; } huff;
static void huff_make(huff *h, const u8 *l, int n)
{
	u16 off[16]; memset(h->count, 0, sizeof h->count); for (int i = 0; i < n; i++) h->count[l[i]]++;
	h->count[0] = 0; off[1] = 0; for (int i = 1; i < 15; i++) off[i + 1] = off[i] + h->count[i];
	for (int i = 0; i < n; i++) if (l[i]) h->sym[off[l[i]]++] = (u16)i;
	memset(h->fast, 0, sizeof h->fast);
	int code = 0, k = 0;
	for (int b = 1; b <= 10; b++) {
		for (int i = 0; i < h->count[b]; i++, k++, code++) {
			int r = 0; for (int q = 0; q < b; q++) if (code >> q & 1) r |= 1 << (b - 1 - q);
			for (int q = r; q < 1024; q += 1 << b) h->fast[q] = (u16)(b << 12 | h->sym[k]);      // symbols stay under 512, lengths under 11
		}
		code <<= 1;
	}
}
typedef struct { const u8 *p, *e; u64 bits; int n; int over; } bitin;
static inline void need(bitin *b) { while (b->n <= 48) { if (b->p < b->e) b->bits |= (u64)*b->p++ << b->n; else b->over++; b->n += 8; } }
static inline u32 take(bitin *b, int n) { u32 v = (u32)(b->bits & ((1ull << n) - 1)); b->bits >>= n; b->n -= n; return v; }
static inline int symbol(bitin *b, const huff *h)
{
	u16 f = h->fast[b->bits & 1023]; if (f) { take(b, f >> 12); return f & 4095; }
	int code = 0, first = 0, index = 0; u64 w = b->bits;
	for (int l = 1; l < 16; l++) { code |= (int)(w & 1); w >>= 1; int c = h->count[l]; if (code - c < first) { take(b, l); return h->sym[index + code - first]; } index += c; first = (first + c) << 1; code <<= 1; }
	return -1;
}
int inflate_raw(const u8 *in, u32 in_len, u8 *out, u32 out_len)
{
	static const u16 LB[29] = { 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258 }, DB[30] = { 1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577 };
	static const u8 LX[29] = { 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0 }, DX[30] = { 0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13 }, ORD[19] = { 16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15 };
	bitin b = { in, in + in_len, 0, 0, 0 }; huff *h = malloc(sizeof(huff) * 2); u32 o = 0; int last;
	do {
		need(&b); last = (int)take(&b, 1); int type = (int)take(&b, 2);
		if (type == 0) {
			take(&b, b.n & 7); b.p -= b.n / 8 - (b.over > 0 ? mini(b.over, b.n / 8) : 0); b.bits = 0; b.n = 0; b.over = 0; if (b.p + 4 > b.e) goto bad;
			u32 n = (u32)(b.p[0] | b.p[1] << 8); b.p += 4; if (b.p + n > b.e || o + n > out_len) goto bad;
			memcpy(out + o, b.p, n); o += n; b.p += n; continue;
		}
		if (type == 3) goto bad;
		u8 l[320];
		if (type == 1) { for (int i = 0; i < 288; i++) l[i] = i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : 8; huff_make(h, l, 288); memset(l, 5, 30); huff_make(h + 1, l, 30); }
		else {
			int nl = (int)take(&b, 5) + 257, nd = (int)take(&b, 5) + 1, nc = (int)take(&b, 4) + 4, i = 0; memset(l, 0, 19);
			for (int k = 0; k < nc; k++) { need(&b); l[ORD[k]] = (u8)take(&b, 3); }
			huff_make(h, l, 19);
			while (i < nl + nd) {
				need(&b); int s = symbol(&b, h); if (s < 0) goto bad;
				if (s < 16) { l[i++] = (u8)s; continue; }
				int v = 0, r; if (s == 16) { if (!i) goto bad; v = l[i - 1]; r = 3 + (int)take(&b, 2); } else if (s == 17) r = 3 + (int)take(&b, 3); else r = 11 + (int)take(&b, 7);
				if (i + r > nl + nd) goto bad;
				while (r--) l[i++] = (u8)v;
			}
			u8 d[32]; memcpy(d, l + nl, (size_t)nd); huff_make(h, l, nl); huff_make(h + 1, d, nd);
		}
		for (;;) {
			need(&b); if (b.over > 8) goto bad;
			int s = symbol(&b, h);
			if (s < 256) { if (s < 0 || o >= out_len) goto bad; out[o++] = (u8)s; continue; }
			if (s == 256) break;
			s -= 257; if (s > 28) goto bad;
			u32 n = LB[s] + take(&b, LX[s]); need(&b); int t = symbol(&b, h + 1); if (t < 0 || t > 29) goto bad;
			u32 d = DB[t] + take(&b, DX[t]); if (d > o || o + n > out_len) goto bad;
			u8 *w = out + o; const u8 *r = w - d; o += n;
			if (d >= 8) { while (n >= 8) { memcpy(w, r, 8); w += 8; r += 8; n -= 8; } }
			while (n--) *w++ = *r++;
		}
	} while (!last);
	free(h); return (int)o;
bad: free(h); return -1;
}
u8 *load_packed(const char *name, u32 *size)
{
	u32 n; u8 *z = load_all(name, &n); u32 len = rd32(z); u8 *d = big_alloc(len + 16); if (inflate_raw(z + 4, n - 4, d, len) != (int)len) die("%s is damaged", name);
	free(z); if (size) *size = len; return d;
}
