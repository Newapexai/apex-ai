//@variant leaf LEAF
//@variant bark
//@nights
#define LIT
#include "common.glsl"
//@vs
#include "vs.glsl"
#include "sway.glsl"
layout(location = 0) in vec4 a_p; layout(location = 1) in vec4 a_n; layout(location = 2) in vec2 a_uv; layout(location = 3) in vec4 a_c;
layout(location = 4) in vec4 i_a; layout(location = 5) in vec4 i_b;      // place and size; turn, two random numbers (the first below 0 means white-washed)
layout(location = 0) out vec3 wp; layout(location = 1) out vec4 nrm; layout(location = 2) out vec4 uv; layout(location = 3) out vec4 ins;
void main() {
	vec3 p = sway(a_p.xyz * D[0].x, a_c.g, i_b.z * 6.28, i_a.xyz) * i_a.w; vec2 r = i_b.xy; float d = distance(i_a.xz, LOD), keep = smoothstep(D[0].y - D[0].w, D[0].y, d + D[1].x) * (1.0 - smoothstep(D[0].z - D[0].w, D[0].z, d)) + float(gl_InstanceIndex) * 0.0;
	vec3 w = vec3(r.x * p.x + r.y * p.z, p.y, r.x * p.z - r.y * p.x) + i_a.xyz, n = vec3(r.x * a_n.x + r.y * a_n.z, a_n.y, r.x * a_n.z - r.y * a_n.x);
	wp = w; nrm = vec4(n, a_c.r); uv = vec4(a_uv * 16.0, p.y, keep); float a = abs(i_b.z), b = i_b.w; light(w, w + SUN * 0.15); gl_Position = keep <= 0.0 ? GONE : project(w);
#ifdef LEAF
	ins = vec4(0.963 + 0.336 * vec3(b, b * 0.75 + 0.12, a * 0.6), 0.0);
#else
	ins = vec4(0.85 + 0.3 * b, step(i_b.z, 0.0), 0.0, 0.0);
#endif
}
//@ps
#include "ps.glsl"
layout(location = 0) in vec3 wp; layout(location = 1) in vec4 nrm; layout(location = 2) in vec4 uv; layout(location = 3) in vec4 ins;
layout(binding = 1) uniform sampler2D colT;
layout(binding = 2) uniform sampler2D nrmT;
layout(binding = 3) uniform sampler2D noiseT;
void main() {
	float dn = texture(noiseT, gl_FragCoord.xy * (1.0 / 256.0)).b; vec4 a = texture(colT, uv.xy);
#ifdef LEAF
	if (min(a.a - 0.42, uv.w - dn * 0.98 - 0.01) < 0.0) discard;
#else
	if (uv.w < dn * 0.98 + 0.01) discard;
#endif
	vec3 v = normalize(CAM - wp), N = nrm.xyz; float ao = nrm.w; vec4 t = texture(nrmT, uv.xy).agrb; vec2 s = t.xy * 2.0 - 1.0; vec3 c = a.rgb * a.rgb; float sh = shadow();
#ifdef LEAF
	N *= gl_FrontFacing ? 1.0 : -1.0; vec3 n = normalize(N + vec3(-v.z, 0.0, v.x) * (s.x * 1.15) - vec3(0.0, s.y * 1.15, 0.0)); c *= ins.rgb;
	vec3 back = c * vec3(0.95, 1.05, 0.40) * LCOL * (0.60 * t.z * ao * sat(-dot(n, LDIR)) * sh);
	frag = vec4(surface(c, 0.0, n, 0.58 - 0.28 * WET, ao, 0.22 * ao, wp, v, sh, back, 0.6), 1.0);
#else
	c *= ins.x; float w4 = texture(noiseT, uv.xy * vec2(30.0, 14.0) / 32.0).g, w = ins.y * (1.0 - RAMP(1.12, 1.18, uv.z + w4 * 0.10 - 0.05)) * RAMP(0.18, 0.42, w4 * 0.6 + a.g * 0.6 + 0.1);
	c = mix(c, vec3(0.74, 0.74, 0.70) * (0.7 + 0.35 * a.g), w); vec3 n = normalize(N + vec3(N.z, 0.0, -N.x) * s.x - vec3(0.0, s.y, 0.0));
	frag = vec4(surface(c * (1.0 - 0.4 * WET), 0.0, n, mix(t.z, 0.45, WET), t.w * ao, 0.35, wp, v, sh, vec3(0.0), 0.7), 1.0);
#endif
}
