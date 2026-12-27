//@variant land LAND
//@variant far_box BOX
//@variant sign SIGN
//@variant lamp_head LAMPH
//@nights
#define LIT
#define METAL
#include "common.glsl"
//@vs
#include "vs.glsl"
#ifdef LAND
layout(location = 0) in vec3 a_p; layout(location = 1) in vec4 a_n;
#else
#ifdef BOX
layout(location = 0) in vec4 a_p; layout(location = 1) in vec4 a_n; layout(location = 2) in vec4 i_a; layout(location = 3) in vec4 i_b;      // x y z turn; size and a random number
#else
layout(location = 0) in vec4 a_p; layout(location = 1) in vec4 a_n; layout(location = 3) in vec2 a_uv; layout(location = 4) in vec4 i_a; layout(location = 5) in vec4 i_b;
#endif
#endif
layout(location = 0) out vec3 wp; layout(location = 1) out vec4 nrm; layout(location = 2) out vec4 uv; layout(location = 3) out vec4 x4;
void main() {
	uv = vec4(0.0); x4 = vec4(0.0); vec3 p, n = a_n.xyz;
#ifdef LAND
	p = a_p;
#else
	float c = cos(i_a.w), s = sin(i_a.w); p = a_p.xyz;
#ifdef BOX
	vec3 q = (a_p.xyz * 0.5 + vec3(0.0, 0.5, 0.0)) * i_b.xyz; uv = vec4((a_p.xyz * 0.5 + 0.5) * i_b.xyz, fract(i_a.x * 0.137)); x4 = vec4(n, i_b.w); p = q;
#else
	p *= D[0].w; uv = vec4(a_uv, floor(abs(a_p.w) * 32.0 + 0.5) - 1.0, 0.0); x4 = i_b;
#endif
	p = vec3(c * p.x + s * p.z, p.y, c * p.z - s * p.x) + i_a.xyz + vec3(gl_InstanceIndex < 0 ? 1.0 : 0.0); n = vec3(c * n.x + s * n.z, n.y, c * n.z - s * n.x);
#endif
	wp = p; nrm = vec4(n, 1.0); light(p, p); gl_Position = project(p);
}
//@ps
#include "ps.glsl"
layout(location = 0) in vec3 wp; layout(location = 1) in vec4 nrm; layout(location = 2) in vec4 uv; layout(location = 3) in vec4 x4;
layout(binding = 1) uniform sampler2D noiseT;
#ifdef LAND
layout(binding = 2) uniform sampler2D colT;
#endif
#ifdef SIGN
layout(binding = 2) uniform sampler2D colT;
layout(binding = 3) uniform sampler2D nameT;
#endif
void main() {
	vec3 v = CAM - wp; float d = length(v), sh = 1.0; v /= d; vec3 n = normalize(nrm.xyz), c, glow = vec3(0.0); float ro = 0.9, me = 0.0, sp = 0.15, ao = 1.0;
#ifdef LAND
	c = texture(colT, (wp.xz + 6144.0) / 12288.0).rgb; c *= c; c = mix(vec3(dot(c, vec3(0.3, 0.6, 0.1))), c, 0.85) * 0.62 * (0.8 + 0.4 * texture(noiseT, wp.xz * 0.06 / 32.0).g);
#endif
#ifdef BOX
	float g = 0.42 + 0.30 * x4.w; c = g * vec3(1.0, 0.95, 0.86); c *= c; vec2 q = vec2(abs(x4.x) > 0.5 ? uv.z : uv.x, uv.y) / vec2(3.1, 2.85), f = fract(q); float gl = step(0.25, f.x) * step(f.x, 0.75) * step(0.3, f.y) * step(f.y, 0.82); gl = mix(gl, 0.26, smoothstep(500.0, 1500.0, d)) * step(abs(x4.y), 0.5);
	vec3 roof = uv.y > 9.0 ? vec3(0.16) : mix(vec3(0.20, 0.09, 0.06), vec3(0.22, 0.21, 0.20), step(0.5, uv.w)); c = mix(mix(c, vec3(0.05, 0.06, 0.07), gl), roof, step(0.5, abs(x4.y))); glow = vec3(1.0, 0.66, 0.36) * (gl * NIGHT * step(0.68, hash12(floor(q) + uv.w * 91.0)) * 0.9 * EXPO); ro = mix(0.85, 0.35, gl);
#endif
#ifdef SIGN
	float k = uv.z, dirt = texture(noiseT, uv.xy * 2.8 + x4.y).b * texture(noiseT, uv.xy * 0.72 + x4.y).b, idx = floor(x4.x + 0.5); vec4 a = texture(colT, uv.xy), m = texture(nameT, vec2((idx - floor(idx * 0.5) * 2.0 + uv.x) * 0.5, (floor(idx * 0.5) + uv.y) / 128.0)); a = mix(a, vec4(m.rgb, 1.0), step(abs(k - 2.0), 0.5)); if (a.a + step(2.5, k) < 0.5) discard;
	c = a.rgb * a.rgb * (0.86 - 0.35 * dirt); ro = 0.38 + 0.3 * dirt; sp = 0.5; float kb = step(abs(k - 1.0), 0.5); c = mix(c, vec3(0.33, 0.34, 0.35) * (1.0 - 0.4 * dirt), kb); me = 0.6 * kb;
	float w = (uv.y - 0.25) * 12.0, row = floor(w), t = fract((TIME + x4.y * 40.0) / 44.0) * 44.0, lit = t < 20.0 ? 2.0 : (t < 23.0 ? 1.0 : (t < 42.0 ? 0.0 : 1.0)); vec2 q = vec2((uv.x - 0.875) * 8.0, fract(w)) - 0.5; float disc = smoothstep(0.40, 0.36, length(q)), sg = step(2.5, k); vec3 kc = row < 0.5 ? vec3(1.0, 0.07, 0.04) : (row < 1.5 ? vec3(1.0, 0.50, 0.05) : vec3(0.05, 0.95, 0.45));
	c = mix(c, mix(vec3(0.02), kc * 0.12, disc), sg); glow = kc * (sg * disc * step(abs(row - lit), 0.4) * mix(5.0, 2.2, NIGHT) * EXPO); sh = shadow();
#ifdef DARK
	{ vec3 l = P[9].xyz - wp; float ld = length(l); l /= ld; float co = -dot(l, P[10].xyz); glow += c * P[11].rgb * (sat(1.0 - ld * 0.012) * smoothstep(0.75, 1.0, co) * 0.55 * (1.0 - kb)); }      // sheeting throws the headlight back to the rider
#endif
#endif
#ifdef LAMPH
	vec2 q = abs(uv.xy - 0.5) * 2.0; float m = smoothstep(1.0, 0.8, max(q.x, q.y)); c = vec3(0.55) * m + 0.05; ro = 0.3; glow = mix(vec3(1.0, 0.90, 0.74), vec3(1.0, 0.56, 0.20), step(0.5, x4.z)) * (m * NIGHT * step(0.06, x4.y) * 9.0 * EXPO);
#endif
	frag = vec4(surface(c, me, n, ro, ao, sp, wp, v, sh, glow, 1.0), 1.0);
}
