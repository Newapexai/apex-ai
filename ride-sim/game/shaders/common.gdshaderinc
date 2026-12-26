global uniform float wetness;        // 0 dry, 1 soaked
global uniform float puddles;        // 0..1 how full the hollows are
global uniform float rain;           // current rainfall
global uniform vec3 lod_origin;      // camera position used for level of detail
global uniform vec4 wind;            // xz direction, z strength, w phase time
global uniform float night;          // 0 day, 1 night (windows, lamps)
global uniform vec3 sun_dir;

float hash12(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 hash22(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
float vnoise(vec2 p) {
	vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash12(i), hash12(i + vec2(1, 0)), f.x), mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), f.x), f.y);
}
// ring waves of falling drops, returned as a slope
vec2 ripples(vec2 p, float t) {
	vec2 s = vec2(0.0);
	for (int l = 0; l < 2; l++) {
		vec2 q = p * (l == 0 ? 5.0 : 8.3) + float(l) * 17.3, c = floor(q);
		vec2 h = hash22(c); float ph = fract(t * (0.9 + h.x * 0.5) + h.y);
		vec2 d = fract(q) - 0.5 - (h - 0.5) * 0.5; float r = length(d), w = r - ph * 0.5;
		s += d / max(r, 0.01) * sin(w * 60.0) * smoothstep(0.09, 0.0, abs(w)) * (1.0 - ph) * step(r, 0.5);
	}
	return s;
}
