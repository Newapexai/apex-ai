//@variant pane
//@variant pane_far FARW
//@variant shop SHOP
//@nights
#define LIT
#define SH_FAR
#include "common.glsl"
//@vs
#include "vs.glsl"
layout(location = 0) in vec4 a_p; layout(location = 1) in vec4 a_n; layout(location = 2) in vec4 a_t; layout(location = 3) in vec2 a_uv; layout(location = 4) in vec4 a_c;
#ifdef DARK
layout(binding = 16) uniform sampler2D heightT;
#endif
layout(location = 0) out vec3 wp; layout(location = 1) out vec4 nrm; layout(location = 2) out vec3 tan_; layout(location = 3) out vec3 bit_; layout(location = 4) out vec3 tint; layout(location = 5) out vec2 uv; layout(location = 6) out vec4 cell;
void main() {
	vec3 p = a_p.xyz * D[0].w + D[0].xyz, n = a_n.xyz; float s = a_p.w < 0.0 ? -1.0 : 1.0;
	vec3 r = normalize(cross(abs(n.y) > 0.9 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0), n)), q = cross(n, r); float a = a_n.w * 3.1415926; vec3 t = cos(a) * r + sin(a) * q;
	wp = p; nrm = vec4(n, 1.0); tan_ = t; bit_ = cross(n, t) * s; tint = a_t.rgb * a_t.rgb; light(p, p + n * 0.06); uv = a_uv; cell = vec4(a_c.xy * 6.375, a_c.z, floor(a_c.w * 255.0 + 0.5));
#ifdef DARK
	nrm.w = exp2(-max(p.y - F[8].x - F[8].y * textureLod(heightT, (p.xz + 2048.5) / 4096.0, 0.0).r - 6.0, 0.0) * 0.33);
