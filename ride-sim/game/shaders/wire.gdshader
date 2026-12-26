shader_type spatial;
render_mode cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
#include "common.gdshaderinc"
// hanging cables: a ribbon that never gets thinner than one pixel, fading instead of flickering
varying float cover;
void vertex() {
	vec3 a = MODEL_MATRIX[3].xyz, d = MODEL_MATRIX[0].xyz; float sag = MODEL_MATRIX[1].y, side = MODEL_MATRIX[1].x, rad = MODEL_MATRIX[1].z; float t = VERTEX.x;
	vec3 n = normalize(vec3(-d.z, 0.0, d.x)); vec3 p = a + d * t + n * side - vec3(0, sag * 4.0 * t * (1.0 - t), 0); p += n * sin(wind.w * 1.1 + a.x * 0.3 + side) * 0.03 * wind.z * 0.4 * t * (1.0 - t) * 4.0;
	vec3 tg = normalize(d - vec3(0, sag * 4.0 * (1.0 - 2.0 * t), 0)); vec4 vp = VIEW_MATRIX * vec4(p, 1.0); vec3 vt = (VIEW_MATRIX * vec4(tg, 0.0)).xyz; vec3 s = normalize(cross(vt, vp.xyz) + 1e-6);
	float px = -vp.z / abs(PROJECTION_MATRIX[1][1]) * 2.0 / VIEWPORT_SIZE.y; float w = max(rad, px * 0.75); cover = rad / w; vp.xyz += s * w * VERTEX.y;
	POSITION = PROJECTION_MATRIX * vp; NORMAL = vec3(0, 1, 0);
	cover *= 1.0 - smoothstep(260.0, 420.0, length(vp.xyz));
}
void fragment() { ALBEDO = vec3(0.045, 0.046, 0.05); ROUGHNESS = 0.6; ALPHA = clamp(cover * 1.15, 0.0, 1.0); }
