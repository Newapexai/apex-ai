//@variant grass
//@nights
#define LIT
#include "common.glsl"
//@vs
#include "vs.glsl"
#include "sway.glsl"
layout(location = 0) in vec4 a_p; layout(location = 1) in vec4 a_n;      // a card's corner; its side and up in w
layout(location = 2) in vec4 i_p; layout(location = 3) in vec4 i_t; layout(location = 4) in vec4 i_r;      // place in the cell and height; tint and kind; cos sin width and when it goes
layout(location = 0) out vec3 wp; layout(location = 1) out vec4 uv; layout(location = 2) out vec4 tint; layout(location = 3) out vec3 nrm;
void main() {
	// D0: cell middle x y z, half its size; D1: near band start, soft, far band end, soft; D2: 99 for no near end, density, size
	vec3 o = D[0].xyz + i_p.xyz * vec3(D[0].w, 8.0, D[0].w); float hh = (i_p.w + 1.0) * 0.8 * D[2].z, d = distance(o.xz, LOD), up = a_p.y, keep = smoothstep(D[1].x - D[1].y, D[1].x, d + D[2].x) * (1.0 - smoothstep(D[1].z - D[1].w, D[1].z, d));
	vec2 r = i_r.xy * (i_r.z * 1.6 * D[2].z); vec3 v = vec3(r.x * a_p.x - r.y * a_p.z, up * hh, r.y * a_p.x + r.x * a_p.z);
	float g = 0.55 + 0.45 * wsin(vec3(WIND.w * 0.35 + dot(o.xz, vec2(0.021, 0.017)))).x; v.xz += WIND.xy * (up * up * hh * (0.035 * WIND.z * g + 0.015 * WIND.z * wsin(vec3(WIND.w * 2.6 + dot(o.xz, vec2(0.9, 0.7)) + up)).x));
	float k = floor(i_t.w * 255.0 + 0.5), flip = step(63.5, k); k -= flip * 64.0; float row = floor(k / 4.0); float ux = mix(a_n.w, 1.0 - a_n.w, flip);
	uv = vec4((vec2(k - row * 4.0, row) + 0.008 + vec2(ux, 1.0 - up) * 0.984) / 4.0, keep * step(i_r.w, D[2].y), 1.0 + smoothstep(8.0, 40.0, d) * 0.45 + float(gl_InstanceIndex) * 0.0); tint = vec4(i_t.rgb * 1.6, mix(0.30, 1.0, smoothstep(0.0, 0.75, up)));
	nrm = normalize(vec3(i_r.x * a_n.x - i_r.y * a_n.z, 4.0, i_r.y * a_n.x + i_r.x * a_n.z)); vec3 p = o + v; p = uv.z <= 0.0 ? CAM : p; wp = p; light(p, p); gl_Position = project(p);
}
//@ps
#include "ps.glsl"
layout(location = 0) in vec3 wp; layout(location = 1) in vec4 uv; layout(location = 2) in vec4 tint; layout(location = 3) in vec3 nrm;
layout(binding = 1) uniform sampler2D colT;
layout(binding = 3) uniform sampler2D noiseT;
void main() {
	vec4 a = texture(colT, uv.xy); if (min(a.a * uv.w - 0.38, uv.z - texture(noiseT, gl_FragCoord.xy * (1.0 / 256.0)).b * 0.98 - 0.01) < 0.0) discard;
	vec3 v = normalize(CAM - wp), c = a.rgb * a.rgb; c = mix(vec3(dot(c, vec3(0.3, 0.6, 0.1))), c, 0.80) * tint.rgb; vec3 n = normalize(nrm); float sh = shadow();
	vec3 back = c * vec3(0.7, 0.85, 0.30) * LCOL * (0.2475 * tint.a * sh);
	frag = vec4(surface(c * (1.0 - 0.25 * WET), 0.0, n, 0.6 - 0.28 * WET, tint.a, 0.25, wp, v, sh * (0.55 + 0.45 * tint.a), back, 1.0), 1.0);
}
