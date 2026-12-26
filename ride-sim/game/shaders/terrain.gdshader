shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
#include "common.gdshaderinc"
uniform sampler2D height_tex : filter_linear, repeat_disable;
uniform sampler2DArray tiles_tex : filter_linear_mipmap, repeat_disable;
uniform sampler2D page_tex : filter_nearest, repeat_disable;
uniform sampler2D relief_tex : filter_linear, repeat_enable;
uniform sampler2D cover_tex : filter_linear_mipmap, repeat_disable;
uniform sampler2D info_tex : filter_linear_mipmap, repeat_disable;
uniform sampler2D roads_tex : filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D tint_tex : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2DArray albedo_arr : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray normal_arr : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 h_range;
uniform float morph_k = 2.1;
varying vec3 wp;
varying float vdist;

float h_at(vec2 xz) { return h_range.x + h_range.y * textureLod(height_tex, (xz + 2048.5) / 4096.0, 0.0).r; }
// tile lookup: xyz = array coordinate, w = 1 when the tile is resident
vec4 tile_uv(vec2 xz) {
	vec2 t = (xz + 2048.0) / 128.0; vec2 c = floor(t);
	float l = texelFetch(page_tex, ivec2(clamp(c, vec2(0.0), vec2(31.0))), 0).r * 255.0;
	return vec4(((t - c) * 508.0 + 2.0) / 512.0, l - 1.0, step(0.5, l) * step(0.0, t.x) * step(0.0, t.y) * step(t.x, 32.0) * step(t.y, 32.0));
}
void vertex() {
	float size = length(MODEL_MATRIX[0].xyz);
	vec2 o = MODEL_MATRIX[3].xz; vec2 xz = o + VERTEX.xz * size;
	float range = size * morph_k; float d = distance(xz, lod_origin.xz);
	float m = clamp((d / range - 0.72) / 0.24, 0.0, 1.0);
	vec2 g = VERTEX.xz * 64.0; xz -= fract(g * 0.5) * 2.0 / 64.0 * size * m;
	float h = h_at(xz);
	float mf = 1.0 - smoothstep(150.0, 200.0, d);
	if (mf > 0.0) {
		vec4 t = tile_uv(xz);
		if (t.w > 0.5) {
			vec4 g4 = textureLod(tiles_tex, t.xyz, 0.0);
			vec2 e = (g4.rg * 255.0 - 128.0) * 0.025;
			float off = (1.0 - smoothstep(-0.2, 0.15, e.x)) * (1.0 - smoothstep(-0.2, 0.2, e.y));
			h += mf * (g4.b * 0.30 - 0.13 + (textureLod(relief_tex, xz / 16.0, 0.0).r - 0.5) * 0.07 * off);
		} else h += mf * (textureLod(relief_tex, xz / 16.0, 0.0).r - 0.5) * 0.07;
	}
	wp = vec3(xz.x, h, xz.y); vdist = d;
	VERTEX = vec3((xz.x - o.x) / size, h, (xz.y - o.y) / size);
	NORMAL = vec3(0, 1, 0); TANGENT = vec3(1, 0, 0); BINORMAL = vec3(0, 0, 1);
}
struct Mat { vec3 alb; float h; vec2 n; float r; float ao; };
Mat tex(vec2 uv, float l, vec2 dx, vec2 dy) {
	vec4 a = textureGrad(albedo_arr, vec3(uv, l), dx, dy), b = textureGrad(normal_arr, vec3(uv, l), dx, dy);
	return Mat(a.rgb, a.a, b.rg * 2.0 - 1.0, b.b, b.a);
}
Mat blend(Mat a, Mat b, float w) {       // height-aware blend
	float k = clamp((w * 2.0 - 1.0) * 1.0 + 0.5 + (b.h - a.h) * (1.0 - abs(w * 2.0 - 1.0)) * 1.6, 0.0, 1.0);
	k = smoothstep(0.25, 0.75, k);
	return Mat(mix(a.alb, b.alb, k), mix(a.h, b.h, k), mix(a.n, b.n, k), mix(a.r, b.r, k), mix(a.ao, b.ao, k));
}
// two offset samples chosen by low-frequency noise remove visible repetition
Mat untiled(vec2 uv, float l, float sel) {
	vec2 dx = dFdx(uv), dy = dFdy(uv); float k = sel * 7.0, i = floor(k), f = smoothstep(0.25, 0.75, fract(k));
	vec2 o1 = hash22(vec2(i, l)), o2 = hash22(vec2(i + 1.0, l));
	if (f < 0.02) return tex(uv + o1, l, dx, dy);
	if (f > 0.98) return tex(uv + o2, l, dx, dy);
	Mat a = tex(uv + o1, l, dx, dy), b = tex(uv + o2, l, dx, dy);
	return Mat(mix(a.alb, b.alb, f), mix(a.h, b.h, f), mix(a.n, b.n, f), mix(a.r, b.r, f), mix(a.ao, b.ao, f));
}
const float A_NEW = 0.0, A_OLD = 1.0, GRAVEL = 2.0, DIRT = 3.0, GRASS = 4.0, MEADOW = 5.0, FOREST = 6.0, SOIL = 7.0, PAVING = 8.0, BASE = 9.0;
void fragment() {
	vec2 p = wp.xz, w1 = (p + 2048.0) / 4096.0;
	float dist = length(VERTEX);
	vec4 cov = texture(cover_tex, w1), inf = texture(info_tex, w1);
	// geometric normal from the height map
	float e = max(1.0, dist * 0.004);
	vec3 N = normalize(vec3(h_at(p - vec2(e, 0)) - h_at(p + vec2(e, 0)), 2.0 * e, h_at(p - vec2(0, e)) - h_at(p + vec2(0, e))));
	float big = vnoise(p * 0.045), mid = vnoise(p * 0.31), fine = vnoise(p * 2.7);
	vec4 t = tile_uv(p); float near = t.w * (1.0 - smoothstep(170.0, 215.0, vdist));
	float dp = -3.2, du = -3.2, micro = 0.0, cen = 8.0; vec2 mslope = vec2(0.0);
	vec3 far = texture(roads_tex, w1).rgb; float fp = far.r, fu = max(far.g, far.b);
	if (near > 0.0) {
		vec2 gx = dFdx(p) * 0.00775146, gy = dFdy(p) * 0.00775146; vec4 g = textureGrad(tiles_tex, t.xyz, gx, gy); vec2 px = vec2(1.0 / 512.0, 0.0);
		dp = (g.r * 255.0 - 128.0) * 0.025; du = (g.g * 255.0 - 128.0) * 0.025; micro = g.b * 0.30 - 0.13; cen = g.a * 8.16;
		if (vdist < 90.0) {
			float s = 0.30 / 0.504 * (1.0 - smoothstep(60.0, 90.0, vdist));
			mslope = vec2(textureGrad(tiles_tex, t.xyz - px.xyy, gx, gy).b - textureGrad(tiles_tex, t.xyz + px.xyy, gx, gy).b, textureGrad(tiles_tex, t.xyz - px.yxy, gx, gy).b - textureGrad(tiles_tex, t.xyz + px.yxy, gx, gy).b) * s;
		}
	}
	float aa = clamp(fwidth(dp), 0.02, 0.6);
	float edge = (fine - 0.5) * 0.10 * (1.0 - inf.r) + (vnoise(p * 7.0) - 0.5) * 0.06 * (1.0 - inf.r);
	float kerbed = smoothstep(0.03, 0.09, micro) * step(dp, 0.0);
	float wp_ = mix(fp, smoothstep(-aa, aa, dp + edge), near), earth = 1.0 - smoothstep(0.35, 0.65, inf.b), wu = mix(fu, smoothstep(mix(-0.18, -0.42, earth), mix(0.16, 0.38, earth), du + (mid - 0.5) * mix(0.25, 0.55, earth) + (fine - 0.5) * mix(0.14, 0.42, earth) + (vnoise(p * 7.0) - 0.5) * 0.22 * earth), near);
	// ---- open ground
	Mat m; vec3 sat = texture(tint_tex, w1).rgb;
	float dry = clamp(0.98 - cov.a * 1.1 + (big - 0.5) * 0.7 + (mid - 0.5) * 0.25, 0.0, 1.0);
	float wf = cov.r, ws = cov.g, wy = cov.b;
	{
		vec2 uv = p / 2.0;
		m = untiled(uv, GRASS, big);
		if (dry > 0.05) m = blend(m, untiled(p / 2.0, MEADOW, big), dry);
		if (ws > 0.05) m = blend(m, untiled(p / 2.2, SOIL, big), smoothstep(0.25, 0.75, ws + (mid - 0.5) * 0.4));
		if (wf > 0.05) m = blend(m, untiled(p / 2.3, FOREST, big), smoothstep(0.3, 0.7, wf + (mid - 0.5) * 0.3));
		// the colour of the aerial picture belongs to the plants, not to bare soil
		vec3 lum = vec3(dot(m.alb, vec3(0.3, 0.6, 0.1)));
		vec3 st = sat / max(dot(sat, vec3(0.3, 0.6, 0.1)), 0.02);
		m.alb *= mix(vec3(1.0), mix(vec3(1.0), st, 0.55), 1.0 - wf * 0.7) * (0.82 + 0.36 * big);
		float worn = max(wy * 0.75, (1.0 - smoothstep(0.1, 1.3, -max(dp, du) + (mid - 0.5) * 1.1)) * near * (1.0 - kerbed)) + (mid - 0.5) * 0.45;
		if (worn > 0.3) {
			Mat d = untiled(p / 3.0, DIRT, mid); d.alb *= (0.82 + 0.36 * big) * (1.0 - 0.24 * wf);
			if (wf > 0.05) d = blend(d, untiled(p / 2.3, FOREST, big), smoothstep(0.35, 0.70, fine * 0.55 + mid * 0.45) * 0.80 * wf);
			m = blend(m, d, smoothstep(0.3, 0.95, worn) * 0.95);
		}
	}
	float rough_ground = 1.0;
	// ---- gravel, earth tracks, pavements
	if (wu > 0.01) {
		float pv = smoothstep(0.35, 0.65, inf.b), gr = smoothstep(0.35, 0.65, inf.g + (mid - 0.5) * 0.4); Mat u;
		float rut = exp(-pow((cen - 0.78) / 0.26, 2.0)) * near;
		if (pv > 0.5) { u = untiled(p / 1.81, PAVING, big * 0.5); u.alb *= 0.9 + 0.2 * mid; }
		else {
			u = untiled(p / 3.0, DIRT, big);
			if (gr > 0.02) { Mat g2 = untiled(p / 2.0, GRAVEL, big); u = blend(u, g2, gr * (1.0 - 0.55 * rut)); }
			if (wf > 0.05) { u.alb *= 1.0 - 0.24 * wf; u = blend(u, untiled(p / 2.3, FOREST, big), smoothstep(0.45, 0.80, fine * 0.55 + mid * 0.45) * 0.62 * wf * (1.0 - 0.8 * rut)); }       // leaves blown onto the track
			u.alb *= 1.0 - 0.18 * rut; u.r = mix(u.r, u.r * 0.9, rut);
			float hump = (1.0 - smoothstep(0.15, 0.55, cen)) * smoothstep(1.0, 1.2, du + cen) * (1.0 - gr * 0.7) * smoothstep(0.35, 0.6, mid) * near;
			wu *= 1.0 - 0.85 * hump;
		}
		m = blend(m, u, wu);
	}
	// ---- asphalt
	if (wp_ > 0.005) {
		float q = inf.r, age = clamp(1.0 - q + (big - 0.5) * 0.5, 0.0, 1.0);
		Mat a = untiled(p / 2.0, A_NEW, big);
		if (age > 0.12) a = blend(a, untiled(p / 2.35, A_OLD, big), smoothstep(0.25, 0.75, age));
		float lum = dot(a.alb, vec3(0.333));
		a.alb = mix(vec3(lum), a.alb, 0.75) * mix(vec3(0.80), vec3(1.18, 1.16, 1.11), age);
		// polished wheel paths, dark centre strip, dust at the edges
		float lane = exp(-pow((cen - 0.85) / 0.34, 2.0)) + exp(-pow((cen - 2.45) / 0.34, 2.0)); lane *= near;
		a.r = mix(a.r, a.r * 0.86, lane * 0.6); a.alb *= 1.0 + 0.06 * lane;
		float dust = (1.0 - smoothstep(0.0, 0.75, dp + (mid - 0.5) * 0.9)) * near * mix(0.75, 0.25, q);
		a.alb = mix(a.alb, vec3(0.29, 0.245, 0.185), dust * 0.6 * (0.55 + 0.45 * fine));
		a.alb *= 0.92 + 0.16 * vnoise(p * 0.8) * vnoise(p * vec2(0.13, 0.17)) + 0.04;
		float hole = smoothstep(-0.018, -0.036, micro) * step(0.05, dp);
		if (hole > 0.01) { Mat b = tex(p / 0.9, BASE, dFdx(p / 0.9), dFdy(p / 0.9)); b.alb *= vec3(0.62, 0.58, 0.52); a = blend(a, b, hole); a.ao *= 1.0 - 0.35 * hole; }
		m = blend(m, a, wp_); m.ao *= 1.0 - 0.25 * near * (1.0 - smoothstep(0.0, 0.25, abs(dp + 0.03))) * (1.0 - q);
	}
	// ---- water
	float hollow = -micro - 0.006 + (1.0 - m.h) * 0.006 + (big - 0.52) * 0.05 * max(wp_, wu * 0.8);
	float hard = max(wp_, wu * 0.9), pud = near * hard * smoothstep(0.0, 0.008, hollow - mix(0.06, -0.004, puddles)) * step(0.02, puddles) * (1.0 - kerbed);
	float porous = mix(0.62, 0.35, hard), wt = wetness * mix(0.75, 1.0, hard);
	vec3 alb = m.alb * mix(1.0, porous + 0.12, wt); float ro = mix(m.r, mix(0.62, 0.24, hard * (0.55 + 0.45 * m.h)), wt * 0.92);
	vec2 tn = m.n * mix(1.0, 0.55, wt * hard); vec2 slope = mslope;
	alb = mix(alb, m.alb * vec3(0.30, 0.27, 0.23), pud); ro = mix(ro, 0.03, pud); tn = mix(tn, vec2(0.0), pud); slope *= 1.0 - pud;
	if (rain > 0.02 && dist < 35.0) tn += ripples(p, wind.w) * rain * (pud * 0.35 + 0.05 * wt * hard) * (1.0 - dist / 35.0);
	float fade = 1.0 - smoothstep(60.0, 260.0, dist) * 0.6; tn *= fade;
	vec3 n = normalize(N + vec3(slope.x + tn.x, 0.0, slope.y + tn.y));
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
	ALBEDO = alb; ROUGHNESS = clamp(ro + smoothstep(80.0, 400.0, dist) * 0.05, 0.02, 1.0); SPECULAR = mix(0.4, 0.5, pud);
	AO = mix(m.ao, 1.0, pud); AO_LIGHT_AFFECT = 0.35;
}
