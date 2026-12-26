extends Node3D
## Poles, lamps, signs, shelters, wells, wires. One multimesh per kind and 256 m cell.
enum K { POLE, POLE_LAMP, LAMP_CITY, LAMP_DOUBLE, GIVE, MAIN, CROSS, S30, S50, S90, TOWN, STOP, SHELTER, BENCH, BIN, CONTAINER, WELL, CRUCIFIX, TOWER, SIGNAL, KM, CURVE, GUARD, SBUS, DELIN, STREET }
const HALF := 2048.0
const CELL := 256.0
const RANGE := { K.POLE: 650.0, K.POLE_LAMP: 650.0, K.LAMP_CITY: 650.0, K.TOWER: 2600.0, K.SHELTER: 500.0, K.WELL: 400.0, K.CRUCIFIX: 400.0, K.CONTAINER: 350.0, K.TOWN: 400.0, K.BENCH: 160.0, K.DELIN: 260.0 }
const RADIUS := { K.POLE: 0.14, K.POLE_LAMP: 0.14, K.LAMP_CITY: 0.17, K.WELL: 0.68, K.CRUCIFIX: 0.55, K.DELIN: 0.06, K.TOWER: 1.6, K.BENCH: 0.35 }
var data: PackedFloat32Array
var lamps: Array[Vector3] = []
var lamp_col: Array[Color] = []
var _solid := {}                 # Vector2i of 32 m -> [[x, z, radius], ...]
var _lights: Array[SpotLight3D] = []
var _last := Vector2(1e9, 0)
var max_lights := 40
var shadow_lights := 2

func _ready() -> void:
	var f := FileAccess.get_file_as_bytes("res://world/propmesh.bin"); var o := 4; var meshes := []
	var bm: Array[Material] = [ShaderMaterial.new(), ShaderMaterial.new(), ShaderMaterial.new()]
	bm[0].shader = load("res://shaders/building.gdshader"); bm[0].set_shader_parameter("albedo_arr", load("res://tex/build_albedo.webp")); bm[0].set_shader_parameter("normal_arr", load("res://tex/build_normal.webp"))
	bm[1].shader = load("res://shaders/sign.gdshader"); bm[1].set_shader_parameter("signs", load("res://tex/signs.webp")); bm[1].set_shader_parameter("names", load("res://tex/street_names.webp"))
	bm[2].shader = load("res://shaders/lamp.gdshader")
	for t in f.decode_s32(0):
		var m := ArrayMesh.new()
		for s in 3:
			var nv := f.decode_s32(o); var ni := f.decode_s32(o + 4); o += 8
			if nv == 0: continue
			var a := []; a.resize(Mesh.ARRAY_MAX)
			a[Mesh.ARRAY_VERTEX] = f.slice(o, o + nv * 12).to_vector3_array(); o += nv * 12
			a[Mesh.ARRAY_NORMAL] = f.slice(o, o + nv * 12).to_vector3_array(); o += nv * 12
			a[Mesh.ARRAY_TEX_UV] = f.slice(o, o + nv * 8).to_vector2_array(); o += nv * 8
			a[Mesh.ARRAY_CUSTOM0] = f.slice(o, o + nv * 4); o += nv * 4
			a[Mesh.ARRAY_CUSTOM1] = f.slice(o, o + nv * 4); o += nv * 4
			a[Mesh.ARRAY_INDEX] = f.slice(o, o + ni * 4).to_int32_array(); o += ni * 4
			m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT))
			m.surface_set_material(m.get_surface_count() - 1, bm[s])
		meshes.append(m)
	var b := FileAccess.get_file_as_bytes("res://world/props.bin"); var n := b.decode_s32(0)
	data = b.slice(4, 4 + n * 24).to_float32_array()
	var groups := {}
	for i in n:
		var q := i * 6; var k := int(data[q]); var x := data[q + 1]; var z := data[q + 3]
		if meshes[k].get_surface_count() == 0: continue
		var key := Vector3i(int((x + HALF) / CELL), int((z + HALF) / CELL), k)
		if not groups.has(key): groups[key] = []
		groups[key].append(i)
		var r := data[q + 4]
		if k == K.SHELTER or k == K.CONTAINER:
			for u in ([-1.7, 0.0, 1.7] if k == K.SHELTER else [-1.6, -0.1, 1.4]):
				var v := Vector3(u, 0, 0.75 if k == K.SHELTER else 0.0).rotated(Vector3.UP, r); _add_solid(x + v.x, z + v.z, 0.12 if k == K.SHELTER and u != 0.0 else 0.6)
		else: _add_solid(x, z, RADIUS.get(k, 0.045))
		if k == K.POLE_LAMP or k == K.LAMP_CITY:
			var rnd := fposmod(x * 0.731 + z * 0.417, 1.0)
			if rnd < 0.06: continue                  # some are always out
			var v := Vector3(0, 8.3, -1.72).rotated(Vector3.UP, r) if k == K.POLE_LAMP else Vector3(0, 8.85, -1.95).rotated(Vector3.UP, r)
			lamps.append(Vector3(x, data[q + 2], z) + v); lamp_col.append(Color(1.0, 0.65, 0.35) if _warm(k, rnd) else Color(1.0, 0.90, 0.75))
	for key: Vector3i in groups:
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; mm.mesh = meshes[key.z]; mm.instance_count = groups[key].size()
		for j in groups[key].size():
			var q: int = groups[key][j] * 6; var x := data[q + 1]; var z := data[q + 3]; var rnd := fposmod(x * 0.731 + z * 0.417, 1.0); var lean := 0.012 if key.z != K.TOWER else 0.0
			mm.set_instance_transform(j, Transform3D(Basis(Vector3.UP, data[q + 4]) * Basis.from_euler(Vector3((rnd - 0.5) * lean * 2.0, 0, (fposmod(rnd * 7.0, 1.0) - 0.5) * lean * 2.0)), Vector3(x, data[q + 2], z)))
			mm.set_instance_custom_data(j, Color(data[q + 5], rnd, 1.0 if _warm(key.z, rnd) else 0.0, 0))
		var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.visibility_range_end = RANGE.get(key.z, 220.0) + CELL * 0.7; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		add_child(mi)
	_wires()
	for i in max_lights:
		var l := SpotLight3D.new(); l.spot_range = 21.0; l.spot_angle = 68.0; l.spot_angle_attenuation = 0.9; l.spot_attenuation = 1.35; l.light_energy = 0.0; l.light_specular = 0.6; l.shadow_enabled = false; l.light_size = 0.15
		l.rotation.x = -PI / 2; l.visible = false; add_child(l); _lights.append(l)

