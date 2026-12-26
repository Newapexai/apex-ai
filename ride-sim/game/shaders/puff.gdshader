shader_type spatial;
render_mode cull_disabled, shadows_disabled, depth_draw_never, diffuse_lambert_wrap, specular_disabled;
#include "common.gdshaderinc"
uniform float spray = 0.0; varying float rn;
void vertex() { mat4 m = mat4(normalize(INV_VIEW_MATRIX[0]), normalize(INV_VIEW_MATRIX[1]), normalize(INV_VIEW_MATRIX[2]), MODEL_MATRIX[3]); float s = length(MODEL_MATRIX[0].xyz); float a = INSTANCE_CUSTOM.x; rn = fract(INSTANCE_CUSTOM.x * 7.31); vec2 p = mat2(vec2(cos(a), sin(a)), vec2(-sin(a), cos(a))) * VERTEX.xy; MODELVIEW_MATRIX = VIEW_MATRIX * m; VERTEX = vec3(p * s, 0.0); NORMAL = vec3(0.0, 0.0, 1.0); }
void fragment() {
	vec2 q = UV * 2.0 - 1.0; float l = length(q); float n = vnoise(q * 2.3 + rn * 31.0) * 0.6 + vnoise(q * 5.1 + rn * 17.0) * 0.4; NORMAL = normalize(vec3(q * 0.6, 1.0));
	if (spray > 0.5) { ALBEDO = vec3(0.55); ALPHA = COLOR.a * smoothstep(1.0, 0.2, l) * 0.30; } else { ALBEDO = vec3(0.34, 0.285, 0.215); ALPHA = COLOR.a * smoothstep(1.0, 0.1, l) * smoothstep(0.25, 0.8, n + 0.25 * (1.0 - l)) * 0.17; }
}
