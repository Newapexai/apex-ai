shader_type spatial;
render_mode cull_back;
#include "building_body.gdshaderinc"
// kinds: 0 PVC two sashes, 1 PVC three sashes, 2 old wood, 3 shop front, 4 stair glazing, 5 old wide wood
uniform sampler2DArray win_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2DArray win_mask : filter_linear_mipmap_anisotropic, repeat_disable;   // r glass, g height, b curtain, a ao
float grime_edge(vec2 q) { vec2 e = min(q, 1.0 - q); return 1.0 - smoothstep(0.0, 0.05, min(e.x, e.y)); }
void fragment() {
	vec2 size = sz.xy * 6.375; float rnd = sz.z;
	mat3 F = frame(normalize(wn), wpos, UV); vec3 V = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz);
	vec3 T = normalize(F[0]), B = normalize(F[1]), N = normalize(wn);
	float dist = length(VERTEX); float depth = 0.11 * (1.0 - smoothstep(60.0, 110.0, dist));
	if (layer == 3) depth *= 0.6;
	// step the pane back into the wall: the ray either reaches the pane or hits a reveal first
	vec3 r = -V; float rz = max(-dot(r, N), 0.05); vec2 dir = vec2(dot(r, T), dot(r, B)) / rz / size; vec2 q = UV + dir * depth;
	bool reveal = any(lessThan(q, vec2(0.0))) || any(greaterThan(q, vec2(1.0)));
	vec3 L = sun_dir; float lz = max(dot(L, N), 0.02); vec2 back = vec2(dot(L, T), dot(L, B)) / lz / size;
	if (reveal) {
		vec2 k = vec2(dir.x > 0.0 ? (1.0 - UV.x) / dir.x : UV.x / max(-dir.x, 1e-4), dir.y > 0.0 ? (1.0 - UV.y) / dir.y : UV.y / max(-dir.y, 1e-4)); float dd = min(k.x, k.y);
		vec3 n = k.x < k.y ? T * -sign(dir.x) : B * -sign(dir.y);
		ALBEDO = vec3(0.52, 0.50, 0.47) * (1.0 - 0.35 * dd / 0.11); ROUGHNESS = 0.85; NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz); AO = 0.7; AO_LIGHT_AFFECT = 0.5;
	} else {
		vec2 uv = q; if (rnd > 0.5 && layer != 3) uv.x = 1.0 - uv.x;
		vec4 a = texture(win_albedo, vec3(uv, float(layer))), k = texture(win_mask, vec3(uv, float(layer)));
		vec2 sh = q + back * depth; float lit = (all(greaterThan(sh, vec2(0.0))) && all(lessThan(sh, vec2(1.0)))) ? 1.0 : 0.25;
		// a room behind the glass: curtains close, walls further back
		vec2 q2 = q + dir * 0.10, q3 = q + dir * 1.6; float rr = hash12(vec2(rnd * 91.7, rnd * 13.3)); float curtain = step(rr, 0.62);
		float fold = 0.5 + 0.5 * sin(q2.x * size.x * 44.0 + sin(q2.x * 13.0) * 2.0); float open = smoothstep(0.10, 0.24, abs(q2.x - 0.5) - (rr < 0.3 ? 0.06 : -0.3));
		vec3 cur = mix(vec3(0.50, 0.48, 0.43), rr < 0.2 ? vec3(0.42, 0.22, 0.14) : vec3(0.60, 0.58, 0.54), 0.5) * (0.65 + 0.35 * fold);
		vec3 room = vec3(0.035, 0.032, 0.028) * (1.0 + 1.5 * step(0.55, fract(q3.y)) + step(0.5, fract(q3.x * 0.7 + rnd)));
		vec3 inside = mix(room, cur * 0.42, curtain * open); if (layer == 3) inside = mix(room * 2.0, vec3(0.14, 0.12, 0.10) * (0.6 + 0.8 * vnoise(q3 * vec2(9.0, 5.0) + rnd * 40.0)), 0.6);
		vec3 ft = to_lin(tint.rgb); ALBEDO = mix(a.rgb * ft, inside, k.r) * mix(1.0, lit, 0.55 * (1.0 - k.r)) * mix(1.0, 0.8, grime_edge(q));
		ROUGHNESS = mix(0.38, 0.04 + 0.06 * vnoise(q * 9.0 + rnd * 77.0), k.r); SPECULAR = mix(0.5, 0.75, k.r);
		vec2 wob = (vec2(vnoise(q * 3.0 + rnd * 50.0), vnoise(q * 3.0 + 9.0 + rnd * 50.0)) - 0.5) * 0.035 * k.r;
		NORMAL = normalize((VIEW_MATRIX * vec4(normalize(N + T * wob.x + B * wob.y), 0.0)).xyz); AO = mix(0.45, 1.0, k.a);
		float on = step(hash12(vec2(rnd * 57.0, floor(wpos.x * 0.21) + floor(wpos.y * 0.36) * 7.0)), layer == 3 ? 0.55 : 0.36) * night;
		vec3 warm = mix(vec3(1.0, 0.62, 0.30), vec3(0.85, 0.92, 1.0), step(0.75, fract(rnd * 7.3)));
		EMISSION = warm * on * k.r * (layer == 4 ? 0.5 : 1.0) * mix(1.3, 0.75 * (0.7 + 0.3 * fold), curtain * open) * (0.6 + 0.5 * q.y);
	}
}
