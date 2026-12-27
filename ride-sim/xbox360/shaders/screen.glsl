//@variant lens LENS
//@variant drops LENS DROPS
//@variant ui UI
#include "common.glsl"
//@vs
#ifdef LENS
#include "vs.glsl"
#ifdef DROPS
layout(location = 0) in vec4 a_i; layout(location = 3) out vec3 dr;      // one drop: middle in picture heights, half its width, how much it bends; its place in the drop
#else
layout(location = 0) in vec2 a_p;
#endif
layout(location = 0) out vec4 uv; layout(location = 1) out vec4 way; layout(location = 2) out vec4 grn;
// The picture is a net of 48 x 27 cells; the lens bends its corners. D0..2: rows, this view to the one before, already divided by the lens' width; D3: tan x, tan y, lens alpha, vignette; D4: rc, 1 / tan(rc alpha), grain offset
void main() {
	const float asp = 1.7778;
#ifdef DROPS
	int c = gl_VertexIndex - (gl_VertexIndex / 6) * 6; vec2 k = vec2(c == 1 || c == 2 || c == 4 ? 1.0 : -1.0, c == 2 || c == 4 || c == 5 ? 1.0 : -1.0);
	vec2 a_p = (a_i.xy + k * a_i.z * vec2(1.0, 1.163)) * vec2(1.0 / asp, -1.0); dr = vec3(k, a_i.w + float(gl_InstanceIndex) * 0.0);
#endif
	vec2 p = vec2(a_p.x * asp, -a_p.y); float r = length(p) + 1e-4, x = r * D[3].z, x2 = x * x, f = r / D[4].x; vec2 q = p * (D[4].x * x * (1.0 + x2 * (0.33333 + x2 * (0.13333 + x2 * (0.05397 + x2 * 0.0245)))) / r * D[4].y);
	uv = vec4(q / vec2(2.0 * asp, 2.0) + 0.5, p); vec3 w = vec3(q.x / asp * D[3].x, -q.y * D[3].y, -1.0); way = vec4(dot(D[0].xyz, w), dot(D[1].xyz, w), dot(D[2].xyz, w), 1.0 - D[3].w * f * f * f); vec2 g = vec2(a_p.x * 0.5 + 0.5, 0.5 - a_p.y * 0.5) * vec2(10.0, 5.625); grn = vec4(g + D[4].zw, g * 0.5 + D[4].wz); gl_Position = vec4(a_p, 0.0, 1.0);
}
#else
layout(location = 0) in vec2 a_p; layout(location = 1) in vec2 a_uv; layout(location = 2) in vec4 a_c;
layout(location = 0) out vec2 uv; layout(location = 1) out vec4 c;
layout(std140, binding = 20) uniform VSB { vec4 F[28]; vec4 D[60]; };
void main() { uv = a_uv; c = a_c; gl_Position = vec4(a_p.x * D[0].x - 1.0, 1.0 - a_p.y * D[0].y, 0.0, 1.0); }
#endif
//@ps
layout(location = 0) out vec4 frag;
layout(std140, binding = 21) uniform PSB { vec4 P[32]; vec4 Q[8]; };
#ifdef UI
layout(location = 0) in vec2 uv; layout(location = 1) in vec4 c; layout(binding = 1) uniform sampler2D fontT;
void main() { frag = vec4(c.rgb, c.a * texture(fontT, uv).r); }
#else
layout(location = 0) in vec4 uv; layout(location = 1) in vec4 way; layout(location = 2) in vec4 grn;
layout(binding = 1) uniform sampler2D scrT;
layout(binding = 2) uniform sampler2D depT;
layout(binding = 3) uniform sampler2D grainT;
// Q0: the camera's move seen from the picture before; Q1: size of a pixel, one over it; Q2: depth to distance a and b, shutter, dark; Q3: grain
#ifdef DROPS
layout(location = 3) in vec3 dr;
#endif
void main() {
	vec2 px = Q[1].xy, u = uv.xy;
#ifdef DROPS
	float m = smoothstep(1.0, 0.72, length(dr.xy)), wet = 1.0 - 0.10 * m; u -= dr.xy * vec2(0.28125, 0.5) * (dr.z * m);      // at the rim it is the picture around it
#else
	const float wet = 1.0;
#endif
	// how far this point moved while the shutter was open, no more than 25 pixels; what rides along (alpha 0) does not smear
	vec4 c0 = textureLod(scrT, u, 0.0); vec2 e = px * vec2(1.0, -1.0); float a1 = textureLod(scrT, u - px, 0.0).g, a2 = textureLod(scrT, u + e, 0.0).g, a3 = textureLod(scrT, u - e, 0.0).g, a4 = textureLod(scrT, u + px, 0.0).g, j = texture(grainT, grn.xy).b; vec4 g2 = texture(grainT, grn.zw);
	float z = Q[2].y / (Q[2].x - textureLod(depT, u, 0.0).r); vec3 o = way.xyz * z + Q[0].xyz; vec2 mv = (o.xy / max(-o.z, 0.02) + 0.5 - uv.xy) * (Q[2].z * c0.a), mp = mv * Q[1].zw; float ml = dot(mp, mp), use = step(1.44, ml); mv *= min(1.0, 25.0 * inversesqrt(ml + 0.01));
	// edges are smoothed along their own direction where nothing moves
	float s1 = a1 + a4, s2 = a2 + a3; vec2 t = vec2(a3 + a4 - a1 - a2, a1 + a3 - a2 - a4); float hi = max(max(a1, a2), max(a3, a4)), lo = min(min(a1, a2), min(a3, a4)), on = step(0.03 + hi * 0.10, hi - lo), any = max(on, use); t = clamp(t / (min(abs(t.x), abs(t.y)) + max((s1 + s2) * 0.03, 0.008)), vec2(-6.0), vec2(6.0)) * px * (0.2 * on);
	vec2 st = mix(t, mv / 6.0, use) * any, b = u + st * ((j - 0.5) * use - 2.5), b2 = b + st * 2.0, b4 = b + st * 4.0;
	vec3 c = textureLod(scrT, b, 0.0).rgb + textureLod(scrT, b + st, 0.0).rgb + textureLod(scrT, b2, 0.0).rgb + textureLod(scrT, b2 + st, 0.0).rgb + textureLod(scrT, b4, 0.0).rgb + textureLod(scrT, b4 + st, 0.0).rgb; c = mix(c0.rgb, c * (1.0 / 6.0), any) * (way.w * wet);
	frag = vec4((c + (j + g2.a - 1.0) * Q[3].x * (1.1 - 0.85 * c.g)) * Q[2].w, 1.0);
}
#endif
