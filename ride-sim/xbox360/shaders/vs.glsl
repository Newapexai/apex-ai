// what every vertex shader sees: F once a frame, D for each draw
layout(std140, binding = 20) uniform VSB { vec4 F[28]; vec4 D[60]; };
#define CAM F[4].xyz
#define TIME F[4].w
#define LOD F[5].xz
#define NIGHT F[5].w
#define WIND F[6]
#define SUN F[7].xyz
#define PIXEL F[8].w
#define RIGHT F[9].xyz
#define UP F[10].xyz
const vec4 GONE = vec4(2.0, 2.0, 0.5, 1.0);      // beside the picture: all corners of what has faded out go there
vec4 project(vec3 p) { return F[0] * p.x + F[1] * p.y + F[2] * p.z + F[3]; }
#ifdef LIT
// Worked out at the corners, as the chip then has it for nothing in every pixel: where the point lies in the shadow maps, in texels, and the air in front of it
layout(location = 8) out vec4 air; layout(location = 9) out vec3 qM;
#if defined(SH_NEAR) || defined(SH_FAR)
layout(location = 10) out vec3 qX;
#endif
void light(vec3 p, vec3 s) {
	vec4 q = vec4(s, 1.0); qM = vec3(dot(F[19], q), dot(F[20], q), dot(F[21], q));
#ifdef SH_NEAR
	qX = vec3(dot(F[16], q), dot(F[17], q), dot(F[18], q));
#endif
#ifdef SH_FAR
	qX = vec3(dot(F[22], q), dot(F[23], q), dot(F[24], q));
#endif
	vec3 v = CAM - p; float d = length(v), m = dot(v.xz, F[27].xy) / max(d, 0.01) * -0.5 + 0.5, f = exp2(-d * F[25].w); air = vec4(mix(F[25].rgb, F[26].rgb, m * m) * (1.0 - f), f);
}
#endif
