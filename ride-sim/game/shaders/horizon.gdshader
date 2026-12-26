shader_type spatial;
render_mode cull_back;
#include "common.gdshaderinc"
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
varying vec3 wp;
void vertex() { wp = VERTEX; }
void fragment() {
	vec3 c = texture(albedo_tex, (wp.xz + 6144.0) / 12288.0).rgb; float g = dot(c, vec3(0.3, 0.6, 0.1)); c = mix(vec3(g), c, 0.85) * 0.62; c *= 0.8 + 0.4 * vnoise(wp.xz * 0.06) * 1.0;
	ALBEDO = c; ROUGHNESS = 0.95; SPECULAR = 0.15;
}
