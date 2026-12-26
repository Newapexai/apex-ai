shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, depth_draw_never, skip_vertex_transform;
#include "common.gdshaderinc"
uniform vec3 ground = vec3(0.0); varying float a; varying vec2 q;
void vertex() {
	vec4 r = INSTANCE_CUSTOM; vec3 cam = INV_VIEW_MATRIX[3].xyz; float t = wind.w * (3.0 + r.w) + r.z * 9.0; float k = fract(t); vec2 j = vec2(hash12(vec2(r.x * 91.0, floor(t))), hash12(vec2(r.y * 57.0, floor(t) + 3.0)));
	vec2 xz = mod(j * 14.0 - cam.xz, 14.0) - 7.0; float y = MODEL_MATRIX[3].y + dot(ground.xz, xz); vec3 w = vec3(cam.x + xz.x, y, cam.z + xz.y) + INV_VIEW_MATRIX[0].xyz * VERTEX.x * (0.25 + 0.75 * k) + vec3(0.0, (VERTEX.y + 0.045) * (0.3 + 0.6 * k), 0.0);
	q = UV * 2.0 - 1.0; a = (1.0 - k) * smoothstep(7.0, 4.0, length(xz)); POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(w, 1.0); VERTEX = (VIEW_MATRIX * vec4(w, 1.0)).xyz;
}
void fragment() { float l = length(q * vec2(1.0, 1.0) + vec2(0.0, -0.4)); float e = smoothstep(0.55, 0.75, l) * smoothstep(1.0, 0.8, l) * step(q.y, 0.45); ALBEDO = mix(vec3(0.42), vec3(0.016), night); ALPHA = e * a * 0.42; }
