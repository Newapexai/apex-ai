extends Node3D
## Real tree positions. Near cells draw three mesh detail levels, everything further is an impostor quad.
const CELL := 64.0
const HALF := 2048.0
const NAMES := ["oak", "linden", "acacia", "walnut", "poplar", "fruit", "spruce", "birch", "bush", "vine"]
var species := []                       # [height, extent, [mesh lod0..2] ] for every species variant
var data: PackedFloat32Array
var start: PackedInt32Array
var mats: Array[ShaderMaterial] = []
var imp_mat := ShaderMaterial.new()
const SOFT := [4.0, 8.0, 14.0]
var _cells := {}                 # cell -> [trees x, trees z, per variant [tree numbers, transforms], per level and variant [instance, multimesh], per level what is shown]
var _todo: Array[Vector2i] = []; var _eye := Vector2.ZERO
var _last := Vector2(1e9, 0)
var bands := [0.0, 26.0, 75.0, 170.0]
var scale_lod := 1.0
var _imp: Array[RID] = []
var _keep := []

func _ready() -> void:
	var f := FileAccess.get_file_as_bytes("res://world/plants.bin")
	var o := 8
	for s in f.decode_s32(0):
		for v in f.decode_s32(4):
			var h := f.decode_float(o); var ext := Vector3(f.decode_float(o + 4), f.decode_float(o + 8), f.decode_float(o + 12)); o += 16
			var l := []; var sh := []
			for k in 3:
				var nv := f.decode_s32(o); var ni := f.decode_s32(o + 4); o += 8
				var a := []
				a.resize(Mesh.ARRAY_MAX)
				a[Mesh.ARRAY_VERTEX] = f.slice(o, o + nv * 12).to_vector3_array(); o += nv * 12
				a[Mesh.ARRAY_NORMAL] = f.slice(o, o + nv * 12).to_vector3_array(); o += nv * 12
				a[Mesh.ARRAY_TEX_UV] = f.slice(o, o + nv * 8).to_vector2_array(); o += nv * 8
				a[Mesh.ARRAY_CUSTOM0] = f.slice(o, o + nv * 4); o += nv * 4
				a[Mesh.ARRAY_INDEX] = f.slice(o, o + ni * 4).to_int32_array(); o += ni * 4
				var m := ArrayMesh.new()
				m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
				l.append(m)
				if k == 1: sh.append(_solid_leaves(a, 6, 0.22)); sh.append(_solid_leaves(a, 4, 0.27))
				elif k == 2: sh.append(_solid_leaves(a, 2, 0.40))
			species.append([h, ext, l + sh])
	for k in 6:       # three detail levels, then their three shadows
		if k < 3: mats.append(make_material())
		else: var m := ShaderMaterial.new(); m.shader = load("res://shaders/treeshadow.gdshader"); mats.append(m)
	imp_mat.shader = load("res://shaders/impostor.gdshader")
	if ResourceLoader.exists("res://tex/impostor_albedo.webp"):
		imp_mat.set_shader_parameter("atlas_albedo", load("res://tex/impostor_albedo.webp")); imp_mat.set_shader_parameter("atlas_normal", load("res://tex/impostor_normal.webp"))
	set_lod(1.0)
	var b := FileAccess.get_file_as_bytes("res://world/trees.bin")
	var n := b.decode_s32(0)
	start = b.slice(4, 4 + 4097 * 4).to_int32_array()
	data = b.slice(4 + 4097 * 4, 4 + 4097 * 4 + n * 24).to_float32_array()
	_build_impostors()

