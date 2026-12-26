shader_type spatial;
render_mode cull_disabled, diffuse_burley;
// Grass patches: fixed random offsets inside a cell; height, species and presence come from the ground maps in the vertex stage.
#include "common.gdshaderinc"
uniform sampler2D height_tex : filter_linear, repeat_disable;
uniform sampler2DArray tiles_tex : filter_linear, repeat_disable;
uniform sampler2D page_tex : filter_nearest, repeat_disable;
uniform sampler2D relief_tex : filter_linear, repeat_enable;
uniform sampler2D cover_tex : filter_linear, repeat_disable;
uniform sampler2D tint_tex : source_color, filter_linear, repeat_disable;
uniform sampler2D leaf_albedo : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D leaf_normal : filter_linear_mipmap, repeat_disable;
uniform vec2 h_range;
uniform vec2 band; uniform float soft = 5.0; uniform float size_k = 1.0;
varying float keep; varying vec3 tint; varying float up; varying flat float blade; varying float sh;
float h_at(vec2 xz) { return h_range.x + h_range.y * textureLod(height_tex, (xz + 2048.5) / 4096.0, 0.0).r; }
void vertex() {
	vec3 o = MODEL_MATRIX[3].xyz; vec2 xz = o.xz; vec2 cell = floor(xz * 7.0); vec4 rnd = vec4(hash22(cell), hash22(cell + 57.0)); float d = distance(xz, lod_origin.xz);
	keep = (band.x <= 0.0 ? 1.0 : smoothstep(band.x - soft, band.x, d)) * (1.0 - smoothstep(band.y - soft, band.y, d));
	vec2 w1 = (xz + 2048.0) / 4096.0; vec4 cov = textureLod(cover_tex, w1, 0.0); float big = vnoise(xz * 0.045), mid = vnoise(xz * 0.31);
	vec2 t = (xz + 2048.0) / 128.0; vec2 c = floor(t); float l = texelFetch(page_tex, ivec2(clamp(c, vec2(0.0), vec2(31.0))), 0).r * 255.0; float dp = -3.2, du = -3.2, m = 0.0, cen = 8.0;
	if (l > 0.5) { vec4 g = textureLod(tiles_tex, vec3(((t - c) * 508.0 + 2.0) / 512.0, l - 1.0), 0.0); dp = (g.r * 255.0 - 128.0) * 0.025; du = (g.g * 255.0 - 128.0) * 0.025; m = g.b * 0.30 - 0.13; cen = g.a * 8.16; }
	float e = -max(dp, du); float grow = smoothstep(0.02, 0.9, e + (mid - 0.5) * 0.5); float hump = step(du, 0.6) * 0.0 + (1.0 - smoothstep(0.12, 0.42, cen)) * step(dp, -0.5) * step(0.7, du) * smoothstep(0.45, 0.7, mid);
	float p = grow * (1.0 - cov.g * 0.85) * (1.0 - smoothstep(0.35, 0.8, cov.r) * 0.86) * (1.0 - smoothstep(0.25, 0.9, cov.b) * 0.72); p = max(p, hump * 0.85); p *= 0.35 + 0.95 * smoothstep(0.22, 0.6, mid * 0.6 + big * 0.5);
	float dry = clamp(0.98 - cov.a * 1.1 + (big - 0.5) * 0.7 + (mid - 0.5) * 0.25, 0.0, 1.0);
	if (p < 0.01 || rnd.x > p || l < 0.5 || max(abs(xz.x), abs(xz.y)) > 2040.0) keep = 0.0;
	float kind = rnd.y < mix(0.86, 0.18, dry) ? 10.0 : 11.0; float hh = mix(0.20, 0.52, grow * (0.3 + 0.7 * big)) * mix(0.75, 1.35, rnd.z);
	if (rnd.w > 0.965) { kind = rnd.z > 0.5 ? 12.0 : 14.0; } else if (rnd.w > 0.90) { kind = rnd.z > 0.5 ? 13.0 : 15.0; hh *= 0.95; }
	if (hump > 0.1 && p < 0.9) { kind = rnd.z > 0.6 ? 11.0 : 10.0; hh *= 0.8; } if (kind == 11.0) hh *= 1.45; hh *= mix(1.0, 0.45, smoothstep(0.2, 0.7, cov.b)) * mix(1.0, 0.55, hump) * size_k; if (cov.r > 0.5) hh *= 0.8;
	float a = rnd.z * 6.28 + rnd.x * 40.0; mat2 R = mat2(vec2(cos(a), sin(a)), vec2(-sin(a), cos(a))); vec3 v = VERTEX; v.xz = R * v.xz * mix(0.62, 0.95, rnd.y) * (0.55 + 0.45 * hh / 0.4) * mix(1.0, size_k, 0.75); up = v.y; v.y *= hh;
	float off = (1.0 - smoothstep(-0.2, 0.15, dp)) * (1.0 - smoothstep(-0.2, 0.2, du)); float g = 0.55 + 0.45 * sin(wind.w * 0.35 + dot(xz, vec2(0.021, 0.017)));
	v.xz += wind.xy * up * up * hh * (0.10 * wind.z * 0.35 * g + 0.05 * wind.z * 0.3 * sin(wind.w * 2.6 + dot(xz, vec2(0.9, 0.7)) + up)) ; 
	vec2 q = xz + v.xz; float gy = h_at(xz) + m + (textureLod(relief_tex, xz / 16.0, 0.0).r - 0.5) * 0.07 * off;
	VERTEX = keep > 0.0 ? vec3(v.x, gy - o.y + v.y - 0.02, v.z) : vec3(0.0, -1e5, 0.0);
	vec2 cc = vec2(mod(kind, 4.0), floor(kind / 4.0)) / 4.0; float ux = rnd.w * 57.0 - floor(rnd.w * 57.0) > 0.5 ? 1.0 - UV.x : UV.x; UV = cc + vec2(0.002) + vec2(ux, UV.y) * 0.246; blade = kind;
	NORMAL = normalize(vec3(NORMAL.x * 0.25, 1.0, NORMAL.z * 0.25)); vec3 st = textureLod(tint_tex, w1, 3.0).rgb; st /= max(dot(st, vec3(0.3, 0.6, 0.1)), 0.02); tint = mix(vec3(1.0), st, 0.45) * mix(0.78, 1.22, big * 0.5 + rnd.x * 0.5) * mix(vec3(1.0), vec3(1.12, 1.02, 0.72), dry * 0.6);
	tint *= mix(vec3(1.0), vec3(0.70, 0.74, 0.70), smoothstep(0.35, 0.8, cov.r)); float ls = dot(tint, vec3(0.3, 0.6, 0.1)); tint = mix(vec3(ls), tint, 0.9) * vec3(1.03, 0.98, 1.0);
	sh = mix(0.30, 1.0, smoothstep(0.0, 0.75, up));
}
void fragment() {
	if (keep < 0.999 && hash12(floor(FRAGCOORD.xy) + 0.5) > keep) discard;
	vec4 a = texture(leaf_albedo, UV); float dist = length(VERTEX); ALPHA = a.a * (1.0 + smoothstep(8.0, 40.0, dist) * 0.45); ALPHA_SCISSOR_THRESHOLD = 0.38;
	a.rgb = mix(vec3(dot(a.rgb, vec3(0.3, 0.6, 0.1))), a.rgb, 0.80); ALBEDO = a.rgb * tint * mix(1.0, 0.75, wetness); NORMAL = normalize(FRONT_FACING ? NORMAL : -NORMAL); ROUGHNESS = mix(0.6, 0.32, wetness); SPECULAR = 0.25; AO = sh; AO_LIGHT_AFFECT = 0.6; BACKLIGHT = a.rgb * tint * vec3(0.7, 0.85, 0.30) * 0.55 * sh;
}
