// wind: the whole tree leans, branches swing, leaves flutter. wsin takes any angle
vec3 wsin(vec3 a) { return sin((fract(a * 0.15915494 + 0.5) - 0.5) * 6.2831853); }
vec3 sway(vec3 p, float s, float ph, vec3 o) {
	float t = WIND.w; vec3 g3 = wsin(vec3(t * 0.35 + dot(o.xz, vec2(0.021, 0.017)), t * 1.3 + ph, 0.0)); float g = 0.55 + 0.45 * g3.x, a = WIND.z * 0.012 * g; vec3 r = p;
	r.xz += WIND.xy * (p.y * p.y * 0.0011 * WIND.z * g * (1.0 + 0.35 * g3.y));
	r += wsin(vec3(t * 2.1 + ph + p.x * 1.7, t * 2.7 + ph * 2.0 + p.z * 1.9, t * 1.9 + ph + p.z * 1.3 + 1.5708)) * vec3(1.0, 0.5, 1.0) * (s * a * 2.4);
	r += wsin(vec3(t * 7.3 + p.y * 9.0 + ph, t * 8.9 + p.x * 11.0, t * 6.7 + p.z * 10.0)) * (s * s * a * 0.8);
	return r;
}
