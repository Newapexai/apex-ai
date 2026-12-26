shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, depth_draw_never, skip_vertex_transform, fog_disabled;
#include "common.gdshaderinc"
uniform vec3 ego = vec3(0.0); varying float fade; varying vec2 q;
void vertex() {
	vec4 r = INSTANCE_CUSTOM; vec3 cam = INV_VIEW_MATRIX[3].xyz; const vec3 B = vec3(18.0, 9.0, 18.0); vec3 vel = vec3(wind.x * wind.z * 0.35, -8.6 - 1.6 * r.w, wind.y * wind.z * 0.35);
	vec3 p = r.xyz * B + vel * (wind.w); p = mod(p - cam, B) - B * 0.5 + cam; vec3 rel = vel - ego; vec3 dir = normalize(rel); vec3 v = p - cam; vec3 side = normalize(cross(dir, v)); float d = length(v);
	float len = length(rel) * 0.0105 * 2.0; vec3 w = p + side * VERTEX.x * (0.55 + 0.35 * d * 0.35) + dir * (VERTEX.y / 0.5) * len * 0.5; q = UV * 2.0 - 1.0; fade = smoothstep(0.35, 1.1, d) * smoothstep(9.0, 5.0, d);
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(w, 1.0); VERTEX = (VIEW_MATRIX * vec4(w, 1.0)).xyz;
}
void fragment() { float e = (1.0 - q.x * q.x) * (1.0 - q.y * q.y); ALBEDO = mix(vec3(0.62, 0.66, 0.70) * 0.55, vec3(0.020, 0.022, 0.026), night); ALPHA = e * fade * 0.20; }
