shader_type sky;
render_mode use_quarter_res_pass;
#include "common.gdshaderinc"
uniform sampler3D cloud_noise : filter_linear_mipmap, repeat_enable;
uniform float coverage = 0.45;      // 0 clear, 1 overcast
uniform float density = 1.0;
uniform float haze = 1.0;
uniform vec3 sun_color = vec3(1.0);
uniform vec3 true_sun = vec3(0.4, 0.8, 0.4);   // not the global sun_dir: that one is the moon at night
uniform vec3 moon_dir = vec3(0.3, 0.6, -0.5);
uniform float star_gain = 0.0;
const float RE = 6371e3; const float RA = 6431e3;
const vec3 BR = vec3(5.8e-6, 13.5e-6, 33.1e-6); const float BM = 4.0e-6; const vec3 BO = vec3(0.65e-6, 1.88e-6, 0.085e-6);
float shell(vec3 o, vec3 d, float r) { float b = dot(o, d), c = dot(o, o) - r * r, q = b * b - c; return q < 0.0 ? -1.0 : -b + sqrt(q); }
vec3 od(vec3 p, vec3 d) { float t = shell(p, d, RA), s = t / 5.0; vec3 r = vec3(0.0); for (int i = 0; i < 5; i++) { float h = max(length(p + d * s * (float(i) + 0.5)) - RE, 0.0); r += vec3(exp(-h / 8000.0), exp(-h / 1300.0), max(0.0, 1.0 - abs(h - 25000.0) / 15000.0)) * s; } return r; }
vec3 atmosphere(vec3 dir, vec3 sun) {
	vec3 o = vec3(0.0, RE + 150.0, 0.0); dir.y = max(dir.y, 0.004); dir = normalize(dir); float t = shell(o, dir, RA); const int N = 14; vec3 sr = vec3(0.0), sm = vec3(0.0), acc = vec3(0.0); float prev = 0.0;
	for (int i = 0; i < N; i++) {
		float k = float(i + 1) / float(N), e = t * k * k, s = e - prev; vec3 p = o + dir * (prev + s * 0.5); prev = e; float h = length(p) - RE;
		vec3 d = vec3(exp(-h / 8000.0), exp(-h / 1300.0), max(0.0, 1.0 - abs(h - 25000.0) / 15000.0)) * s; acc += d;
		float sh = smoothstep(-0.02, 0.02, dot(normalize(p), sun) + sqrt(max(0.0, 1.0 - pow(RE / length(p), 2.0)))); vec3 l = od(p, sun) + acc;
		vec3 tr = exp(-(BR * l.x + BM * haze * 1.1 * l.y + BO * l.z)); sr += tr * d.x * sh; sm += tr * d.y * sh;
	}
	float mu = dot(dir, sun), g = 0.78; float pr = 0.0596831 * (1.0 + mu * mu), pm = 0.1193662 * (1.0 - g * g) * (1.0 + mu * mu) / ((2.0 + g * g) * pow(1.0 + g * g - 2.0 * g * mu, 1.5));
	vec3 ms = BR * sr * 0.035 + BM * haze * sm * 0.03;             // cheap multiple scattering
	// twilight: light scattered more than once keeps the sky blue until the sun is about 9 degrees down
	float tw = smoothstep(-0.20, -0.10, sun.y); tw *= tw * (1.0 - smoothstep(-0.04, 0.05, sun.y));
	vec3 blue = mix(vec3(0.085, 0.080, 0.100), vec3(0.028, 0.052, 0.115), smoothstep(0.0, 0.45, dir.y)) * (0.8 + 0.35 * mu);
	return (sr * BR * pr + sm * BM * haze * pm + ms) * 20.0 * mix(1.0, 14.0, smoothstep(0.0, -0.10, sun.y)) + blue * tw;
}
float cloud(vec3 p, float lod) {
	vec3 q = p / 5200.0 + vec3(wind.w * 0.0012, 0.0, wind.w * 0.0007); float a = textureLod(cloud_noise, q, lod).r, b = textureLod(cloud_noise, q * 4.3 + 0.37, lod).r, c = textureLod(cloud_noise, q * 13.0, lod).r;
	float h = clamp((p.y - 1500.0) / 900.0, 0.0, 1.0), shape = smoothstep(0.0, 0.18, h) * smoothstep(1.0, 0.35, h);
	return clamp((a * 0.62 + b * 0.27 + c * 0.11) - mix(0.72, 0.30, coverage), 0.0, 1.0) * shape * 5.0;
}
vec3 town(vec3 d) { return vec3(0.0125, 0.0082, 0.0050) * exp(-max(d.y, 0.0) * 7.0) * (0.55 + 0.45 * d.x) * night * haze * 2.0; }
void sky() {
	vec3 sun = normalize(true_sun); vec3 d = EYEDIR;
	if (AT_QUARTER_RES_PASS || AT_CUBEMAP_PASS) {
		vec4 r = vec4(0.0, 0.0, 0.0, 1.0);
		if (d.y > 0.015) {
			float t0 = 1500.0 / d.y, t1 = 2400.0 / d.y; int n = AT_CUBEMAP_PASS ? 8 : 22; float s = min((t1 - t0) / float(n), 420.0); float jit = hash12(SKY_COORDS * 917.0); vec3 p = d * (t0 + s * jit); float mu = dot(d, sun);
			float ph = mix(0.25 + 0.75 * pow(max(mu, 0.0), 3.0), 0.0, 0.0) * 0.9 + 1.4 * pow(max(mu, 0.0), 24.0); vec3 amb = mix(vec3(0.30, 0.37, 0.48), vec3(0.42), coverage) * smoothstep(-0.16, 0.25, sun.y) + mix(vec3(0.0016, 0.0019, 0.0028), vec3(0.0085, 0.0058, 0.0040), smoothstep(0.75, 0.05, d.y)) * (0.4 + 0.8 * coverage);
			for (int i = 0; i < n; i++) {
				float c = cloud(p, 0.0) * density;
				if (c > 0.01) {
					float l = 0.0; l += cloud(p + sun * 90.0, 1.0) * 90.0; l += cloud(p + sun * 260.0, 1.0) * 170.0; l += cloud(p + sun * 620.0, 2.0) * 360.0;
					float tr = exp(-l * 0.0075 * density) * 0.8 + 0.2 * exp(-l * 0.0018); float h = clamp((p.y - 1500.0) / 900.0, 0.0, 1.0); vec3 li = sun_color * tr * (0.55 + ph) * 0.62 + amb * (0.45 + 0.55 * h) * mix(0.9, 0.75, coverage);
					float a = 1.0 - exp(-c * s * 0.0062); r.rgb += r.a * a * li; r.a *= 1.0 - a; if (r.a < 0.02) break;
				}
				p += d * s;
			}
			float f = exp(-t0 / 26000.0); r.rgb *= f; r.a = mix(1.0, r.a, f);
		}
		COLOR = r.rgb; ALPHA = 1.0 - r.a;
		if (AT_CUBEMAP_PASS) { vec3 a = atmosphere(d, sun); COLOR = a * (r.a) + r.rgb; if (d.y < 0.0) COLOR = mix(COLOR, vec3(0.055, 0.060, 0.040) * (0.1 * smoothstep(-0.12, 0.0, sun.y) + 0.012 + 1.2 * max(sun.y, 0.0)) * 1.4, smoothstep(0.0, -0.08, d.y)); COLOR += vec3(0.0008, 0.0010, 0.0018) + town(d); }
	} else {
		vec3 c = atmosphere(d, sun); float mu = dot(d, sun);
		c += sun_color * 60.0 * smoothstep(0.99994, 0.999965, mu) * step(0.0, d.y); 
		if (star_gain > 0.0 && d.y > 0.0) { vec3 q = d * 210.0; vec3 i = floor(q); float h = hash12(i.xy + i.z * 37.7); c += vec3(0.9, 0.95, 1.0) * step(0.9972, h) * smoothstep(0.45, 0.1, length(fract(q) - 0.5)) * star_gain * (0.4 + 3.0 * fract(h * 7131.0)) * 0.05 * smoothstep(0.0, 0.2, d.y); float m = dot(d, normalize(moon_dir)); c += vec3(1.0, 0.96, 0.88) * smoothstep(0.99995, 0.99997, m) * 1.4 * star_gain + vec3(0.02, 0.024, 0.03) * pow(max(m, 0.0), 300.0) * star_gain; }
		c += vec3(0.0008, 0.0010, 0.0018) + town(d); vec4 q = QUARTER_RES_COLOR; COLOR = c * (1.0 - q.a) + q.rgb;
	}
}
