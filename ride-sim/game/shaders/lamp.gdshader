shader_type spatial;
render_mode cull_disabled;
#include "common.gdshaderinc"
varying flat vec4 inst;
void vertex() { inst = INSTANCE_CUSTOM; }
void fragment() {
	vec2 q = abs(UV - 0.5) * 2.0; float m = smoothstep(1.0, 0.8, max(q.x, q.y)); vec3 c = mix(vec3(1.0, 0.90, 0.74), vec3(1.0, 0.56, 0.20), step(0.5, inst.z));
	ALBEDO = vec3(0.55) * m + 0.05; ROUGHNESS = 0.3; EMISSION = c * m * night * step(0.06, inst.y) * 9.0;
}
