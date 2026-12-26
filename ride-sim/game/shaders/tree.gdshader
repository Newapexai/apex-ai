shader_type spatial;
render_mode cull_disabled, diffuse_burley;
#include "plant.gdshaderinc"
void vertex() {
	leaf = CUSTOM0.b; lay = floor(CUSTOM0.a * 255.0 + 0.5); ao = CUSTOM0.r; inst = INSTANCE_CUSTOM; vec3 o = MODEL_MATRIX[3].xyz; float d = distance(o.xz, lod_origin.xz);
	keep = smoothstep(band.x - soft, band.x, d) * (1.0 - smoothstep(band.y - soft, band.y, d)); if (band.x <= 0.0) keep = 1.0 - smoothstep(band.y - soft, band.y, d);
	vec3 p = sway(VERTEX, CUSTOM0.g, inst.x * 6.28, o); hgt = VERTEX.y * length(MODEL_MATRIX[1].xyz); lp = VERTEX;
	if (keep <= 0.0) p = vec3(0.0, -1e5, 0.0);
	VERTEX = p;
}
void fragment() {
	float dn = hash12(floor(FRAGCOORD.xy) + 0.5);
	if (keep < 0.999 && dn > keep) discard;
	vec3 tintv = 0.86 + 0.30 * vec3(inst.y, inst.y * 0.75 + 0.12, inst.z * 0.6);
	if (leaf > 0.5) {
		vec4 a = texture(leaf_albedo, UV), n = texture(leaf_normal, UV); float dist = length(VERTEX);
		ALPHA = a.a * (1.0 + smoothstep(8.0, 60.0, dist) * 0.9); ALPHA_SCISSOR_THRESHOLD = 0.42;
		vec3 N = normalize(FRONT_FACING ? NORMAL : -NORMAL); vec2 t = (n.rg * 2.0 - 1.0); N = normalize(N + vec3(t.x, -t.y, 0.0) * 1.15);
		ALBEDO = a.rgb * tintv * 1.12; NORMAL = N; ROUGHNESS = mix(0.58, 0.30, wetness); SPECULAR = 0.22 * ao; AO = ao; AO_LIGHT_AFFECT = 0.55; BACKLIGHT = a.rgb * vec3(0.95, 1.05, 0.40) * 0.62 * n.b * ao;
	} else {
		vec4 a = texture(bark_albedo, vec3(UV, lay)), n = texture(bark_normal, vec3(UV, lay)); vec3 c = a.rgb * (0.85 + 0.3 * inst.y);
		// lime-washed trunks, the usual spring paint along Moldovan streets
		float w = step(0.5, inst.w) * (1.0 - smoothstep(1.12, 1.18, hgt + (vnoise(UV * vec2(9.0, 3.0)) - 0.5) * 0.10)); w *= smoothstep(0.18, 0.42, vnoise(UV * vec2(30.0, 14.0)) * 0.6 + a.a * 0.5 + 0.1);
		c = mix(c, vec3(0.74, 0.74, 0.70) * (0.7 + 0.35 * a.a), w); vec3 N = normalize(NORMAL); vec3 up = normalize((VIEW_MATRIX * vec4(0, 1, 0, 0)).xyz); vec3 T = normalize(cross(up, N)); vec2 t = n.rg * 2.0 - 1.0; NORMAL = normalize(N + T * t.x + up * -t.y);
		ALBEDO = c * mix(1.0, 0.6, wetness); ROUGHNESS = mix(n.b, 0.45, wetness); AO = n.a * ao; AO_LIGHT_AFFECT = 0.3; SPECULAR = 0.35;
	}
}
