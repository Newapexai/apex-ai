//@variant terrain_open NEAR
//@variant terrain_road NEAR PAVED
//@variant terrain_track NEAR TRACK
//@variant terrain_both NEAR PAVED TRACK LEAN
//@variant terrain_mid MID
//@variant terrain_far FAR
//@nights
#define LIT
#ifdef NEAR
#define SH_NEAR
#define TAIL
#else
#define SH_FAR
#endif
#include "common.glsl"
//@vs
#include "vs.glsl"
layout(location = 0) in vec2 a_g;
layout(binding = 16) uniform sampler2D heightT;
#ifndef FAR
layout(binding = 17) uniform sampler2D tileT;
layout(binding = 29) uniform sampler2D noiseT;
#endif
layout(location = 0) out vec4 wp; layout(location = 1) out vec4 nd;
#ifdef NEAR
layout(location = 2) out vec4 uv; layout(location = 3) out vec4 tw; layout(location = 4) out vec4 low; layout(location = 5) out vec4 big;
#endif
float h_at(vec2 q) { return F[8].x + F[8].y * textureLod(heightT, (q + 2048.5) / 4096.0, 0.0).r; }
void main() {
	// D0: corner x z, size, range; D1: tile corner x z, 1 with a tile, grid step
	vec2 g = floor(a_g * 32.0 + 0.5) / 32.0, xz = D[0].xy + g * D[0].z; float d = distance(xz, LOD), m = sat((d / D[0].w - 0.72) / 0.24); xz -= fract(g * 16.0) * 2.0 / 32.0 * D[0].z * m;
	float h = h_at(xz), e = D[1].w;
	vec3 n = normalize(vec3(h_at(xz - vec2(e, 0.0)) - h_at(xz + vec2(e, 0.0)), 2.0 * e, h_at(xz - vec2(0.0, e)) - h_at(xz + vec2(0.0, e))));
#ifndef FAR
	float mf = 1.0 - smoothstep(110.0, 150.0, d); vec2 tu = ((xz - D[1].xy) / 128.0 * 508.0 + 2.0) / 512.0; vec4 t = textureLod(tileT, tu, 0.0); vec2 q = (t.rg * 255.0 - 128.0) * 0.025;
	float off = mix(1.0, (1.0 - smoothstep(-0.2, 0.15, q.x)) * (1.0 - smoothstep(-0.2, 0.2, q.y)), D[1].z);
	h += mf * ((t.b * 0.30 - 0.13) * D[1].z + (textureLod(noiseT, xz / 16.0, 0.0).a - 0.5) * 0.07 * off);
#endif
#ifdef NEAR
	// Slow noise and everything that follows from it alone is worked out here, at every corner of the net (half a metre to a metre apart)
	vec2 r = xz - D[0].xy; float b = textureLod(noiseT, xz / 178.0, 0.0).r; float m5 = textureLod(noiseT, xz / 103.0, 0.0).g - 0.5; uv = vec4(r / 2.0, fract(D[0].xy / 3.0) + r / 3.0); tw = vec4(tu, (xz + 2048.0) / 4096.0);
	low = m5 * vec4(0.25, 0.8, 0.75, 1.3333) + vec4(0.63 + 0.7 * b, -0.5, -0.75, -1.1667); big = vec4(m5, sqrt(0.82 + 0.36 * b), fract(D[0].xy / 47.4) + r / 47.4);
#else
	float b = d;
#endif
	wp = vec4(xz.x, h, xz.y, d); nd = vec4(n, b); light(wp.xyz, wp.xyz + n * 0.03); gl_Position = project(wp.xyz);
}
//@ps
#include "ps.glsl"
layout(location = 0) in vec4 wp; layout(location = 1) in vec4 nd;
layout(binding = 1) uniform sampler2D noiseT;
layout(binding = 2) uniform sampler2D coverT;
layout(binding = 3) uniform sampler2D tintT;
layout(binding = 4) uniform sampler2D grassA;
layout(binding = 5) uniform sampler2D meadowA;
layout(binding = 6) uniform sampler2D extraA;      // forest floor or ploughed soil, whichever this piece of land has
layout(binding = 7) uniform sampler2D dirtA;
#ifdef NEAR
layout(location = 2) in vec4 uv; layout(location = 3) in vec4 tw; layout(location = 4) in vec4 low; layout(location = 5) in vec4 big;
layout(binding = 8) uniform sampler2D grassN;
layout(binding = 9) uniform sampler2D extraN;
layout(binding = 10) uniform sampler2D dirtN;
layout(binding = 17) uniform sampler2D tileT;
layout(binding = 18) uniform sampler2D infoT;
layout(binding = 19) uniform sampler2D newA;
layout(binding = 22) uniform sampler2D newN;
layout(binding = 23) uniform sampler2D oldA;
layout(binding = 25) uniform sampler2D gravelA;
layout(binding = 26) uniform sampler2D gravelN;
layout(binding = 27) uniform sampler2D pavA;
layout(binding = 28) uniform sampler2D pavN;
// how much of a layer shows: its weight, and at the edges whichever stands higher. h is how far it stands above the one below
vec4 edge(vec4 w, vec4 h) { return sat((w - w * w) * h * 12.8 + w * 4.0 - 1.5); }
vec2 edge(vec2 w, vec2 h) { return sat((w - w * w) * h * 12.8 + w * 4.0 - 1.5); }
void main() {
	// every texture first: the chip fetches them together, and waits once instead of thirty times
	float k = nd.w * 3.5, i = floor(k), m5 = big.x, sb = big.y; vec2 u = uv.xy, o1 = u + floor(k + 0.5) * vec2(0.37, 0.71), o2 = u + i * vec2(0.53, 0.29) + 0.41;
	vec4 cov = texture(coverT, tw.zw), g = texture(tileT, tw.xy), m = texture(grassA, o1), mb = texture(meadowA, u + 0.3), dx = texture(extraA, u), dd = texture(dirtA, uv.zw), nn = texture(grassN, u).agrb, dn = texture(dirtN, uv.zw).agrb;
#ifndef LEAN
	vec4 m2 = texture(grassA, o2), xn = texture(extraN, u).agrb;
#else
#define xn dn      // both at once would not fit the chip's registers
#endif
	vec3 inf = texture(infoT, tw.zw).rgb, tn3 = texture(tintT, tw.zw).rgb; float f5 = texture(noiseT, big.zw).b - 0.5;
#ifdef PAVED
	vec4 a = texture(newA, u), b = texture(oldA, u * 0.85), an = texture(newN, u).agrb;
#endif
#ifdef TRACK
	vec4 ga = texture(gravelA, u), gn = texture(gravelN, u).agrb, pa = texture(pavA, u * 1.1), pn = texture(pavN, u * 1.1).agrb;
#endif
#if defined(PAVED) || defined(TRACK)
	vec2 ms = (vec2(g.b) - vec2(texture(tileT, tw.xy + vec2(1.0 / 512.0, 0.0)).b, texture(tileT, tw.xy + vec2(0.0, 1.0 / 512.0)).b)) * (0.357 - 0.357 * RAMP(45.0, 70.0, wp.w));
#else
	vec2 ms = vec2(0.0);
#endif
	float sh = shadow();
	// distance past the road's edge and past the path's, height of kerbs and holes, distance from the middle
	g = g * vec4(6.375, 6.375, 0.30, 8.16) - vec4(3.2, 3.2, 0.13, 0.0); 
#ifndef LEAN
	m = mix(m2, m, RAMP(0.35, 0.65, abs((k - i) * 2.0 - 1.0)));
#endif
	float s5 = m.a - 0.5, earth = sat(2.1667 - 3.3333 * inf.b), q = inf.r, wf = cov.r, kerb = RAMP(0.03, 0.09, g.z) * step(g.x, 0.0), wt = 0.0, pud = 0.0, hard = 0.0;
	vec4 W = sat(cov.agrr * vec4(-1.1, 2.0, 2.5, 0.0) + vec4(0.0, 0.0, 0.0, inf.g * 3.3333) + low);      // dry meadow, field, forest, gravel
	float worn = max(cov.b * 0.75, (1.0 - RAMP(0.1, 1.3, 1.1 * m5 - max(g.x, g.y))) * (1.0 - kerb)) + m5 * 0.45;
#ifdef TRACK
	float wu = sat((g.y + mix(m5 * 0.25 + f5 * 0.14, m5 * 0.55 + f5 * 0.42 + s5 * 0.22, earth)) * mix(2.94, 1.25, earth) + 0.52);
#else
	const float wu = 0.0;
#endif
	// ---- open ground. The colour of the aerial picture belongs to the plants, not to bare soil. Colours here are square roots until the end
	vec4 H = edge(vec4(W.x, max(W.y, W.z), RAMP(0.3, 0.95, worn) * 0.95, wu), vec4(mb.a, dx.a, dd.a, dd.a) - m.a);
	m = mix(m, mb, H.x); m = mix(m, dx, H.y); nn = mix(nn, xn, H.y); m.rgb *= ((tn3 * inversesqrt(dot(tn3 * tn3, vec3(0.3, 0.6, 0.1)) + 0.01) - 1.0) * (0.55 - 0.385 * wf) + 1.0) * sb;
	dd.rgb *= sb - 0.13 * wf; m = mix(m, dd, H.z); nn = mix(nn, dn, H.z);
	// ---- gravel, earth tracks, pavements
#ifdef TRACK
	{
		float pv = sat(inf.b * 10.0 - 4.5), e = g.w * 3.846 - 3.0, rut = sat(1.0 - e * e * 0.8); vec2 K = edge(vec2(W.w * (1.0 - 0.55 * rut), RAMP(-0.05, 0.30, f5 * 0.55 + m5 * 0.45) * 0.62 * wf * (1.0 - 0.8 * rut)), vec2(ga.a, dx.a) - dd.a);
		ga = mix(dd, ga, K.x); gn = mix(dn, gn, K.x); ga = mix(ga, dx, K.y); gn = mix(gn, xn, K.y); ga.rgb *= 1.0 - 0.09 * rut; pa.rgb *= 1.0 + 0.1 * m5; ga = mix(ga, pa, pv); gn = mix(gn, pn, pv);
		H.w *= 1.0 - 0.85 * (1.0 - RAMP(0.15, 0.55, g.w)) * RAMP(1.0, 1.2, g.y + g.w) * (1.0 - W.w * 0.7) * RAMP(-0.15, 0.1, m5) * (1.0 - pv); m = mix(m, ga, H.w); nn = mix(nn, gn, H.w); hard = H.w * 0.9;
	}
#endif
	// ---- asphalt
#ifdef PAVED
	{
		vec2 K = edge(vec2(sat(1.0 - 2.0 * q + nd.w), sat((g.x + (f5 * 0.10 + s5 * 0.06) * (1.0 - q)) * 0.5 / clamp(wp.w * 0.004, 0.02, 0.6) + 0.5)), vec2((b.a - a.a) * 0.7, a.a - m.a)); a = mix(a * vec4(0.894, 0.894, 0.894, 1.0), b * vec4(1.086, 1.077, 1.054, 1.0), K.x); a.rgb = a.rgb * 0.75 + dot(a.rgb, vec3(0.0833));
		vec2 e = g.ww * 2.94 - vec2(2.5, 7.2); float lane = dot(sat(1.0 - e * e * 0.8), vec2(1.0)); an.z *= 1.0 - 0.084 * lane; a.rgb = mix(a.rgb * (1.0 + 0.03 * lane + 0.05 * m5), vec3(0.5385, 0.495, 0.430), (1.0 - RAMP(0.0, 0.75, g.x + 0.9 * m5)) * (0.75 - 0.5 * q) * (0.465 + 0.27 * f5));
		float hole = RAMP(-0.018, -0.036, g.z) * step(0.05, g.x); a = mix(a, dd * vec4(0.70, 0.68, 0.65, 1.0), hole); an = mix(an, dn * vec4(1.0, 1.0, 1.0, 0.65), hole);
		m = mix(m, a, K.y); nn = mix(nn, an, K.y); nn.w *= 1.0 - 0.25 * (1.0 - RAMP(0.0, 0.25, abs(g.x + 0.03))) * (1.0 - q); hard = max(hard, K.y);
	}
#endif
	vec3 alb = m.rgb * m.rgb; float ro = nn.z; vec2 tn = nn.xy * 2.0 - 1.0;
	// ---- water
#ifdef WETV
	{
		wt = WET * (0.75 + 0.25 * hard); pud = hard * RAMP(0.0, 0.008, (1.0 - m.a) * 0.006 - g.z - 0.006 + (nd.w - 0.52) * 0.05 * hard - 0.06 + 0.064 * PUD) * step(0.02, PUD) * (1.0 - kerb);
		alb *= mix(mix(1.0, mix(0.74, 0.47, hard), wt), 0.27, pud); ro = mix(mix(ro, mix(0.62, 0.24, hard * (0.55 + 0.45 * m.a)), wt * 0.92), 0.03, pud); tn *= (1.0 - 0.45 * wt * hard) * (1.0 - pud); ms *= 1.0 - pud;
		vec2 r = uv.xy * 10.0, c = floor(r), h = hash22(c), o = fract(r) - 0.5 - (h - 0.5) * 0.5; float ph = fract(TIME * (0.9 + h.x * 0.5) + h.y), l = length(o), w = l - ph * 0.5, s = clamp(w * 9.0, -1.0, 1.0); tn += o / max(l, 0.01) * (s * (1.0 - s * s) * 2.6 * (1.0 - ph) * step(l, 0.5)) * RAIN * (pud * 0.35 + 0.05 * wt * hard) * (1.0 - sat(wp.w / 35.0));
	}
#endif
	vec3 n = normalize(nd.xyz + vec3(ms.x + tn.x, 0.0, ms.y + tn.y)); frag = vec4(surface(alb, 0.0, n, ro, mix(nn.w, 1.0, pud) * (1.0 - 0.28 * wf * (1.0 - hard)), 0.4 + 0.1 * pud, wp.xyz, normalize(CAM - wp.xyz), sh, vec3(0.0), 1.0), 1.0);
}
#else
layout(binding = 8) uniform sampler2D roadsT;
layout(binding = 9) uniform sampler2D oldA;
layout(binding = 10) uniform sampler2D infoT;
#ifdef MID
layout(binding = 17) uniform sampler2D tileT;
#endif
void main() {
	vec2 p = wp.xz, w1 = p * (1.0 / 4096.0) + 0.5; vec4 cov = texture(coverT, w1), m = texture(grassA, p / 2.0), mb = texture(meadowA, p / 2.0 + 0.3), dx = texture(extraA, p / 2.25), dd = texture(dirtA, p / 3.0), a = texture(oldA, p / 2.35); vec3 inf = texture(infoT, w1).rgb, tn3 = texture(tintT, w1).rgb, far = texture(roadsT, w1).rgb; float b = texture(noiseT, p / 178.0).r, m5 = texture(noiseT, p / 103.0).g - 0.5, sh = shadow();
	float dp = -3.2, du = -3.2, wr = far.r, wu = max(far.g, far.b), near = 0.0, earth = sat(2.1667 - 3.3333 * inf.b), wf = cov.r, sb = 0.905 + 0.18 * b, q = inf.r;
#ifdef MID
	{ vec4 g = texture(tileT, ((p - Q[0].xy) / 128.0 * 508.0 + 2.0) / 512.0) * 6.375 - 3.2; near = Q[0].z * (1.0 - RAMP(110.0, 150.0, nd.w)); dp = mix(-3.2, g.x, near); du = mix(-3.2, g.y, near); wr = mix(wr, sat(g.x * 0.5 / clamp(nd.w * 0.004, 0.02, 0.6) + 0.5), near); wu = mix(wu, RAMP(-0.3, 0.3, g.y + m5 * 0.4), near); }
#endif
	vec3 W = sat(cov.agr * vec3(-1.1, 2.0, 2.5) + m5 * vec3(0.25, 0.8, 0.75) + vec3(0.63 + 0.7 * b, -0.5, -0.75)); float worn = max(cov.b * 0.75, (1.0 - RAMP(0.1, 1.3, 1.1 * m5 - max(dp, du))) * near) + m5 * 0.45;
	m = mix(mix(m, mb, W.x), dx, max(W.y, W.z)); m.rgb *= ((tn3 * inversesqrt(dot(tn3 * tn3, vec3(0.3, 0.6, 0.1)) + 0.01) - 1.0) * (0.55 - 0.385 * wf) + 1.0) * sb; dd.rgb *= sb - 0.13 * wf; m = mix(m, dd, RAMP(0.3, 0.95, worn) * 0.95);
	m = mix(m, mix(dd, vec4(0.60, 0.59, 0.57, 0.5), 1.0 - earth), wu); a.rgb *= mix(vec3(1.086, 1.077, 1.054), vec3(0.94), q); m = mix(m, a, wr);
	float hard = max(wr, wu * 0.9), wt = WET * (0.75 + 0.25 * hard); vec3 alb = m.rgb * m.rgb * mix(1.0, mix(0.74, 0.47, hard), wt); float ro = mix(mix(0.8, 0.72, wr), mix(0.62, 0.24, hard * (0.55 + 0.45 * m.a)), wt * 0.92);
	frag = vec4(surface(alb, 0.0, normalize(nd.xyz), ro, 0.9 * (1.0 - 0.28 * wf * (1.0 - hard)), 0.4, wp.xyz, normalize(CAM - wp.xyz), sh, vec3(0.0), 1.0), 1.0);
}
#endif
