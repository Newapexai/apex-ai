#include "common.gdshaderinc"
// One material table for every machine part; the vertex colour carries the material number and baked occlusion.
uniform sampler2DArray detail : filter_linear_mipmap_anisotropic, repeat_enable;     // rg normal, b height, a roughness change
uniform vec3 paint : source_color = vec3(0.012, 0.012, 0.013); uniform vec3 paint2 : source_color = vec3(0.36, 0.385, 0.39); uniform float dirt = 0.13;
const int N_MAT = 32;
// colour (linear), roughness, metal, clear coat, detail layer, detail scale (repeats per metre), detail strength
const vec3 COL[N_MAT] = { vec3(0.02), vec3(0.09), vec3(0.018, 0.018, 0.019), vec3(0.010), vec3(0.016), vec3(0.62, 0.63, 0.64), vec3(0.55, 0.55, 0.54), vec3(0.86, 0.47, 0.13), vec3(0.75), vec3(0.95, 0.20, 0.02),
 vec3(0.72, 0.80, 0.02), vec3(0.78), vec3(0.40, 0.41, 0.43), vec3(0.62, 0.02, 0.02), vec3(0.04), vec3(0.0), vec3(0.75), vec3(0.45, 0.01, 0.01), vec3(0.020, 0.020, 0.021), vec3(0.017), vec3(0.013), vec3(0.016), vec3(0.012), vec3(0.021), vec3(0.09, 0.09, 0.095), vec3(0.5), vec3(0.9, 0.35, 0.03), vec3(1.0), vec3(0.03), vec3(0.03), vec3(0.90, 0.17, 0.02), vec3(0.48, 0.48, 0.47) };
const vec4 PBR[N_MAT] = { vec4(0.42, 0.0, 0.5, 0.0), vec4(0.40, 0.55, 0.25, 0.0), vec4(0.60, 0.0, 0.0, 0.0), vec4(0.27, 0.0, 0.25, 1.0), vec4(0.78, 0.0, 0.0, 2.0), vec4(0.34, 1.0, 0.0, 1.0), vec4(0.30, 1.0, 0.0, 1.0), vec4(0.22, 1.0, 0.3, 1.0), vec4(0.08, 1.0, 0.0, 1.0), vec4(0.38, 0.0, 0.4, 1.0),
 vec4(0.34, 0.0, 0.4, 1.0), vec4(0.38, 0.0, 0.3, 1.0), vec4(0.42, 0.0, 0.2, 1.0), vec4(0.42, 0.0, 0.2, 0.0), vec4(0.03, 0.0, 0.0, 1.0), vec4(0.10, 0.0, 0.0, 1.0), vec4(0.10, 0.75, 0.0, 1.0), vec4(0.18, 0.0, 0.5, 1.0), vec4(0.62, 0.0, 0.0, 3.0), vec4(0.74, 0.0, 0.0, 2.0), vec4(0.82, 0.0, 0.0, 2.0), vec4(0.30, 0.3, 0.3, 1.0), vec4(0.45, 0.0, 0.0, 0.0), vec4(0.85, 0.0, 0.0, 4.0), vec4(0.42, 0.9, 0.0, 1.0), vec4(0.4, 0.0, 0.0, 1.0), vec4(0.2, 0.0, 0.5, 1.0), vec4(0.5, 0.0, 0.0, 1.0), vec4(0.9, 0.0, 0.0, 5.0), vec4(0.55, 0.0, 0.0, 3.0), vec4(0.4, 0.0, 0.2, 0.0), vec4(0.24, 1.0, 0.0, 1.0) };
varying vec3 op; varying vec3 on; varying flat int mat_id; varying float vao;
// triplanar detail in object space
vec4 det(float l, float s, out vec3 nn) {
	vec3 w = pow(abs(on), vec3(4.0)); w /= w.x + w.y + w.z; vec3 q = op * s; vec4 a = texture(detail, vec3(q.zy, l)), b = texture(detail, vec3(q.xz, l)), c = texture(detail, vec3(q.xy, l));
	vec4 r = a * w.x + b * w.y + c * w.z; vec2 x = a.rg * 2.0 - 1.0, y = b.rg * 2.0 - 1.0, z = c.rg * 2.0 - 1.0; nn = vec3(0, x.y, x.x) * w.x + vec3(y.x, 0, y.y) * w.y + vec3(z.x, z.y, 0) * w.z; return r;
}