## Every leaf card becomes a few solid triangles inside its outline. Sunlight through a crown is a pattern of soft spots
## of about this size anyway, and solid shapes cost a fraction of transparent ones in the shadow maps.
func _solid_leaves(a: Array, cnt: int, r: float) -> ArrayMesh:
	var P: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var C: PackedByteArray = a[Mesh.ARRAY_CUSTOM0]; var I: PackedInt32Array = a[Mesh.ARRAY_INDEX]; var v := PackedVector3Array(); var c := PackedByteArray(); var rng := RandomNumberGenerator.new(); rng.seed = 5; var i := 0
	while i < I.size():
		var q := I[i]
		if C[q * 4 + 2] < 128:
			for j in 3: var w := I[i + j]; v.append(P[w]); c.append_array(C.slice(w * 4, w * 4 + 4))
			i += 3; continue
		var o := P[q]; var x := P[I[i + 1]] - o; var y := P[I[i + 2]] - o; var cc := C.slice(q * 4, q * 4 + 4); i += 6
		for j in cnt:
			var an := (j + rng.randf() * 0.7) * TAU / cnt; var d := 0.30 * sqrt(rng.randf_range(0.15, 1.0)); var cx := 0.5 + cos(an) * d; var cy := 0.5 + sin(an) * d; var t := rng.randf() * TAU; var rr := r * rng.randf_range(0.75, 1.25)
			for e in 3: v.append(o + x * (cx + cos(t + e * 2.1) * rr) + y * (cy + sin(t + e * 2.1) * rr)); c.append_array(cc)
	var s := []; s.resize(Mesh.ARRAY_MAX); s[Mesh.ARRAY_VERTEX] = v; s[Mesh.ARRAY_CUSTOM0] = c; var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, s, [], {}, Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT); return m

static func make_material() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/tree.gdshader")
	for t in ["leaf_albedo", "leaf_normal", "bark_albedo", "bark_normal"]: m.set_shader_parameter(t, load("res://tex/%s.webp" % t))
	return m

func set_lod(k: float) -> void:
	scale_lod = k
	for i in 6:
		var j := i % 3; mats[i].set_shader_parameter("band", Vector2(bands[j], bands[j + 1]) * k); mats[i].set_shader_parameter("soft", SOFT[j] * k)
	imp_mat.set_shader_parameter("near_end", bands[3] * k)
	_last = Vector2(1e9, 0)
	for c in _cells.values(): _free_cell(c)
	_cells.clear()

func _variant(i: int) -> int:
	return int(data[i * 6 + 5]) * 2 + (int(data[i * 6 + 4] * 100.0) & 1)

func _append(buf: PackedFloat32Array, i: int, impostor: bool) -> void:
	var o := i * 6; var sp := _variant(i); var h: float = species[sp][0]; var s := data[o + 3] / h; var r := data[o + 4]
	var c := fposmod(r * 37.7, 1.0); var d := fposmod(r * 91.3, 1.0)
	if impostor:
		var ext: Vector3 = species[sp][1]; var w := maxf(ext.x, ext.z) * 2.3 * s
		buf.append_array([w, 0, 0, data[o], 0, data[o + 3] * 1.06, 0, data[o + 1] - 0.15, 0, 0, w, data[o + 2], c, d, r / TAU, sp / 255.0])
	else:
		var cs := cos(r) * s; var sn := sin(r) * s; var sy := s * (0.94 + 0.12 * c)
		var kind := int(data[o + 5]); var white := 1.0 if (kind != 8 and kind != 9 and data[o + 3] < 13.0 and Ground.cover.get_pixel(clampi(int((data[o] + HALF) * 0.5), 0, 2047), clampi(int((data[o + 2] + HALF) * 0.5), 0, 2047)).r < 0.2 and d < 0.62) else 0.0
		buf.append_array([cs, 0, sn, data[o], 0, sy, 0, data[o + 1] - 0.12, -sn, 0, cs, data[o + 2], c, d, r / TAU, white])

func _multimesh(buf: PackedFloat32Array, mesh: RID) -> RID:
	var mm := RenderingServer.multimesh_create()
	RenderingServer.multimesh_allocate_data(mm, buf.size() / 16, RenderingServer.MULTIMESH_TRANSFORM_3D, false, true)
	RenderingServer.multimesh_set_mesh(mm, mesh)
	RenderingServer.multimesh_set_buffer(mm, buf)
	return mm

