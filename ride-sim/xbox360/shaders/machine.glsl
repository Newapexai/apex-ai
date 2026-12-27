//@variant part
//@variant dash DASH
//@variant limb LIMB SOFT
//@variant hand HAND SOFT
//@nights
#define LIT
#define METAL
#define SH_NEAR
#define TAIL
#include "common.glsl"
//@vs
#include "vs.glsl"
layout(location = 0) in vec4 a_p; layout(location = 1) in vec4 a_n; layout(location = 2) in vec4 a_c; layout(location = 3) in vec4 a_m; layout(location = 4) in vec2 a_uv;
#ifdef LIMB
layout(location = 5) in vec4 a_t;
#endif
#ifdef HAND
layout(location = 5) in vec4 a_b; layout(location = 6) in vec4 a_w;
#endif
#include "pose.glsl"
layout(location = 0) out vec3 wp; layout(location = 1) out vec4 nrm; layout(location = 2) out vec3 T; layout(location = 3) out vec3 B; layout(location = 4) out vec4 col; layout(location = 5) out vec4 mat; layout(location = 6) out vec2 uv;
#ifndef SOFT
layout(location = 7) out vec3 glo;
#endif
void main() {
	vec3 n = a_n.xyz, t = a_n.w < -0.5 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0), b = abs(a_n.w) > 0.5 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0), p = pose(a_p.xyz * D[3].x, n, t, b);
	vec3 w = vec3(dot(D[0], vec4(p, 1.0)), dot(D[1], vec4(p, 1.0)), dot(D[2], vec4(p, 1.0))); n = vec3(dot(D[0].xyz, n), dot(D[1].xyz, n), dot(D[2].xyz, n)); wp = w; nrm = vec4(n, a_m.z);
	T = vec3(dot(D[0].xyz, t), dot(D[1].xyz, t), dot(D[2].xyz, t)); B = vec3(dot(D[0].xyz, b), dot(D[1].xyz, b), dot(D[2].xyz, b)); float k = floor(a_p.w * 8.0 + 0.5), cloth = step(6.5, k);
	// D56: paint; D57: lamp and brake, already exposed. Dust: thicker near the ground and on top; the parts that shine have none
	col = vec4(abs(k - 1.0) < 0.5 ? D[56].rgb : a_c.rgb * a_c.rgb, a_c.a); uv = a_uv * 32.0; float y = w.y - D[3].y, wet = F[8].z;
	mat = vec4(a_m.xy, max(0.13 * (1.0 - wet * 0.7) * (0.25 + 0.75 * smoothstep(0.75, 0.10, y)) * (0.35 + 0.65 * max(n.y, 0.0)), a_m.w * 0.10 * (1.0 - wet * 0.8)) * (step(k, 1.5) + cloth), cloth * 0.47);
#ifndef SOFT
	glo = abs(k - 3.0) < 0.5 ? vec3(14.0, 13.58, 12.88) * D[57].x : (abs(k - 4.0) < 0.5 ? vec3(1.0, 0.03, 0.02) * D[57].y : (abs(k - 5.0) < 0.5 ? vec3(0.57, 3.1, 5.7) * D[57].x : (abs(k - 6.0) < 0.5 ? vec3(0.07, 0.025, 0.0014) * D[57].z : vec3(0.0))));
#endif
	light(w, w + n * 0.012);
#ifdef DASH
	// the display lies on its casing, which cut through it: nearer by some millimetres along the line of sight, its place on the picture stays the same
	vec3 e = CAM - w; w += e * (0.002 + 0.003 / max(length(e), 0.1));
#endif
	gl_Position = project(w);
}
//@ps
#include "ps.glsl"
layout(location = 0) in vec3 wp; layout(location = 1) in vec4 nrm; layout(location = 2) in vec3 T; layout(location = 3) in vec3 B; layout(location = 4) in vec4 col; layout(location = 5) in vec4 mat; layout(location = 6) in vec2 uv;
#ifndef SOFT
layout(location = 7) in vec3 glo;
#endif
layout(binding = 1) uniform sampler2D detT;      // or the display
layout(binding = 2) uniform sampler2D noiseT;
void main() {
	vec3 v = normalize(CAM - wp), n0 = normalize(nrm.xyz); float ao = nrm.w;
#ifdef DASH
	vec2 dq = uv * (1.0 / 32.0), da = dFdx(dq) * 0.33, db = dFdy(dq) * 0.33;      // the display has one size only: nine places in each pixel keep its thin digits whole
	vec3 t = (texture(detT, dq).rgb + texture(detT, dq + da).rgb + texture(detT, dq - da).rgb + texture(detT, dq + db).rgb + texture(detT, dq - db).rgb + texture(detT, dq + da + db).rgb + texture(detT, dq + da - db).rgb + texture(detT, dq - da + db).rgb + texture(detT, dq - da - db).rgb) * (1.0 / 9.0), n = n0, c = vec3(0.004), glow = t * t * (3.2 * EXPO); float ro = 0.08, me = 0.0;
#else
	// Q0: strength of the detail twice, once
	vec4 t = texture(detT, uv); float dust = mat.z * RAMP(0.25, 0.8, t.r * 0.5 + texture(noiseT, uv * 0.09).b * 0.6); vec2 s = t.ag * Q[0].x - Q[0].y; vec3 n = normalize(n0 + T * s.x + B * s.y);
	vec3 c = mix(col.rgb * (0.88 + 0.24 * t.r), vec3(0.20, 0.165, 0.125), dust * 0.65); float ro = mix(clamp(col.a - 0.15 + t.b * 0.30, 0.03, 1.0), 0.9, dust * 0.8), me = mat.x * (1.0 - dust * 0.8); ro = mix(ro, max(ro * 0.35, 0.05), WET * 0.55 * (1.0 - me));
#ifdef SOFT
	vec3 glow = c * LCOL * (mat.w * pow(1.0 - sat(dot(n, v)) * 0.999, 16.1 - ro * 16.0));      // fibres catch light from behind
#else
	vec3 glow = glo * (0.4 + 0.6 * t.r) + c * LCOL * (mat.w * pow(1.0 - sat(dot(n, v)) * 0.999, 16.1 - ro * 16.0));
#endif
#endif
	float sh = shadow(); vec3 r = surface(c, me, n, ro, ao, 0.5, wp, v, sh, glow, 1.0);
#ifndef SOFT
	// lacquer: a second, smooth reflection, added on the finished picture
	float e = dot(n0, v), h = sat((e + dot(n0, LDIR)) * inversesqrt(dot(v, LDIR) * 2.0 + 2.001)); vec3 q = envmap(n0 * (e * 2.0) - v, 0.12) * ao + LCOL * (sh * exp2(h * 260.0 - 260.0) * 6.0); r += q / (q + 0.22) * (mat.y * (0.04 + 0.96 * exp2(-9.28 * sat(e))));
#endif
	frag = vec4(r, 0.0);      // no alpha: the lens does not smear what rides along
}
