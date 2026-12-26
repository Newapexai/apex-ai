shader_type spatial;
render_mode cull_back;
#include "building_body.gdshaderinc"
void fragment() {
	vec2 uv = UV / SC[layer]; vec4 a = texture(albedo_arr, vec3(uv, float(layer)));
	
	vec4 n = texture(normal_arr, vec3(uv, float(layer)), 0.6); n.rg = mix(n.rg, vec2(0.5), 0.75 * smoothstep(18.0, 70.0, length(VERTEX)));   // profiles finer than the pixels would ripple
	vec3 c = a.rgb * to_lin(tint.rgb) * 1.35; float up = clamp(wn.y, 0.0, 1.0);
	// weathering: rain streaks under edges, dirt near the ground, moss on shaded roofs
	float st = vnoise(vec2(dot(wpos.xz, vec2(wn.z, -wn.x)) * 2.3 + 7.0, wpos.y * 0.25)), bl = vnoise(wpos.xz * 0.35 + wpos.y * 0.2);
	float grime = (1.0 - tint.a) * 0.9 + 0.22 * smoothstep(0.55, 0.95, st) * (1.0 - up);
	c *= 1.0 - 0.45 * grime; c *= 0.88 + 0.24 * bl;
	if (layer == 8) c = mix(c, c * vec3(0.62, 0.66, 0.50), smoothstep(0.55, 0.9, bl) * 0.7);
	mat3 F = frame(normalize(wn), wpos, UV); vec3 tn = vec3(n.rg * 2.0 - 1.0, 0.0); tn.z = sqrt(max(1.0 - dot(tn.xy, tn.xy), 0.0)); tn.y = -tn.y;
	vec3 N = normalize(F * tn); if (!FRONT_FACING) N = -N;
	float wt = wetness * (0.35 + 0.65 * up); float ro = n.b;
	c *= 1.0 - 0.38 * wt * smoothstep(0.35, 0.8, ro); ro = mix(ro, 0.22 + 0.25 * ro, wt * 0.8);
	NORMAL = normalize((VIEW_MATRIX * vec4(N, 0.0)).xyz); ALBEDO = c; ROUGHNESS = ro; AO = n.a * mix(0.55, 1.0, tint.a); AO_LIGHT_AFFECT = 0.25;
	METALLIC = 0.0; SPECULAR = 0.45;
	if (layer == 25) EMISSION = c * 1.8 * night;
}
