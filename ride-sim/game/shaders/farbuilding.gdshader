shader_type spatial;
#include "common.gdshaderinc"
varying vec3 lp; varying vec3 sz; varying flat vec3 ln; varying flat vec3 col; varying flat float id;
void vertex() { sz = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz), length(MODEL_MATRIX[2].xyz)); lp = (VERTEX + 0.5) * sz; ln = NORMAL; col = COLOR.rgb; id = fract(MODEL_MATRIX[3].x * 0.137); }
void fragment() {
	vec3 c = pow(col, vec3(2.2)); float gl = 0.0; float d = length(VERTEX);
	if (abs(ln.y) < 0.5) { float u = abs(ln.x) > 0.5 ? lp.z : lp.x; vec2 q = vec2(u / 3.1, lp.y / 2.85), f = fract(q); gl = step(0.25, f.x) * step(f.x, 0.75) * step(0.3, f.y) * step(f.y, 0.82); gl = mix(gl, 0.26, smoothstep(700.0, 2600.0, d)); c = mix(c, vec3(0.05, 0.06, 0.07), gl); EMISSION = vec3(1.0, 0.66, 0.36) * gl * night * step(0.68, hash12(floor(q) + id * 91.0)) * 0.9; }
	else c = sz.y > 9.0 ? vec3(0.16) : mix(vec3(0.20, 0.09, 0.06), vec3(0.22, 0.21, 0.20), step(0.5, id));
	ALBEDO = c; ROUGHNESS = mix(0.85, 0.35, gl);
}