#endif
	// the pane lies millimetres before its wall, too little for the depth of a point far off: nearer along the line of sight, its place on the picture stays the same
	vec3 e = CAM - p; float d = length(e); gl_Position = project(p + e * min(0.001 + 0.012 / max(d, 0.1) + d * 2e-6, 0.2));
}
//@ps
#include "ps.glsl"
layout(location = 0) in vec3 wp; layout(location = 1) in vec4 nrm; layout(location = 2) in vec3 tan_; layout(location = 3) in vec3 bit_; layout(location = 4) in vec3 tint; layout(location = 5) in vec2 uv; layout(location = 6) in vec4 cell;
layout(binding = 1) uniform sampler2D noiseT;
#ifndef SHOP
layout(binding = 2) uniform sampler2D winT;      // rgb frame, a glass; six kinds in cells of 512 with a rim of 16
#endif
void main() {
	vec3 v = CAM - wp; float d = length(v); v /= d; vec3 N = nrm.xyz, T = tan_, B = bit_; vec2 size = max(cell.xy, vec2(0.3)); float rn = cell.z;
	// the pane stands back in the wall: the ray reaches it or hits the reveal first
	float rz = max(dot(v, N), 0.05); vec2 dir = -vec2(dot(v, T), dot(v, B)) / rz / size; float lz = max(dot(LDIR, N), 0.02); vec2 back = vec2(dot(LDIR, T), dot(LDIR, B)) / lz / size;
#ifdef FARW
	float depth = 0.0;
#else
	float depth = 0.11 * (1.0 - smoothstep(60.0, 110.0, d));
#endif
#ifdef SHOP
	depth *= 0.6;
#endif
	vec2 q = uv + dir * depth, e0 = step(vec2(0.0), q) * step(q, vec2(1.0)); float rev = 1.0 - e0.x * e0.y; vec2 sgn = sign(dir), k = (max(sgn, vec2(0.0)) - uv) / (abs(dir) * sgn + 1e-4 * sgn); float dd = min(k.x, k.y); vec3 rn3 = k.x < k.y ? T * -sgn.x : B * -sgn.y;
	vec2 sq = q + back * depth, e1 = step(vec2(0.0), sq) * step(sq, vec2(1.0)); float lit = mix(0.25, 1.0, e1.x * e1.y); vec2 wv = texture(noiseT, q * vec2(3.0 / 32.0) + rn * vec2(1.7, 2.3)).gb - 0.5; vec2 qc = sat(q);
	vec3 alb, glow; float ro, sp, ao = 1.0, gl;
#ifdef SHOP
	// shop front in metres: aluminium frames, a door, a sill, printed films and a lit room behind the glass
	float up = B.y > 0.0 ? 1.0 : -1.0, far = smoothstep(18.0, 55.0, d), px = clamp(d * 0.0016, 0.004, 0.08); vec2 s = vec2(q.x, up > 0.0 ? q.y : 1.0 - q.y) * size, m = dir * size * vec2(1.0, up);
	float np = max(1.0, floor(size.x / 1.45 + 0.5)), w = size.x / np, kk = floor(clamp(s.x / w, 0.0, np - 0.01)), lx = s.x - kk * w, door = step(abs(kk - floor(np * 0.5)), 0.1) * step(1.5, np), fw = mix(0.045, 0.075, door);
	float ed = min(min(lx, w - lx), min(s.y, size.y - s.y)), f = 1.0 - smoothstep(fw, fw + px, ed); f = max(f, step(2.6, size.y) * (1.0 - smoothstep(0.03, 0.03 + px, abs(s.y - 2.15)))); float sill = (1.0 - door) * (1.0 - smoothstep(0.42, 0.42 + px, s.y)), dark = step(0.5, fract(rn * 5.7)), fs = max(f, sill), handle = door * step(abs(lx - w * 0.82), 0.018) * step(abs(s.y - 1.05), 0.16);
	vec3 fc = mix(mix(vec3(0.50, 0.51, 0.52), vec3(0.075, 0.07, 0.068), dark) * mix(1.0, 0.82, step(0.5, sill) * step(f, 0.5)), vec3(0.55), handle); float fr = max(step(0.5, fs), handle);
	float fh = hash12(vec2(kk * 3.7, rn * 83.0)), film_ = step(0.76, fh) * step(s.y, 2.1); vec3 fa = mix(vec3(0.42, 0.07, 0.05), vec3(0.06, 0.16, 0.32), step(0.88, fh)); fa = mix(fa, vec3(0.62), 0.85 * step(abs(s.y - 1.35), 0.2 + px * 0.5));
	float tc = m.y > 1e-4 ? (size.y + 0.25 - s.y) / m.y : 99.0, tf = m.y < -1e-4 ? s.y / -m.y : 99.0, t = min(4.5, min(tc, tf)); vec2 h = s + m * t; float ceil_ = step(tc, 4.499) * step(tc, tf), floor_ = step(tf, 4.499) * (1.0 - ceil_);
	float strip = smoothstep(0.80, 0.84, fract(t / 1.7)) * step(0.25, fract(h.x / 1.9)); vec2 fq = abs(fract(vec2(h.x, t) / 0.6) - 0.5); vec3 cf = vec3(0.34, 0.32, 0.29) * mix(1.0 - 0.3 * smoothstep(0.47, 0.49, max(fq.x, fq.y)), 0.95, far);
	float row = h.y / 0.41, y = fract(row); vec2 id = vec2(floor(h.x / 0.13), floor(row)); vec4 rr = texture(noiseT, (id + 0.5) / 128.0 + rn); vec3 pr = mix(mix(vec3(0.55, 0.50, 0.40), vec3(0.45, 0.12, 0.08), step(0.62, rr.b)), vec3(0.10, 0.22, 0.30), step(0.82, rr.b)) * (0.5 + 0.6 * rr.g);
	vec3 shelf = mix(y < 0.07 ? vec3(0.5) : (y < 0.45 + 0.35 * rr.g ? pr : vec3(0.06)), vec3(0.20, 0.17, 0.13), far); shelf = mix(shelf, vec3(0.50, 0.49, 0.45), step(2.05, h.y));
	vec3 rc = mix(mix(shelf, cf, floor_), vec3(0.55), ceil_); float g = mix(1.0, mix(1.0, 3.2, mix(strip, 0.15, far)), ceil_) * (1.15 - 0.11 * t);
	rc = mix(rc, fa, film_); g = mix(g, 0.12, film_); gl = 1.0 - fr; vec3 c = mix(rc, fc, fr); g *= gl; float open_ = step(hash12(vec2(rn * 57.0, 3.0)), 0.45); vec3 lc = mix(vec3(1.0, 0.86, 0.70), vec3(0.86, 0.94, 1.0), step(0.5, fract(rn * 7.3)));
	alb = c * mix(1.0, 0.30, gl) * mix(1.0, lit, 0.55 * fr); ro = mix(0.36, 0.05, gl); wv *= 0.02 * gl; glow = c * lc * (g * (0.035 + NIGHT * mix(0.05, 1.5, open_)));
#else
	vec2 u = vec2(rn > 0.5 ? 1.0 - qc.x : qc.x, qc.y); float row = floor(cell.w / 4.0); vec4 a = texture(winT, (vec2(cell.w - row * 4.0, row) * 512.0 + 16.0 + u * 480.0) / vec2(2048.0, 1024.0)); gl = a.a; vec3 ft = tint;
	// a room behind the glass: curtains close, walls further back
	vec2 q2 = q + dir * 0.10, q3 = q + dir * 1.6; float rr = hash12(vec2(rn * 91.7, rn * 13.3)), cur_ = step(rr, 0.62), fold = 0.5 + 0.5 * sin((fract(q2.x * size.x * 7.0) * 2.0 - 1.0) * 3.1415), open_ = smoothstep(0.10, 0.24, abs(q2.x - 0.5) - (rr < 0.3 ? 0.06 : -0.3));
	vec3 cur = mix(vec3(0.50, 0.48, 0.43), rr < 0.2 ? vec3(0.42, 0.22, 0.14) : vec3(0.60, 0.58, 0.54), 0.5) * (0.65 + 0.35 * fold), room = vec3(0.035, 0.032, 0.028) * (1.0 + 1.5 * step(0.55, fract(q3.y)) + step(0.5, fract(q3.x * 0.7 + rn)));
	vec3 inside = mix(room, cur * 0.42, cur_ * open_); alb = mix(a.rgb * a.rgb * ft, inside, gl) * mix(1.0, lit, 0.55 * (1.0 - gl)); ro = mix(0.38, 0.06, gl); wv *= 0.035 * gl;
	float on = step(hash12(vec2(rn * 57.0, floor(wp.x * 0.21) + floor(wp.y * 0.36) * 7.0)), 0.36) * NIGHT; vec3 warm = mix(vec3(1.0, 0.62, 0.30), vec3(0.85, 0.92, 1.0), step(0.75, fract(rn * 7.3)));
	glow = warm * (on * gl * (abs(cell.w - 4.0) < 0.5 ? 0.5 : 1.0) * mix(1.3, 0.75 * (0.7 + 0.3 * fold), cur_ * open_) * (0.6 + 0.5 * q.y));
#endif
	vec3 n = normalize(N + T * wv.x + B * wv.y); sp = mix(0.5, 0.75, gl);
	alb = mix(alb, vec3(0.52, 0.50, 0.47) * (1.0 - 3.2 * dd), rev); ro = mix(ro, 0.85, rev); n = mix(n, rn3, rev); ao = mix(1.0, 0.7, rev); glow *= (1.0 - rev) * EXPO;
	frag = vec4(surface(alb, 0.0, n, ro, ao, sp, wp, v, shadow(), glow, nrm.w), 1.0);
}
