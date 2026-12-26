#include "common.gdshaderinc"
uniform sampler2DArray albedo_arr : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray normal_arr : filter_linear_mipmap_anisotropic, repeat_enable;
varying flat int layer; varying vec4 tint; varying vec3 wpos; varying vec3 wn; varying flat vec3 sz;
// metres covered by one repeat of each layer (x, y)
const vec2 SC[29] = { vec2(2.4), vec2(2.2), vec2(3.0), vec2(1.9,1.9), vec2(1.55), vec2(1.55), vec2(1.0), vec2(2.4), vec2(1.12,1.6), vec2(1.1,1.4), vec2(1.0,2.0), vec2(1.5), vec2(3.0),
 vec2(1.4), vec2(1.4), vec2(1.6), vec2(1.6), vec2(2.0,1.9), vec2(1.8), vec2(1.6), vec2(1.0,0.5), vec2(1.6), vec2(1.0), vec2(1.0), vec2(1.0), vec2(1.0), vec2(1.2,1.15), vec2(0.8), vec2(1.2,1.2) };
void vertex() {
	layer = int(CUSTOM1.r * 255.0 + 0.5); tint = CUSTOM0; wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; wn = normalize(mat3(MODEL_MATRIX) * NORMAL); sz = CUSTOM1.gba;
}
vec3 to_lin(vec3 c) { return pow(c, vec3(2.2)); }
mat3 frame(vec3 n, vec3 p, vec2 uv) {
	vec3 a = dFdx(p), b = dFdy(p); vec2 s = dFdx(uv), t = dFdy(uv);
	vec3 bp = cross(b, n), ap = cross(n, a); vec3 T = bp * s.x + ap * t.x, B = bp * s.y + ap * t.y;
	float i = inversesqrt(max(max(dot(T, T), dot(B, B)), 1e-12)); return mat3(T * i, B * i, n);
}
