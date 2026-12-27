//@variant far_tree
//@nights
#define LIT
#ifndef DARK
#define SH_FAR
#endif
#include "common.glsl"
//@vs
#include "vs.glsl"
layout(location = 0) in vec4 i_a; layout(location = 1) in vec4 i_b; layout(location = 2) in float i_w;      // foot and height; two random numbers, turn, row; width
layout(location = 0) out vec3 wp; layout(location = 1) out vec4 uv; layout(location = 2) out vec4 ax; layout(location = 3) out vec4 c4;
void main() {
	int c = gl_VertexIndex - (gl_VertexIndex / 6) * 6; vec2 q = vec2(c == 1 || c == 2 || c == 4 ? 1.0 : 0.0, c == 2 || c == 4 || c == 5 ? 1.0 : 0.0);
	float d = distance(i_a.xz, LOD), keep = smoothstep(D[0].x - D[0].y, D[0].x, d); vec2 v = normalize(CAM.xz - i_a.xz), r = vec2(v.y, -v.x);
	// nearest of eight baked views, without atan: the angle to the view on a square, then straightened
	float s = max(abs(v.x), abs(v.y)), t = min(abs(v.x), abs(v.y)) / s, a8 = t * (1.0 + 0.273 * (1.0 - t)) * 0.125; float a = abs(v.x) < abs(v.y) ? a8 : 0.25 - a8; a = v.y < 0.0 ? 0.5 - a : a; a = v.x < 0.0 ? -a : a;
	float k = floor(fract(a - i_b.z + 1.0) * 8.0 + 0.5); k -= 8.0 * step(7.5, k);
	vec3 p = i_a.xyz + vec3(r.x, 0.0, r.y) * ((q.x - 0.5) * i_w) + vec3(0.0, q.y * i_a.w, 0.0); p = keep <= 0.0 ? CAM : p;
	wp = p; uv = vec4((k + q.x) / 8.0, (floor(i_b.w * 255.0 + 0.5) + 1.0 - q.y) / 20.0, keep, 1.0 + 0.5 * smoothstep(150.0, 700.0, d) + float(gl_InstanceIndex) * 0.0); ax = vec4(r, v); c4 = vec4(0.86 + 0.30 * vec3(i_b.y, i_b.y * 0.75 + 0.12, 0.3), 0.0); light(p, p + SUN * 1.5); gl_Position = project(p);
}
//@ps
#include "ps.glsl"
layout(location = 0) in vec3 wp; layout(location = 1) in vec4 uv; layout(location = 2) in vec4 ax; layout(location = 3) in vec4 c4;
layout(binding = 1) uniform sampler2D colT;
layout(binding = 2) uniform sampler2D nrmT;
layout(binding = 3) uniform sampler2D noiseT;
void main() {
	vec4 a = texture(colT, uv.xy), t = texture(nrmT, uv.xy); float dn = texture(noiseT, gl_FragCoord.xy * (1.0 / 256.0)).b; if (min(a.a * uv.w - 0.45, uv.z - dn * 0.98 - 0.01) < 0.0) discard;
	vec3 v = normalize(CAM - wp), q = t.rgb * 2.0 - 1.0, n = normalize(vec3(ax.x, 0.0, ax.y) * q.x + vec3(0.0, q.y, 0.0) + vec3(ax.z, 0.0, ax.w) * max(q.z, 0.05)), c = a.rgb * a.rgb * c4.rgb; float sh = shadow();
	vec3 back = c * vec3(0.9, 1.0, 0.4) * LCOL * (0.33 * sat(-dot(n, LDIR)) * sh);
	frag = vec4(surface(c, 0.0, n, 0.7, t.a, 0.2, wp, v, sh, back, 0.5), 1.0);
}
