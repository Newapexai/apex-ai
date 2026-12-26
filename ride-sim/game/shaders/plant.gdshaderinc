#include "common.gdshaderinc"
uniform sampler2D leaf_albedo : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D leaf_normal : filter_linear_mipmap, repeat_disable;
uniform sampler2DArray bark_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray bark_normal : filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 band = vec2(0.0, 40.0);     // this mesh is visible between these distances
uniform float soft = 6.0;                // width of the dithered hand-over
uniform bool shadow_mesh = false;
varying flat float leaf; varying flat float lay; varying float ao; varying flat vec4 inst; varying float hgt; varying float keep; varying vec3 lp;
// wind: whole tree leans, branches swing, leaves flutter
vec3 sway(vec3 p, float s, float ph, vec3 o) {
	float t = wind.w, g = 0.55 + 0.45 * sin(t * 0.35 + dot(o.xz, vec2(0.021, 0.017))); float a = wind.z * 0.012 * g;
	vec2 d = wind.xy; vec3 r = p;
	r.xz += d * (p.y * p.y) * 0.0011 * wind.z * g * (1.0 + 0.35 * sin(t * 1.3 + ph));
	r += vec3(sin(t * 2.1 + ph + p.x * 1.7), 0.5 * sin(t * 2.7 + ph * 2.0 + p.z * 1.9), cos(t * 1.9 + ph + p.z * 1.3)) * s * a * 2.4;
	r += vec3(sin(t * 7.3 + p.y * 9.0 + ph), sin(t * 8.9 + p.x * 11.0), cos(t * 6.7 + p.z * 10.0)) * s * s * a * 0.8;
	return r;
}
