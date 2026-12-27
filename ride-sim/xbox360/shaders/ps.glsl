// what every pixel shader sees: P once a frame, Q for each draw. Light arrives already exposed.
layout(std140, binding = 21) uniform PSB { vec4 P[32]; vec4 Q[8]; };
#define CAM P[0].xyz
#define TIME P[0].w
#define LDIR P[1].xyz
#define NIGHT P[1].w
#define LCOL P[2].rgb
#define WET P[8].x
#define PUD P[8].y
#define RAIN P[8].z
#define EXPO P[8].w
layout(location = 0) out vec4 frag;
// the camera's film: exposed light to picture values
vec3 film(vec3 c) { c = mix(vec3(dot(c, vec3(0.26, 0.60, 0.14))), c, FILM_SAT); return sat((c * (c * FILM_A + FILM_B)) / (c * (c * FILM_C + FILM_D) + FILM_E)); }
#ifdef LIT
layout(location = 8) in vec4 air; layout(location = 9) in vec3 qM;
layout(binding = 12) uniform sampler2D envT;
layout(binding = 14) uniform sampler2D shM;
#ifdef SH_NEAR
layout(location = 10) in vec3 qX;
layout(binding = 13) uniform sampler2D shN;
#endif
#ifdef SH_FAR
layout(location = 10) in vec3 qX;
layout(binding = 15) uniform sampler2D shF;
#endif
// even light from the whole sky and the ground, as four numbers a colour. Four numbers give what looks straight down next to nothing, and eaves and the tops of windows came
// out as black dashes: they get at least a fifth of the light around, about what a sunlit street sends up
vec3 ambient(vec3 n) { vec4 v = vec4(n, 1.0); return max(vec3(dot(P[3], v), dot(P[4], v), dot(P[5], v)), vec3(P[3].w, P[4].w, P[5].w) * 0.2); }
vec3 envmap(vec3 r, float ro) { vec3 e = textureLod(envT, r.xz * inversesqrt(8.0 * r.y + 8.004) + 0.5, ro * 4.6).rgb; return e * e * P[24].x; }
#define SHADOW_AT(res, tex, q) { vec2 f = fract(q.xy), u = (q.xy - f) * (1.0 / 1024.0) + 0.5 / 1024.0; const vec2 e = vec2(1.0 / 1024.0, 0.0); vec4 d = vec4(textureLod(tex, u, 0.0).r, textureLod(tex, u + e.xy, 0.0).r, textureLod(tex, u + e.yx, 0.0).r, textureLod(tex, u + e.xx, 0.0).r), l = step(vec4(sat(q.z)), d); vec2 m = mix(l.xz, l.yw, f.x); res = mix(m.x, m.y, f.y); }
// 1 in the sun, 0 in shadow. The rim of every map is lit, so beyond its edge nothing is dark
float shadow() {
	float a; SHADOW_AT(a, shM, qM);
#ifdef SH_FAR
	float b; SHADOW_AT(b, shF, qX); vec2 o = abs(qM.xy - 511.5); a = max(o.x, o.y) > 506.0 ? b : a;
#endif
#ifdef SH_NEAR
	float c; SHADOW_AT(c, shN, qX); a = min(a, c);
#endif
	return a;
}
#ifndef DARK
#define LOW 1.0
#else
layout(binding = 11) uniform sampler2D lampT;
#ifdef WALLS
layout(binding = 16) uniform sampler2D heightT;      // the light of street lamps fades above the lamps
#define LOW exp2(-max(wp.y - P[13].y - P[13].z * textureLod(heightT, wp.xz * (1.0 / 4096.0) + 0.5, 0.0).r - 6.0, 0.0) * 0.33)
#endif
// street lamps from a baked map, the machine's own lamp and its brake light
vec3 lamps(vec3 p, vec3 n, float over, out vec3 dir, out vec3 beam) {
	vec3 c = textureLod(lampT, p.xz * (1.0 / 4096.0) + 0.5, 0.0).rgb, s = c * c * (P[13].x * over);
	vec3 l = P[9].xyz - p; float d2 = dot(l, l), i = inversesqrt(d2), q = d2 * P[9].w, r = sat(1.0 - q * q), k = sat(dot(l, P[10].xyz) * -i * P[10].w + P[11].w); dir = l * i; beam = P[11].rgb * (r * r * i * k * k * (3.0 - 2.0 * k));
#ifdef TAIL
	vec3 b = P[12].xyz - p; float bd = dot(b, b); s += vec3(1.0, 0.05, 0.03) * (P[12].w * sat(1.0 - bd * 0.04) * max(dot(n, b), 0.0) * max(dot(b, P[10].xyz), 0.0) / (bd * bd + 0.02));
#endif
	return s;
}
#endif
// everything a solid surface does with light. The half way vector is never built: its angles follow from those between eye, light and surface
vec3 surface(vec3 alb, float metal, vec3 n, float ro, float ao, float spec, vec3 p, vec3 v, float sh, vec3 glow, float over) {
#ifdef METAL
	vec3 f0 = mix(vec3(0.08 * spec), alb, metal), dif = alb * (1.0 - metal);
#else
	float f0 = 0.08 * spec; vec3 dif = alb;
#endif
	float a = max(ro * ro, 0.0025), a2 = a * a, e0 = dot(n, v), l0 = dot(n, LDIR), t = dot(v, LDIR) * 2.0 + 2.001, nh = sat((e0 + l0) * inversesqrt(t)), k = nh * nh * (a2 - 1.0) + 1.0, g = ro * 4.0 + 2.0;
	vec3 c = (dif + f0 * min(a2 / (k * k * max(0.1, t * 0.25) * g), 24.0)) * LCOL * (sat(l0) * sh);
	vec4 r4 = ro * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04); float a4 = min(r4.x * r4.x, exp2(-9.28 * sat(e0))) * r4.x + r4.y; vec2 ab = vec2(-1.04, 1.04) * a4 + r4.zw;
	c += (dif * ambient(n) + envmap(n * (e0 * 2.0) - v, ro) * (f0 * ab.x + ab.y * sat(spec * 2.0))) * ao;
#ifdef DARK
	vec3 l2, beam, s = lamps(p, n, over, l2, beam); float n2 = dot(n, l2), t2 = dot(v, l2) * 2.0 + 2.001, h2 = sat((e0 + n2) * inversesqrt(t2)), k2 = h2 * h2 * (a2 - 1.0) + 1.0;
	c += (dif + f0 * min(a2 / (k2 * k2 * max(0.1, t2 * 0.25) * g), 24.0)) * beam * sat(n2) + (dif * (0.35 + 0.65 * sat(n.y)) + f0 * (a4 * 0.5)) * s;
#endif
	return film((c + glow) * air.w + air.rgb);
}
#endif