func _build_impostors() -> void:
	var q := ArrayMesh.new(); var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3(-0.5, 0, 0), Vector3(0.5, 0, 0), Vector3(0.5, 1, 0), Vector3(-0.5, 1, 0)])
	a[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.UP, Vector3.UP, Vector3.UP, Vector3.UP])
	a[Mesh.ARRAY_TEX_UV] = PackedVector2Array([Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0)])
	a[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 2, 1, 0, 3, 2])
	q.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	_keep.append(q)
	for z in range(0, 64, 4):
		for x in range(0, 64, 4):
			var buf := PackedFloat32Array(); var lo := 1e9; var hi := -1e9
			for zz in range(z, z + 4):
				for i in range(start[zz * 64 + x], start[zz * 64 + x + 4]):
					_append(buf, i, true); lo = minf(lo, data[i * 6 + 1]); hi = maxf(hi, data[i * 6 + 1] + data[i * 6 + 3])
			if buf.is_empty(): continue
			var mm := _multimesh(buf, q.get_rid())
			var r := RenderingServer.instance_create2(mm, get_world_3d().scenario)
			RenderingServer.instance_geometry_set_material_override(r, imp_mat.get_rid())
			RenderingServer.instance_set_custom_aabb(r, AABB(Vector3(x * CELL - HALF - 6, lo - 1, z * CELL - HALF - 6), Vector3(268, hi - lo + 3, 268)))
			RenderingServer.instance_geometry_set_cast_shadows_setting(r, RenderingServer.SHADOW_CASTING_SETTING_OFF)
			_imp.append(mm); _imp.append(r)

func update(p: Vector3, _dt: float) -> void:
	_work(700)
	if Vector2(p.x, p.z).distance_squared_to(_last) < 16.0: return
	var jump := Vector2(p.x, p.z).distance_squared_to(_last) > 900.0; _last = Vector2(p.x, p.z); _eye = _last; _todo.clear()
	var far: float = bands[3] * scale_lod + 6.0; var want := {}
	var r := int(ceil(far / CELL)); var cx := int(floor((p.x + HALF) / CELL)); var cz := int(floor((p.z + HALF) / CELL))
	for z in range(maxi(cz - r, 0), mini(cz + r, 63) + 1):
		for x in range(maxi(cx - r, 0), mini(cx + r, 63) + 1):
			var k := z * 64 + x
			if start[k] == start[k + 1]: continue
			var dx := maxf(maxf(x * CELL - HALF - p.x, p.x - x * CELL + HALF - CELL), 0.0); var dz := maxf(maxf(z * CELL - HALF - p.z, p.z - z * CELL + HALF - CELL), 0.0)
			var d := sqrt(dx * dx + dz * dz); var dm := Vector2(maxf(absf(x * CELL - HALF - p.x), absf(x * CELL - HALF + CELL - p.x)), maxf(absf(z * CELL - HALF - p.z), absf(z * CELL - HALF + CELL - p.z))).length()
			if d > far: continue
			want[k] = true
			if not _cells.has(k): _cells[k] = _make_cell(k)
			for l in 6:
				var lo: float = bands[l % 3] * scale_lod - (SOFT[l % 3] * scale_lod + 6.0 if l % 3 > 0 else 1.0); var hi: float = bands[l % 3 + 1] * scale_lod + 6.0; var was: int = _cells[k][3][l]
				if d > hi or dm < lo:
					if was != 0: _show(k, l, 0)
				elif d >= lo and dm <= hi:
					if was != 2: _todo.append(Vector2i(k, l + 8))
				else: _todo.append(Vector2i(k, l))
	for k in _cells.keys():
		if not want.has(k): _free_cell(_cells[k]); _cells.erase(k)
	if jump: _work(1 << 30)

## refills the lists of the cells at the edge of a detail level, a few per frame
func _work(budget: int) -> void:
	while budget > 0 and not _todo.is_empty():
		var t: Vector2i = _todo.pop_back()
		if _cells.has(t.x): budget -= start[t.x + 1] - start[t.x]; _show(t.x, t.y & 7, 2 if t.y >= 8 else 1)
