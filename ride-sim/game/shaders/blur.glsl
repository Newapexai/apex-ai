#[compute]
#version 450
layout(local_size_x = 8, local_size_y = 8) in;
layout(set = 0, binding = 0) uniform sampler2D src;
layout(set = 0, binding = 1) uniform sampler2D vel;
layout(rgba16f, set = 0, binding = 2) uniform restrict writeonly image2D dst;
layout(set = 0, binding = 3) uniform sampler2D dep;
layout(push_constant) uniform P { vec4 r0, r1, r2; vec4 lens; vec2 size; float shutter; float pass_; } p;      // rows: this view -> previous view; lens: tan x, tan y, near, far
// The engine only writes the motion of moving objects; everything still gets its motion from depth and the camera.
vec2 motion(vec2 uv) {
	vec2 v = textureLod(vel, uv, 0.0).xy; if (v.x > -0.9 || v.y > -0.9) return v;
	float d = textureLod(dep, uv, 0.0).r; float n = p.lens.z, f = p.lens.w; float z = n * f / (n + d * (f - n));      // reversed depth
	vec4 q = vec4((uv.x * 2.0 - 1.0) * p.lens.x * z, (1.0 - uv.y * 2.0) * p.lens.y * z, -z, 1.0); vec3 o = vec3(dot(p.r0, q), dot(p.r1, q), dot(p.r2, q)); if (o.z > -0.02) return vec2(0.0);
	return vec2(o.x / (-o.z * p.lens.x), -o.y / (-o.z * p.lens.y)) * 0.5 + 0.5 - uv;
}
void main() {
	ivec2 i = ivec2(gl_GlobalInvocationID.xy); if (i.x >= int(p.size.x) || i.y >= int(p.size.y)) return;
	vec4 c = texelFetch(src, i, 0);
	if (p.pass_ < 0.5) { imageStore(dst, i, c); return; }
	vec2 uv = (vec2(i) + 0.5) / p.size; vec2 v = motion(uv) * p.shutter; float l = length(v * p.size); float m = p.size.y * 0.035; if (l > m) { v *= m / l; l = m; }
	if (l < 0.8) { imageStore(dst, i, c); return; }
	float j = fract(52.9829189 * fract(dot(vec2(i), vec2(0.06711056, 0.00583715)))) - 0.5; vec4 s = c; float w = 1.0; const int N = 8;
	for (int k = 0; k < N; k++) {
		vec2 q = uv + v * ((float(k) + 0.5 + j) / float(N) - 0.5); if (any(lessThan(q, vec2(0.0))) || any(greaterThan(q, vec2(1.0)))) continue;
		float lv = length(motion(q) * p.shutter * p.size); float a = clamp(lv / max(l, 0.01) * 1.6 - 0.25, 0.0, 1.0);      // still things in front do not smear into the background
		s += min(textureLod(src, q, 0.0), vec4(30.0)) * a; w += a;
	}
	imageStore(dst, i, s / w);
}
