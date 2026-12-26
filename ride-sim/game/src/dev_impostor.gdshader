shader_type spatial;
render_mode unshaded, cull_disabled;
uniform sampler2D leaf_albedo : source_color, filter_linear_mipmap; uniform sampler2D leaf_normal : filter_linear_mipmap;
uniform sampler2DArray bark_albedo : source_color, filter_linear_mipmap, repeat_enable; uniform sampler2DArray bark_normal : filter_linear_mipmap, repeat_enable;
uniform int pass_n = 0; uniform float sq = 1.0; uniform float rot = 0.0;
varying vec3 n0; varying vec4 c0;
void vertex() { n0 = NORMAL; c0 = CUSTOM0; }
vec3 enc(vec3 c) { return mix(pow((c + 0.055) / 1.055, vec3(2.4)), c / 12.92, lessThan(c, vec3(0.04045))); }
void fragment() {
	vec4 a; if (c0.b > 0.5) { a = texture(leaf_albedo, UV); ALPHA = a.a; ALPHA_SCISSOR_THRESHOLD = 0.4; a.rgb *= 1.12; } else a = texture(bark_albedo, vec3(UV, floor(c0.a * 255.0 + 0.5)));
	vec3 n = normalize(n0); n = vec3(n.x * cos(rot) + n.z * sin(rot), n.y, -n.x * sin(rot) + n.z * cos(rot)); 
	ALBEDO = pass_n == 0 ? a.rgb * (0.55 + 0.45 * c0.r) : enc(n * 0.5 + 0.5);
}