func _show(k: int, l: int, what: int) -> void:
	var c: Array = _cells[k]; var lists: Array = c[1]; c[3][l] = what; var lo := maxf(bands[l % 3] * scale_lod - (SOFT[l % 3] * scale_lod + 6.0), 0.0); var hi: float = bands[l % 3 + 1] * scale_lod + 6.0; lo = lo * lo if l % 3 > 0 else -1.0; hi *= hi
	for v in lists.size():
		var e: Array = c[2][l][v]
		if what == 0: RenderingServer.instance_set_visible(e[0], false); continue
		var src: PackedFloat32Array = lists[v]; var n := src.size() / 16; var buf := src; var m := n
		if what == 1:
			buf = PackedFloat32Array(); m = 0
			for i in n:
				var dx := src[i * 16 + 3] - _eye.x; var dz := src[i * 16 + 11] - _eye.y; var q := dx * dx + dz * dz
				if q > lo and q < hi: buf.append_array(src.slice(i * 16, i * 16 + 16)); m += 1
			if m > 0: buf.resize(n * 16)
		if m > 0: RenderingServer.multimesh_set_buffer(e[1], buf); RenderingServer.multimesh_set_visible_instances(e[1], m)
		RenderingServer.instance_set_visible(e[0], m > 0)

func _make_cell(k: int) -> Array:
	var by := {}; var lo := 1e9; var hi := -1e9
	for i in range(start[k], start[k + 1]):
		var v := _variant(i)
		if not by.has(v): by[v] = PackedFloat32Array()
		var b: PackedFloat32Array = by[v]
		_append(b, i, false); by[v] = b
		lo = minf(lo, data[i * 6 + 1]); hi = maxf(hi, data[i * 6 + 1] + data[i * 6 + 3] * 1.1)
	var box := AABB(Vector3((k % 64) * CELL - HALF - 5, lo - 1, (k / 64) * CELL - HALF - 5), Vector3(CELL + 10, hi - lo + 2, CELL + 10)); var lv := []
	for l in 6:
		var row := []
		for v in by:
			var mm := _multimesh(by[v], species[v][2][l].get_rid()); var r := RenderingServer.instance_create2(mm, get_world_3d().scenario)
			RenderingServer.instance_geometry_set_material_override(r, mats[l].get_rid()); RenderingServer.instance_set_custom_aabb(r, box); RenderingServer.instance_set_visible(r, false)
			RenderingServer.instance_geometry_set_cast_shadows_setting(r, RenderingServer.SHADOW_CASTING_SETTING_OFF if l < 3 else RenderingServer.SHADOW_CASTING_SETTING_SHADOWS_ONLY)
			row.append([r, mm])
		lv.append(row)
	return [box, by.values(), lv, [0, 0, 0, 0, 0, 0]]

func _free_cell(c: Array) -> void:
	for row in c[2]: for e in row: RenderingServer.free_rid(e[0]); RenderingServer.free_rid(e[1])

## trunks within reach of a point, for collisions: [x, z, radius]
func trunks(x: float, z: float, reach: float) -> Array:
	var out := []; var i0 := clampi(int((x + HALF - reach) / CELL), 0, 63); var i1 := clampi(int((x + HALF + reach) / CELL), 0, 63)
	for cz in range(clampi(int((z + HALF - reach) / CELL), 0, 63), clampi(int((z + HALF + reach) / CELL), 0, 63) + 1):
		for i in range(start[cz * 64 + i0], start[cz * 64 + i1 + 1]):
			var o := i * 6
			if absf(data[o] - x) < reach and absf(data[o + 2] - z) < reach and int(data[o + 5]) != 8: out.append([data[o], data[o + 2], 0.02 * data[o + 3]])
	return out

func _exit_tree() -> void:
	for r in _imp: RenderingServer.free_rid(r)
	for c in _cells.values(): _free_cell(c)
