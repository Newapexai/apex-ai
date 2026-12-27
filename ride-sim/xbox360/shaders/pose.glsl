#ifdef LIMB
// a sleeve or trouser leg: a straight tube bent around one joint
#define JA D[4].xyz
#define JB D[5].xyz
#define JC D[6].xyz
#define JN D[7].xyz
vec3 pose(vec3 p0, inout vec3 n, inout vec3 tn, inout vec3 bn) {
	float t = a_t.x, s = (t - 0.5) / 0.13, k = clamp(s * 0.5 + 0.5, 0.0, 1.0), lo = step(t, 0.5), mid = step(abs(s), 1.0); vec3 u = normalize(JB - JA), v = normalize(JC - JB), b = normalize(JN);
	vec3 p = mix(mix(JB, JC, t * 2.0 - 1.0), mix(JA, JB, t * 2.0), lo), d = mix(v, u, lo), a = mix(JA, JB, 0.74), c = mix(JB, JC, 0.26); p = mix(p, mix(mix(a, JB, k), mix(JB, c, k), k), mid); d = mix(d, normalize(mix(u, v, k)), mid);
	float bend = 1.0 - clamp(dot(u, v), 0.0, 1.0); vec3 sd = normalize(cross(d, b)); vec2 r = p0.xz * (1.0 + 0.10 * bend * max(1.0 - s * s, 0.0));
	n = normalize(sd * n.x + d * n.y + b * n.z); tn = sd * tn.x + d * tn.y + b * tn.z; bn = sd * bn.x + d * bn.y + b * bn.z; return p + sd * r.x + b * r.y;
}
#else
#ifdef HAND
// sixteen bones of three rows from D8
vec3 pose(vec3 p, inout vec3 n, inout vec3 tn, inout vec3 bn) {
	ivec4 i = ivec4(a_b * 3.0 + 8.5); vec4 a = D[i.x] * a_w.x + D[i.y] * a_w.y + D[i.z] * a_w.z + D[i.w] * a_w.w, b = D[i.x + 1] * a_w.x + D[i.y + 1] * a_w.y + D[i.z + 1] * a_w.z + D[i.w + 1] * a_w.w, c = D[i.x + 2] * a_w.x + D[i.y + 2] * a_w.y + D[i.z + 2] * a_w.z + D[i.w + 2] * a_w.w;
	n = normalize(vec3(dot(a.xyz, n), dot(b.xyz, n), dot(c.xyz, n))); vec4 q = vec4(p, 1.0); return vec3(dot(a, q), dot(b, q), dot(c, q));
}
#else
vec3 pose(vec3 p, inout vec3 n, inout vec3 tn, inout vec3 bn) { return p; }
#endif
#endif
