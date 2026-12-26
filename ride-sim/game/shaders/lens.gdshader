shader_type canvas_item;
render_mode unshaded;
// Small wide-angle lens: barrel distortion that keeps the corners, slight colour fringe, falloff, sensor noise, water drops.
uniform sampler2D screen : hint_screen_texture, filter_linear, repeat_disable;
uniform float alpha = 0.3; uniform float ca = 0.001; uniform float vig = 0.25; uniform float grain = 0.02; uniform float drops = 0.0; uniform float dark = 0.0;
float h12(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 h22(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
vec3 drop(vec2 p, float s, float t, float thr) {       // offset xy, mask
	vec2 g = p * s; vec2 id = floor(g); vec2 q = fract(g) - 0.5; vec2 r = h22(id + s * 7.0); float life = fract(t * (0.05 + 0.10 * r.x) + r.y); float on = step(1.0 - thr, h12(id * 1.7 + floor(t * (0.05 + 0.10 * r.x) + r.y) * 3.1)); float rad = 0.10 + 0.24 * r.x * r.x; rad *= smoothstep(1.0, 0.75, life) * smoothstep(0.0, 0.03, life);
	vec2 d = q - (r - 0.5) * 0.45 - vec2(0.0, 0.10 * smoothstep(0.55, 1.0, life)); d.y *= 0.86; d.x += 0.02 * sin(d.y * 40.0 + r.x * 9.0); float l = length(d); float m = smoothstep(rad, rad * 0.72, l) * on; return vec3(-d / max(rad, 0.01) * m, m);
}
void fragment() {
	float asp = SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x; vec2 p = (SCREEN_UV - 0.5) * 2.0 * vec2(asp, 1.0); float rc = sqrt(1.0 + asp * asp), r = length(p); vec2 q = p;
	if (alpha > 0.01) q = p * (rc * tan(r * alpha) / (max(r, 1e-4) * tan(rc * alpha)));
	float md = 0.0;
	if (drops > 0.01) { vec3 a = drop(p, 5.0, TIME, drops * 0.42); vec3 b = drop(p + 3.7, 11.0, TIME * 1.3, drops * 0.38); vec3 c = drop(p + 9.1, 24.0, TIME * 0.7, drops * 0.30); vec2 o = a.xy * 0.20 + b.xy * 0.10 + c.xy * 0.05; q += o; md = clamp(a.z + b.z + c.z, 0.0, 1.0); }
	vec2 uv = q / vec2(asp, 1.0) * 0.5 + 0.5; vec2 e = (uv - 0.5) * ca * dot(p, p) * 2.0; vec3 c = vec3(texture(screen, uv + e).r, texture(screen, uv).g, texture(screen, uv - e).b);
	if (md > 0.0) c *= 1.0 - 0.10 * md;
	float f = r / rc; c *= 1.0 - vig * f * f * f; float lum = dot(c, vec3(0.3, 0.6, 0.1)); vec2 px = FRAGCOORD.xy; float t = fract(TIME * 7.13) * 91.0;
	vec3 n = vec3(h12(px + t), h12(px + t + 17.0), h12(px + t + 41.0)) + vec3(h12(px * 0.5 + t * 2.0)) - 1.0; c += n * grain * mix(1.0, 0.25, smoothstep(0.1, 0.8, lum));
	COLOR = vec4(mix(c, vec3(0.0), dark), 1.0);
}
