// see-through things: cables, glows, rain, splashes, dust
//@variant wire WIRE
//@variant glow GLOW
//@variant rain RAINV
//@variant splash SPLASH
//@variant puff PUFF
#include "common.glsl"
//@vs
#include "vs.glsl"
layout(location = 0) in vec4 i_a;
#ifndef RAINV
#ifndef SPLASH
layout(location = 1) in vec4 i_b;
#endif
#endif
layout(location = 0) out vec4 q; layout(location = 1) out vec4 c;
vec2 corner(int v) { int k = v - (v / 6) * 6; return vec2(k == 1 || k == 2 || k == 4 ? 1.0 : -1.0, k == 2 || k == 4 || k == 5 ? 1.0 : -1.0); }
void main() {
	vec3 p; float zero = float(gl_InstanceIndex) * 0.0;
#ifdef WIRE
	// a hanging ribbon never thinner than a pixel, fading instead of flickering
	int seg = gl_VertexIndex / 6; seg = seg - (seg / 14) * 14; vec2 e = corner(gl_VertexIndex); float t = (float(seg) + e.x * 0.5 + 0.5) / 14.0; vec3 dd = i_b.xyz; vec3 n = normalize(vec3(-dd.z, 0.0, dd.x)); float sag = abs(i_b.w), rad = i_b.w < 0.0 ? 0.006 : 0.009;
	p = i_a.xyz + dd * t + n * i_a.w - vec3(0.0, sag * 4.0 * t * (1.0 - t), 0.0); float ph = fract(WIND.w * 0.175 + i_a.x * 0.05) * 2.0 - 1.0; p += n * (ph * (1.0 - abs(ph)) * 4.0 * 0.05 * WIND.z * t * (1.0 - t)); vec3 tg = dd - vec3(0.0, sag * 4.0 * (1.0 - 2.0 * t), 0.0), v = p - CAM; float d = length(v), w = max(rad, d * PIXEL * 0.75); p += normalize(cross(tg, v) + 1e-6) * (w * e.y);
	q = vec4(e, 0.0, 0.0); c = vec4(vec3(0.0), sat(rad / w * 1.15 * (1.0 - smoothstep(260.0, 420.0, d))) + zero);
#endif
#ifdef GLOW
	vec2 e = corner(gl_VertexIndex); vec3 v = CAM - i_a.xyz; float d = length(v); p = i_a.xyz + v / d * min(0.35, d * 0.1) + (RIGHT * e.x + UP * e.y) * (i_a.w * (0.6 + d * 0.004)); q = vec4(e, 0.0, 0.0); c = vec4(i_b.rgb, i_b.a + zero);
#endif
#ifdef RAINV
	vec2 e = corner(gl_VertexIndex); vec3 box = vec3(18.0, 9.0, 18.0), vel = vec3(WIND.x * WIND.z * 0.35, -8.6 - 1.6 * i_a.w, WIND.y * WIND.z * 0.35); vec3 r = fract(i_a.xyz + (vel * WIND.w - CAM) / box); p = (r - 0.5) * box + CAM; vec3 rel = vel - D[0].xyz, dir = normalize(rel), v = p - CAM; float d = length(v), l = length(rel) * 0.021;
	p += normalize(cross(dir, v)) * (e.x * 0.002 * (0.55 + 0.1225 * d) * 1.5) + dir * (e.y * l * 0.5); q = vec4(e, 0.0, 0.0); c = vec4(vec3(0.0), smoothstep(0.35, 1.1, d) * smoothstep(9.0, 5.0, d) * 0.20 + zero);
#endif
#ifdef SPLASH
	vec2 e = corner(gl_VertexIndex); float t = WIND.w * (3.0 + i_a.w) + i_a.z * 9.0, k = fract(t); vec2 j = hash22(vec2(i_a.x * 91.0 + floor(t), i_a.y * 57.0)), xz = fract(j - CAM.xz / 14.0) * 14.0 - 7.0; p = vec3(CAM.x + xz.x, D[0].w + dot(D[0].xz, xz), CAM.z + xz.y) + RIGHT * (e.x * 0.045 * (0.25 + 0.75 * k)) + vec3(0.0, (e.y * 0.045 + 0.045) * (0.3 + 0.6 * k), 0.0);
	q = vec4(e, 0.0, 0.0); c = vec4(vec3(0.0), (1.0 - k) * smoothstep(7.0, 4.0, length(xz)) * 0.42 + zero);
#endif
#ifdef PUFF
	vec2 e = corner(gl_VertexIndex); float a = i_b.x; vec2 r = vec2(cos(a) * e.x - sin(a) * e.y, sin(a) * e.x + cos(a) * e.y); p = i_a.xyz + (RIGHT * r.x + UP * r.y) * (i_a.w * 0.5); q = vec4(e, i_b.z, i_b.w); c = vec4(vec3(0.0), i_b.y + zero);
#endif
	gl_Position = project(p);
}
//@ps
#ifdef PUFF
layout(binding = 1) uniform sampler2D noiseT;
#endif
layout(std140, binding = 21) uniform PSB { vec4 P[32]; vec4 Q[8]; };
layout(location = 0) in vec4 q; layout(location = 1) in vec4 c; layout(location = 0) out vec4 frag;
void main() {
#ifdef WIRE
	frag = vec4(Q[0].rgb, c.a);
#endif
#ifdef GLOW
	float l = length(q.xy), a = sat(1.0 - l); frag = vec4(c.rgb * (a * a * a * c.a), 0.0);
#endif
#ifdef RAINV
	frag = vec4(Q[0].rgb, (1.0 - q.x * q.x) * (1.0 - q.y * q.y) * c.a);
#endif
#ifdef SPLASH
	float l = length(q.xy + vec2(0.0, 0.4)); frag = vec4(Q[0].rgb, smoothstep(0.55, 0.75, l) * smoothstep(1.0, 0.8, l) * step(-0.45, q.y) * c.a);
#endif
#ifdef PUFF
	float l = length(q.xy), n = texture(noiseT, q.xy * 0.072 + q.z).g * 0.6 + texture(noiseT, q.xy * 0.16 + q.z).g * 0.4, dust = smoothstep(1.0, 0.1, l) * smoothstep(0.25, 0.8, n + 0.25 * (1.0 - l)) * 0.17, spray = smoothstep(1.0, 0.2, l) * 0.30; frag = vec4(mix(Q[0].rgb, Q[1].rgb, q.w), c.a * mix(dust, spray, q.w));
#endif
}
