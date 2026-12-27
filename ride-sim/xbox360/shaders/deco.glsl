//@variant deco_line LINE
//@variant deco_mark
//@nights
#define LIT
#define METAL
#define SH_NEAR
#define TAIL
#include "common.glsl"
//@vs
#include "vs.glsl"
layout(location = 0) in vec4 a_p; layout(location = 1) in vec4 a_k; layout(location = 2) in vec4 a_t; layout(location = 3) in vec2 a_uv;
layout(location = 0) out vec4 wp; layout(location = 1) out vec4 uv; layout(location = 2) out vec4 tint;
void main() { vec3 p = a_p.xyz * D[0].w + D[0].xyz; uv = vec4(a_uv, a_k.xy); tint = a_t; vec3 v = CAM - p; float d = length(v); wp = vec4(p, 1.0 - smoothstep(90.0, 130.0, d)); light(p, p); gl_Position = project(p + v / d * (0.02 + d * 0.012 + d * d * 0.00006)); }      // pulled to the camera: never flickers against the road
//@ps
#include "ps.glsl"
layout(location = 0) in vec4 wp; layout(location = 1) in vec4 uv; layout(location = 2) in vec4 tint;
#ifdef LINE
layout(binding = 1) uniform sampler2D paintT;
#else
layout(binding = 2) uniform sampler2D colT;
layout(binding = 3) uniform sampler2D nrmT;
#endif
void main() {
	vec3 v = normalize(CAM - wp.xyz), c, n = vec3(0.0, 1.0, 0.0); float ro = 0.55, al, me = 0.0;
#ifdef LINE
	vec3 t = texture(paintT, wp.xz * 0.5).rgb; float old = uv.w < 0.5 ? 0.30 : (uv.w < 1.5 ? 0.42 : 0.55), w = max(fwidth(uv.y), 0.02); al = smoothstep(old - 0.12, old + 0.22, t.r + 0.12) * 0.92 * smoothstep(0.0, w, uv.y) * smoothstep(0.0, w, 1.0 - uv.y); c = vec3(0.60, 0.60, 0.57) * (0.75 + 0.5 * t.g) * (0.85 + 0.15 * t.b);
#else
	float k = (floor(uv.z + 0.5) - 2.0) * 4.0 + floor(uv.w + 0.5), row = floor(k / 8.0); vec2 q = (vec2(k - row * 8.0, row) + 0.004 + sat(uv.xy) * 0.992) / vec2(8.0, 4.0); vec4 a = texture(colT, q), t = texture(nrmT, q).agrb; c = a.rgb * a.rgb; al = a.a; vec2 s = t.xy * 2.0 - 1.0; n = normalize(vec3(s.x, 1.0, -s.y)); ro = t.z; me = 0.35 * step(abs(uv.z - 4.0), 0.5);
#endif
	al *= wp.w; c *= mix(1.0, 0.55, WET); ro = mix(ro, 0.18, WET * 0.85);
	frag = vec4(surface(c, me, n, ro, 1.0, 0.45, wp.xyz, v, shadow(), vec3(0.0), 1.0), al);
}
