shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
#include "common.gdshaderinc"
// layer kinds: 0 line 1 zebra 2 crack 3 patch 4 manhole 5 oil 6 sealed joint; variants are neighbouring array slices
uniform sampler2DArray albedo_arr : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray normal_arr : filter_linear_mipmap_anisotropic, repeat_enable;
varying flat int kind; varying flat int var_; varying vec3 wp;
void vertex() {
	kind = int(CUSTOM1.r * 255.0 + 0.5); var_ = int(CUSTOM1.g * 255.0 + 0.5); wp = VERTEX;
	vec4 v = MODELVIEW_MATRIX * vec4(VERTEX, 1.0); float d = length(v.xyz);
	v.xyz -= normalize(v.xyz) * (0.02 + d * 0.012 + d * d * 0.00006);      // pull toward the camera: never flickers against the road
	POSITION = PROJECTION_MATRIX * v;
}
void fragment() {
	float d = length(VERTEX); vec4 a; vec4 n = vec4(0.5, 0.5, 0.6, 1.0); float al;
	if (kind <= 1) {
		float e = kind == 0 ? 0.0 : 0.0; float w1 = vnoise(wp.xz * 9.0), w2 = vnoise(wp.xz * 38.0), w3 = vnoise(wp.xz * 1.1);
		float wear = (w1 * 0.45 + w2 * 0.4 + w3 * 0.4); float old = var_ == 0 ? 0.30 : (var_ == 1 ? 0.42 : 0.55);
		al = smoothstep(old - 0.12, old + 0.22, wear) * 0.92; float ew = max(fwidth(UV.y), 0.02); al *= smoothstep(0.0, ew, UV.y) * smoothstep(0.0, ew, 1.0 - UV.y);
		vec4 t = texture(albedo_arr, vec3(wp.xz * 0.7, 28.0)); a = vec4(vec3(0.60, 0.60, 0.57) * (0.75 + 0.5 * t.r) * (0.85 + 0.15 * w1), 1.0); n = vec4(0.5, 0.5, 0.55, 1.0);
	} else {
		float l = float((kind - 2) * 4 + (var_ & 3)); a = texture(albedo_arr, vec3(UV, l)); n = texture(normal_arr, vec3(UV, l)); al = a.a;
	}
	float wt = wetness; vec2 t2 = (n.rg * 2.0 - 1.0) * vec2(1.0, -1.0);
	ALBEDO = a.rgb * mix(1.0, 0.55, wt); ROUGHNESS = mix(n.b, 0.18, wt * 0.85); SPECULAR = 0.45; METALLIC = kind == 4 ? 0.35 : 0.0;
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(vec3(t2.x, 1.0, t2.y)), 0.0)).xyz);
	ALPHA = al * (1.0 - smoothstep(170.0, 240.0, d));
}
