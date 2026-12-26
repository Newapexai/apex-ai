shader_type spatial;
render_mode cull_back, diffuse_burley;
#include "vehicle.gdshaderinc"
#include "vehicle_frag.gdshaderinc"
// skinned hand: the weave is looked up at the rest position so it does not swim when fingers move
void vertex() { op = CUSTOM1.xyz; on = NORMAL; mat_id = int(CUSTOM0.r * 255.0 + 0.5); vao = CUSTOM0.g; }
