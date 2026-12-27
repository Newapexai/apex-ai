// what throws shadows, drawn from the light
//@variant d_part
//@variant d_limb LIMB
//@variant d_hand HAND
//@variant d_wall WALL
//@variant d_wall_cut WALL CUT
//@variant d_wall_inst WALL INST
//@variant d_tree TREE
//@variant d_far_tree FARTREE CUT
#include "common.glsl"
//@vs
#include "vs.glsl"
#ifdef WALL
layout(location = 0) in vec4 a_p;
#ifdef CUT
layout(location = 3) in vec2 a_uv;
#endif
#ifdef INST
layout(location = 4) in vec4 i_a;
#endif
#else
#ifdef TREE
#include "sway.glsl"
layout(location = 0) in vec4 a_p; layout(location = 4) in vec4 i_a; layout(location = 5) in vec4 i_b;
#else
#ifdef FARTREE
layout(location = 0) in vec4 i_a; layout(location = 1) in vec4 i_b; layout(location = 2) in float i_w;
#else
layout(location = 0) in vec4 a_p;
#ifdef LIMB
layout(location = 5) in vec4 a_t;
#endif
#ifdef HAND
layout(location = 5) in vec4 a_b; layout(location = 6) in vec4 a_w;
#endif
#include "pose.glsl"
#endif
#endif
#endif
layout(location = 0) out vec2 uv;
void main() {
	vec3 p; uv = vec2(0.0);
#ifdef WALL
	p = a_p.xyz * D[0].w;
#ifdef INST
	float c = cos(i_a.w), z = sin(i_a.w); p = vec3(c * p.x + z * p.z, p.y, c * p.z - z * p.x) + i_a.xyz + vec3(gl_InstanceIndex < 0 ? 1.0 : 0.0);
#else
	p += D[0].xyz;
#endif
#ifdef CUT
	uv = a_uv;
#endif
#else
#ifdef TREE
	vec2 r = i_b.xy; p = a_p.xyz * D[0].x * i_a.w; p = vec3(r.x * p.x + r.y * p.z, p.y, r.x * p.z - r.y * p.x) + i_a.xyz + vec3(gl_InstanceIndex < 0 ? 1.0 : 0.0);
#else
#ifdef FARTREE
	int c = gl_VertexIndex - (gl_VertexIndex / 6) * 6; vec2 q = vec2(c == 1 || c == 2 || c == 4 ? 1.0 : 0.0, c == 2 || c == 4 || c == 5 ? 1.0 : 0.0); vec2 v = normalize(F[7].xz + vec2(1e-4)), r = vec2(v.y, -v.x);
	p = i_a.xyz + vec3(r.x, 0.0, r.y) * ((q.x - 0.5) * i_w) + vec3(0.0, q.y * i_a.w, 0.0); uv = vec2((floor(fract(i_b.x) * 7.9) + q.x) / 8.0, (floor(i_b.w * 255.0 + 0.5) + 1.0 - q.y) / 20.0 + float(gl_InstanceIndex) * 0.0);
#else
	vec3 n = vec3(0.0, 1.0, 0.0), t = n, b = n; p = pose(a_p.xyz * D[3].x, n, t, b); vec4 q = vec4(p, 1.0); p = vec3(dot(D[0], q), dot(D[1], q), dot(D[2], q));
#endif
#endif
#endif
	gl_Position = project(p);
}
//@ps
layout(location = 0) in vec2 uv; layout(location = 0) out vec4 frag;
#ifdef CUT
layout(binding = 1) uniform sampler2D colT;
#endif
void main() {
#ifdef CUT
	if (texture(colT, uv).a < 0.45) discard;
#endif
	frag = vec4(1.0);
}
