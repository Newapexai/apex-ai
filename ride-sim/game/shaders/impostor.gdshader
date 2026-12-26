shader_type spatial;
render_mode cull_disabled, diffuse_burley;
#include "common.gdshaderinc"
// distant trees: one upright quad showing the nearest of eight baked views, relit with baked normals
uniform sampler2D atlas_albedo : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D atlas_normal : filter_linear_mipmap, repeat_disable;
uniform float near_end = 150.0; uniform float soft = 14.0; uniform float rows = 20.0;
varying float keep; varying flat vec4 inst; varying flat float yaw; varying flat vec2 ax; varying flat vec2 dirc;
void vertex() {
	inst = INSTANCE_CUSTOM; vec3 o = MODEL_MATRIX[3].xyz; float d = distance(o.xz, lod_origin.xz); keep = smoothstep(near_end - soft, near_end, d);
	vec3 cp = (INV_VIEW_MATRIX * vec4(0, 0, 0, 1)).xyz; vec2 v = normalize(IN_SHADOW_PASS ? sun_dir.xz + 1e-4 : cp.xz - o.xz); dirc = v; vec2 r = vec2(v.y, -v.x); ax = r;
	float a = atan(v.x, v.y) - inst.z * 6.2831853; float f = fract(a / 6.2831853 + 1.0) * 8.0; float k = floor(f + 0.5); if (fract(f + 0.5) > 0.5 + (inst.x - 0.5) * 0.3) k = k; k = mod(k, 8.0);
	float s = MODEL_MATRIX[0].x; float H = MODEL_MATRIX[1].y; vec3 p = o + vec3(r.x, 0, r.y) * VERTEX.x * s + vec3(0, VERTEX.y * H, 0); if (keep <= 0.0) p = vec3(0, -1e5, 0);
	UV = vec2((k + UV.x) / 8.0, (inst.w * 255.0 + UV.y) / rows); VERTEX = (inverse(MODEL_MATRIX) * vec4(p, 1.0)).xyz; NORMAL = vec3(0, 1, 0); yaw = k;
}
void fragment() {
	if (keep < 0.999 && hash12(floor(FRAGCOORD.xy) + 0.5) > keep) discard;
	vec4 a = texture(atlas_albedo, UV), n = texture(atlas_normal, UV); float dist = length(VERTEX); ALPHA = a.a * (1.0 + 0.5 * smoothstep(150.0, 700.0, dist)); ALPHA_SCISSOR_THRESHOLD = 0.45;
	vec3 t = n.rgb * 2.0 - 1.0; vec3 w = normalize(vec3(ax.x, 0, ax.y) * t.x + vec3(0, 1, 0) * t.y + vec3(dirc.x, 0, dirc.y) * max(t.z, 0.05)); NORMAL = normalize((VIEW_MATRIX * vec4(w, 0.0)).xyz);
	ALBEDO = a.rgb * (0.86 + 0.30 * vec3(inst.y, inst.y * 0.75 + 0.12, 0.3)); ROUGHNESS = 0.7; SPECULAR = 0.2; AO = n.a; AO_LIGHT_AFFECT = 0.55; BACKLIGHT = a.rgb * vec3(0.9, 1.0, 0.4) * 0.35;
}
