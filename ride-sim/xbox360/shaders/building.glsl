//@variant wall
//@variant wall_cut CUT
//@variant wall_inst INST
//@variant far_wall FARW
//@nights
#define LIT
#ifndef INST
#define SH_FAR
#endif
#include "common.glsl"
//@vs
#include "vs.glsl"
layout(location = 0) in vec4 a_p; layout(location = 1) in vec4 a_n; layout(location = 2) in vec4 a_t; layout(location = 3) in vec2 a_uv;
#ifdef INST
layout(location = 4) in vec4 i_a; layout(location = 5) in vec4 i_b;
#endif
#ifdef DARK
layout(binding = 16) uniform sampler2D heightT;
#endif
layout(location = 0) out vec3 wp; layout(location = 1) out vec4 nrm; layout(location = 2) out vec3 tan_; layout(location = 3) out vec3 bit_; layout(location = 4) out vec4 col; layout(location = 5) out vec3 uv; layout(location = 6) out vec4 ns; layout(location = 7) out vec4 k4;
void main() {
	vec3 p = a_p.xyz * D[0].w, n = a_n.xyz; float s = a_p.w < 0.0 ? -1.0 : 1.0;
	vec3 r = normalize(cross(abs(n.y) > 0.9 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0), n)), q = cross(n, r); float a = a_n.w * 3.1415926; vec3 t = cos(a) * r + sin(a) * q;
#ifdef INST
	float c = cos(i_a.w), z = sin(i_a.w); mat3 R = mat3(c, 0.0, -z, 0.0, 1.0, 0.0, z, 0.0, c); p = R * p + i_a.xyz + vec3(gl_InstanceIndex < 0 ? 1.0 : 0.0); n = R * n; t = R * t;
#else
	p += D[0].xyz;
#endif
	float up = sat(n.y), wet = F[8].z * (0.35 + 0.65 * up); wp = p; nrm = vec4(n, 1.0); tan_ = t; bit_ = cross(n, t) * -s; uv = vec3(a_uv, floor(abs(a_p.w) * 32.0 + 0.5) - 1.0);
	// noise places; then dirt from the start, dirt from rain, how wet, how much moss
	col = vec4(a_t.rgb * a_t.rgb * 1.35, mix(0.55, 1.0, a_t.a)); ns = vec4(dot(p.xz, vec2(n.z, -n.x)) * 2.3, p.y * 0.25, p.xz * 0.35 + p.y * 0.2) / 32.0; k4 = vec4((1.0 - a_t.a) * 0.405, 0.099 * (1.0 - up), wet, 0.7 * step(abs(uv.z - 8.0), 0.5));
#ifdef DARK
	nrm.w = exp2(-max(p.y - F[8].x - F[8].y * textureLod(heightT, (p.xz + 2048.5) / 4096.0, 0.0).r - 6.0, 0.0) * 0.33);
#endif
	light(p, p + n * 0.06); gl_Position = project(p);
}
//@ps
#include "ps.glsl"
layout(location = 0) in vec3 wp; layout(location = 1) in vec4 nrm; layout(location = 2) in vec3 tan_; layout(location = 3) in vec3 bit_; layout(location = 4) in vec4 col; layout(location = 5) in vec3 uv; layout(location = 6) in vec4 ns; layout(location = 7) in vec4 k4;
layout(binding = 1) uniform sampler2D noiseT;
layout(binding = 2) uniform sampler2D colT;
#ifndef FARW
layout(binding = 3) uniform sampler2D nrmT;
#endif
void main() {
#ifdef FARW
	// 32 surfaces in one sheet, each 64 texels with a wrapped rim of 32
	vec2 dx = dFdx(uv.xy) * 64.0, dy = dFdy(uv.xy) * 64.0; float lod = clamp(0.5 * log2(max(dot(dx, dx), dot(dy, dy)) + 1e-6), 0.0, 5.0), row = floor(uv.z / 8.0); vec4 a = textureLod(colT, (vec2(uv.z - row * 8.0, row) * 128.0 + 32.0 + fract(uv.xy) * 64.0) / vec2(1024.0, 512.0), lod), t = vec4(0.5, 0.5, 0.75, 0.9);
#else
	vec4 a = texture(colT, uv.xy), t = texture(nrmT, uv.xy, 0.6).agrb;
#endif
#ifdef CUT
	if (a.a < 0.45) discard;
#endif
	// rain streaks under edges, dirt near the ground, moss on shaded roofs
	float st = texture(noiseT, ns.xy).g, bl = texture(noiseT, ns.zw).g; vec3 v = normalize(CAM - wp), n = normalize(nrm.xyz);
	vec3 c = a.rgb * a.rgb * col.rgb; c *= (1.0 - k4.x - k4.y * RAMP(0.55, 0.95, st)) * (0.88 + 0.24 * bl); c *= 1.0 - vec3(0.38, 0.34, 0.50) * (RAMP(0.55, 0.9, bl) * k4.w);
#ifndef FARW
	vec2 q = t.xy * 2.0 - 1.0; n = normalize(n + (tan_ * q.x + bit_ * q.y));
#endif
#ifdef CUT
	n *= gl_FrontFacing ? 1.0 : -1.0;
#endif
	float ro = t.z; c *= 1.0 - 0.38 * k4.z * RAMP(0.35, 0.8, ro); ro = mix(ro, 0.22 + 0.25 * ro, k4.z * 0.8);
#ifdef DARK
	vec3 glow = c * (1.8 * NIGHT * EXPO * step(abs(uv.z - 25.0), 0.5));
#else
	const vec3 glow = vec3(0.0);
#endif
	frag = vec4(surface(c, 0.0, n, ro, t.w * col.a, 0.45, wp, v, shadow(), glow, nrm.w), 1.0);
}
