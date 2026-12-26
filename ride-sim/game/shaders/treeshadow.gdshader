shader_type spatial;
render_mode cull_disabled;
// Shadow of a tree: solid leaf shapes. No transparency test, so the card can skip what is already covered.
#include "plant.gdshaderinc"
void vertex() {
	vec3 o = MODEL_MATRIX[3].xyz; float d = distance(o.xz, lod_origin.xz); vec3 p = sway(VERTEX, CUSTOM0.g, INSTANCE_CUSTOM.x * 6.28, o);
	VERTEX = d >= band.x && d < band.y ? p : vec3(0.0, -1e5, 0.0);
}
