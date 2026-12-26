shader_type spatial;
render_mode cull_back;
#include "common.gdshaderinc"
// road signs, street-name plates and signal faces; sheeting throws headlight back to the rider
uniform sampler2D signs : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D names : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
varying flat int kind; varying flat float idx; varying flat float rnd;
void vertex() { kind = int(CUSTOM1.r * 255.0 + 0.5); idx = floor(INSTANCE_CUSTOM.x + 0.5); rnd = INSTANCE_CUSTOM.y; }
void fragment() {
	vec4 c; float dirt = vnoise(UV * 90.0 + rnd * 50.0) * vnoise(UV * 23.0 + rnd * 9.0);
	if (kind == 2) c = vec4(texture(names, vec2((mod(idx, 2.0) + UV.x) * 0.5, (floor(idx * 0.5) + UV.y) / 128.0)).rgb, 1.0);
	else c = texture(signs, UV);
	ALPHA = c.a; ALPHA_SCISSOR_THRESHOLD = 0.5; ALBEDO = c.rgb * (0.86 - 0.35 * dirt); ROUGHNESS = 0.38 + 0.3 * dirt; SPECULAR = 0.5;
	if (kind == 1) { ALBEDO = vec3(0.33, 0.34, 0.35) * (1.0 - 0.4 * dirt); ROUGHNESS = 0.45; METALLIC = 0.6; }
	if (kind == 3) {
		float v = (UV.y - 0.25) / 0.25 * 3.0, row = floor(v); float t = mod(wind.w + rnd * 40.0, 44.0); float lit = t < 20.0 ? 2.0 : (t < 23.0 ? 1.0 : (t < 42.0 ? 0.0 : 1.0));
		vec2 q = vec2((UV.x - 0.875) * 8.0, fract(v)) - 0.5; float disc = smoothstep(0.40, 0.36, length(q)); vec3 k = row < 0.5 ? vec3(1.0, 0.07, 0.04) : (row < 1.5 ? vec3(1.0, 0.50, 0.05) : vec3(0.05, 0.95, 0.45));
		float on = step(abs(row - lit), 0.4); ALPHA = 1.0; ALBEDO = mix(vec3(0.02), k * 0.12, disc); EMISSION = k * disc * on * mix(5.0, 2.2, night) * (0.7 + 0.3 * step(0.4, fract(q.x * 9.0)) ); ROUGHNESS = 0.3;
	}
}
