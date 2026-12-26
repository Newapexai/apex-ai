shader_type spatial;
render_mode cull_back, diffuse_burley;
#include "vehicle.gdshaderinc"
#include "vehicle_frag.gdshaderinc"
void vertex() { op = VERTEX; on = NORMAL; mat_id = int(CUSTOM0.r * 255.0 + 0.5); vao = CUSTOM0.g; }
