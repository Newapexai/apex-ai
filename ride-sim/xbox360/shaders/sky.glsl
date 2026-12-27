//@variant sky
#include "common.glsl"
//@vs
#include "vs.glsl"
layout(location = 0) in vec4 a_d; layout(location = 1) in vec4 a_m;      // direction and one-over height; both parts of the air's light, worked out by the processor
layout(location = 0) out vec4 dir; layout(location = 1) out vec4 mie;
layout(location = 2) out vec3 ray;
layout(location = 2) in vec4 a_r;
void main() { dir = vec4(a_d.xyz, 1.0); mie = a_m; ray = a_r.xyz; vec4 p = F[0] * a_d.x + F[1] * a_d.y + F[2] * a_d.z; gl_Position = vec4(p.xy, p.w * 0.999999, p.w); }
//@ps
#include "ps.glsl"
layout(location = 0) in vec4 dir; layout(location = 1) in vec4 mie; layout(location = 2) in vec3 ray;
layout(binding = 1) uniform sampler2D cloudT;
layout(binding = 2) uniform sampler2D grainT;
void main() {
	// Q0: threshold, density, sun xz step; Q1: true sun direction, disc strength; Q2: sun light on clouds; Q3: sky light on clouds, cover; Q4: scroll xy, star strength, flash; Q5: moon direction; Q6: haze light above the town
	vec3 d = normalize(dir.xyz); float mu = dot(d, Q[1].xyz), g = 1.6084 - 1.56 * mu; vec3 c = ray + mie.rgb * ((1.0 + mu * mu) * 0.02685 / (g * sqrt(g)));
	c += Q[2].rgb * (Q[1].w * smoothstep(0.99990, 0.99996, mu)); c += Q[6].rgb * (exp2(-max(d.y, 0.0) * 10.0) * (0.55 + 0.45 * d.x));
	vec2 s = d.xz / (1.0 + max(d.y, 0.0)) * 9.0; vec4 sg = texture(grainT, s); c += vec3(0.9, 0.95, 1.0) * (step(0.9965, sg.r) * sg.g * sg.g * Q[4].z * smoothstep(0.0, 0.2, d.y)); float m = dot(d, Q[5].xyz); c += vec3(1.0, 0.96, 0.88) * (smoothstep(0.99993, 0.99997, m) * 1.4 * Q[4].z * 6.0) + vec3(0.02, 0.024, 0.03) * (pow(max(m, 0.001), 300.0) * Q[4].z * 6.0);
	// clouds: a sheet at 1.8 km, lit by looking a step towards the sun
	vec2 u = d.xz / (max(d.y, 0.0) + 0.045) * 0.15; float e = max(length(vec2(length(dFdx(u)), length(dFdy(u)))), 1e-5); u += Q[4].xy; float n = texture(cloudT, u).r * 0.72 + texture(cloudT, u * 4.7 + 0.37).r * 0.20 + texture(cloudT, u * 17.0).r * 0.08, th = Q[0].x, a = smoothstep(th, th + 0.20, n) * Q[0].y;
	float n1 = texture(cloudT, u + Q[0].zw).r * 0.80 + texture(cloudT, (u + Q[0].zw) * 4.7 + 0.37).r * 0.20, n2 = texture(cloudT, u + Q[0].zw * 2.6, 1.0).r, th2 = th - 0.02, dep = max(n - th2, 0.0) * 2.0 + max(n1 - th2, 0.0) * 3.2 + max(n2 - th2, 0.0) * 3.0;
	float lit = exp2(-dep * 1.9) * 0.82 + 0.18 * exp2(-dep * 0.5), mu2 = max(mu, 0.0), ph = (0.25 + 0.75 * mu2 * mu2 * mu2) * 0.9 + 1.4 * pow(mu2 + 0.001, 24.0); vec3 cc = Q[2].rgb * (lit * (0.55 + ph) * 0.62) + Q[3].rgb * (0.62 + 0.38 * exp2(-dep * 1.3)) * mix(vec3(1.0), vec3(0.88, 0.93, 1.0), Q[3].w * 0.0 + 0.5);
	a = min(a, 1.0) * smoothstep(0.0, 0.05, d.y); float far = exp2(-0.105 / max(d.y, 0.015)); c = mix(c, cc, a * far); c += Q[4].w;
	frag = vec4(film(c * EXPO + (texture(grainT, gl_FragCoord.xy / 128.0).b - 0.5) * 0.004), 1.0);
}