func _warm(k: int, rnd: float) -> bool: return k == K.POLE_LAMP and rnd < 0.55

func _add_solid(x: float, z: float, r: float) -> void:
	var k := Vector2i(int((x + HALF) / 32.0), int((z + HALF) / 32.0))
	if not _solid.has(k): _solid[k] = []
	_solid[k].append([x, z, r])

func solids(x: float, z: float) -> Array:
	var out := []; var c := Vector2i(int((x + HALF) / 32.0), int((z + HALF) / 32.0))
	for j in range(-1, 2):
		for i in range(-1, 2):
			for s in _solid.get(c + Vector2i(i, j), []):
				if absf(s[0] - x) < 6.0 and absf(s[1] - z) < 6.0: out.append(s)
	return out

func _wires() -> void:
	var b := FileAccess.get_file_as_bytes("res://world/wires.bin"); var n := b.decode_s32(0); var w := b.slice(4, 4 + n * 28).to_float32_array()
	var v := PackedVector3Array(); var idx := PackedInt32Array(); var seg := 14
	for i in seg + 1: v.append(Vector3(float(i) / seg, -1, 0)); v.append(Vector3(float(i) / seg, 1, 0))
	for i in seg: idx.append_array([i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2])
	var a := []; a.resize(Mesh.ARRAY_MAX); a[Mesh.ARRAY_VERTEX] = v; a[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	var mat := ShaderMaterial.new(); mat.shader = load("res://shaders/wire.gdshader"); m.surface_set_material(0, mat)
	var g := {}
	for i in n:
		var o := i * 7; var k := Vector2i(int((w[o] + HALF) / CELL), int((w[o + 2] + HALF) / CELL))
		if not g.has(k): g[k] = {"t": [], "lo": Vector3.INF, "hi": -Vector3.INF}
		var p := Vector3(w[o], w[o + 1], w[o + 2]); var q := Vector3(w[o + 3], w[o + 4], w[o + 5]); var line := w[o + 6] > 2.0; var l := p.distance_to(q)
		if line: p.y += 0.72; q.y += 0.72
		var sag := l * (0.022 if line else 0.045) + 0.05
		for s in ([-0.58, -0.2, 0.2, 0.58] if line else [0.0]):
			g[k].t.append(Transform3D(Vector3(q.x - p.x, q.y - p.y, q.z - p.z), Vector3(s, sag * (1.0 + 0.12 * sin(p.x + s * 9.0)), 0.006 if line else 0.009), Vector3.ZERO, p))
		g[k].lo = g[k].lo.min(p).min(q); g[k].hi = g[k].hi.max(p).max(q)
	for k in g:
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = m; mm.instance_count = g[k].t.size()
		for i in g[k].t.size(): mm.set_instance_transform(i, g[k].t[i])
		var mi := MultiMeshInstance3D.new(); mi.multimesh = mm; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; mi.custom_aabb = AABB(g[k].lo - Vector3(1, 3, 1), g[k].hi - g[k].lo + Vector3(2, 4, 2)); mi.visibility_range_end = 420.0 + CELL * 0.7
		add_child(mi)

var _lit := -1.0
func update(p: Vector3, _dt: float) -> void:
	var on: float = get_parent().sky.night
	if absf(on - _lit) < 0.01 and Vector2(p.x, p.z).distance_squared_to(_last) < 36.0: return
	_last = Vector2(p.x, p.z); _lit = on
	if on < 0.05:
		for l in _lights: l.visible = false
		return
	var near := []
	for i in lamps.size():
		var d := Vector2(lamps[i].x - p.x, lamps[i].z - p.z).length_squared()
		if d < 32400.0: near.append([d, i])
	near.sort_custom(func(a, b): return a[0] < b[0])
	for i in _lights.size():
		var l := _lights[i]; l.visible = i < near.size() and i < max_lights
		if l.visible:
			var j: int = near[i][1]; l.position = lamps[j]; l.light_color = lamp_col[j]; l.light_energy = 105.0 * on * (1.0 - smoothstep(130.0, 178.0, sqrt(near[i][0]))); l.shadow_enabled = i < shadow_lights
