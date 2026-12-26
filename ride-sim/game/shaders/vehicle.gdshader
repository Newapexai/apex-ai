shader_type spatial;
render_mode cull_back, diffuse_burley;
#include "vehicle.gdshaderinc"
uniform float brake_on = 0.0; uniform float lamp_on = 0.0; uniform vec4 screen = vec4(0.0);   // speed, battery, mode, time
uniform sampler2D display_tex : source_color, filter_linear_mipmap;
const float DS[6] = { 22.0, 9.0, 16.0, 14.0, 9.0, 30.0 }; const float DN[6] = { 0.16, 0.10, 0.22, 0.30, 0.9, 0.5 };
void vertex() { op = VERTEX; on = NORMAL; mat_id = int(CUSTOM0.r * 255.0 + 0.5); vao = CUSTOM0.g; }
void fragment() {
	int m = mat_id; vec3 c = COL[m]; vec4 p = PBR[m]; if (m == 0) c = paint; if (m == 1) c = paint2; int dl = int(p.w + 0.5); vec3 dn; vec4 d = det(float(dl), DS[dl], dn);
	vec3 n = normalize(on + dn * DN[dl]); float ro = clamp(p.x + (d.a - 0.5) * 0.30, 0.03, 1.0); float me = p.y; float edge = smoothstep(0.5, 1.0, d.b);
	c *= 0.88 + 0.24 * d.b;
	// dust settles low down and on upward faces
	float dust = dirt * (1.0 - wetness * 0.7) * (0.25 + 0.75 * smoothstep(0.75, 0.10, op.y)) * (0.35 + 0.65 * max(on.y, 0.0)) * smoothstep(0.25, 0.8, d.b * 0.5 + vnoise(op.zy * 23.0 + op.x * 11.0) * 0.6);
	if (m == 20 || m == 4) dust = max(dust, dirt * 0.75 * smoothstep(0.3, 0.75, vnoise(op.zy * 31.0) * 0.6 + d.b * 0.5) * (1.0 - wetness * 0.8));
	if (m != 15 && m != 16 && m != 17 && m != 25) { c = mix(c, vec3(0.20, 0.165, 0.125), dust * 0.65); ro = mix(ro, 0.9, dust * 0.8); me *= 1.0 - dust * 0.8; }
	ro = mix(ro, max(ro * 0.35, 0.05), wetness * 0.55 * (1.0 - me)); 
	ALBEDO = c; METALLIC = me; ROUGHNESS = ro; SPECULAR = 0.5; NORMAL = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(n, 0.0)).xyz); AO = vao; AO_LIGHT_AFFECT = 0.45; CLEARCOAT = p.z * (1.0 - dust); CLEARCOAT_ROUGHNESS = 0.12;
	if (m == 15) { vec4 t = texture(display_tex, UV); ALBEDO = vec3(0.004); EMISSION = t.rgb * mix(3.0, 0.8, night); ROUGHNESS = 0.08; }
	if (m == 16) { float r = length(UV - 0.5); vec3 q = floor(op * 90.0); ALBEDO = vec3(0.75); EMISSION = vec3(1.0, 0.97, 0.92) * lamp_on * 14.0 * (0.4 + 0.6 * d.b); }
	if (m == 17) EMISSION = vec3(1.0, 0.03, 0.02) * (0.6 * max(lamp_on, 0.3) + 5.0 * brake_on);
	if (m == 25) EMISSION = vec3(0.10, 0.55, 1.0) * lamp_on * 4.0;
	if (m == 26) EMISSION = vec3(1.0, 0.35, 0.02) * 0.05;
}
