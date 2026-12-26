shader_type spatial;
render_mode cull_back, diffuse_burley;
#include "vehicle.gdshaderinc"
// a sleeve or trouser leg: a straight tube bent around one joint
instance uniform vec3 ja; instance uniform vec3 jb; instance uniform vec3 jc; instance uniform vec3 jn = vec3(1.0, 0.0, 0.0);
#include "vehicle_frag.gdshaderinc"
void vertex() {
	op = VERTEX; on = NORMAL; mat_id = int(CUSTOM0.r * 255.0 + 0.5); vao = 1.0; float t = UV.y; vec3 u = normalize(jb - ja), v = normalize(jc - jb), b = normalize(jn); const float w = 0.13;
	vec3 p, d; if (t < 0.5) { p = mix(ja, jb, t * 2.0); d = u; } else { p = mix(jb, jc, t * 2.0 - 1.0); d = v; }
	float s = (t - 0.5) / w; if (abs(s) < 1.0) { float k = s * 0.5 + 0.5; vec3 a = mix(ja, jb, 1.0 - 2.0 * w), c = mix(jb, jc, 2.0 * w); p = mix(mix(a, jb, k), mix(jb, c, k), k); d = normalize(mix(u, v, k)); }
	float bend = 1.0 - clamp(dot(u, v), 0.0, 1.0); vec3 sd = normalize(cross(d, b)); vec2 r = VERTEX.xz * (1.0 + 0.10 * bend * max(1.0 - s * s, 0.0));
	VERTEX = p + sd * r.x + b * r.y; NORMAL = normalize(sd * NORMAL.x + d * NORMAL.y + b * NORMAL.z);
}
