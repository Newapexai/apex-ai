extends Node3D
## Streams 128 m chunks of buildings, fences, kerbs and road paint. Decoding and mesh building run on worker threads.
const C := 128.0
const HALF := 2048.0
const N := 32
var near_dist := 200.0
var far_dist := 1300.0
var mats: Array[Material] = []
var deco_mat: Material
var _file: FileAccess
var _index: PackedInt32Array
var _state := {}           # Vector2i -> 0 loading, 1 far, 2 near
var _nodes := {}           # Vector2i -> [near nodes..., far nodes...]
var _pending := {}
var _lock := Mutex.new()
var walls := {}            # Vector2i -> PackedFloat32Array of x1 z1 x2 z2 height ground
var _raw := {}
signal idle

func _ready() -> void:
	_file = FileAccess.open("res://world/chunks.bin", FileAccess.READ)
	_index = _file.get_buffer(1024 * 12).to_int32_array()
	for s in ["building", "building_cut", "window"]:
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/%s.gdshader" % s)
		m.set_shader_parameter("albedo_arr", load("res://tex/build_albedo.webp"))
		m.set_shader_parameter("normal_arr", load("res://tex/build_normal.webp"))
		if s == "window":
			m.set_shader_parameter("win_albedo", load("res://tex/win_albedo.webp"))
			m.set_shader_parameter("win_mask", load("res://tex/win_mask.webp"))
		mats.append(m)
	deco_mat = ShaderMaterial.new()
	deco_mat.shader = load("res://shaders/roadpaint.gdshader")
	deco_mat.set_shader_parameter("albedo_arr", load("res://tex/deco_albedo.webp"))
	deco_mat.set_shader_parameter("normal_arr", load("res://tex/deco_normal.webp"))

func busy() -> int:
	return _pending.size()

var _seen := Vector3(1e9, 0, 0); var _more := true
func update(p: Vector3) -> void:
	if not _more and Vector2(p.x - _seen.x, p.z - _seen.z).length_squared() < 36.0: return
	if _pending.size() >= 6: return
	_seen = p; var todo := []
	for z in N:
		for x in N:
			var k := Vector2i(x, z)
			var dx := maxf(absf(x * C - HALF + C * 0.5 - p.x) - C * 0.5, 0.0); var dz := maxf(absf(z * C - HALF + C * 0.5 - p.z) - C * 0.5, 0.0)
			var d := sqrt(dx * dx + dz * dz)
			var want := 2 if d < near_dist else (1 if d < far_dist else 0)
			var have: int = _state.get(k, 0)
			if have == 2 and want == 1 and d < near_dist + 40.0: want = 2       # hysteresis
			if have == 1 and want == 0 and d < far_dist + 80.0: want = 1
			if want != have and not _pending.has(k):
				if want == 0: _drop(k)
				else: todo.append([d, k, want])
	todo.sort_custom(func(a, b): return a[0] < b[0])
	_more = todo.size() > 6 - _pending.size()
	for t in todo.slice(0, 6 - mini(_pending.size(), 6)):
		_request(t[1], t[2])

func _request(k: Vector2i, want: int) -> void:
	var o := (k.y * N + k.x) * 3
	_file.seek(_index[o])
	var z := _file.get_buffer(_index[o + 1]); var n := _index[o + 2]
	_pending[k] = WorkerThreadPool.add_task(func() -> void:
		var r := _parse(z.decompress(n, FileAccess.COMPRESSION_ZSTD), want == 2)
		_finish.call_deferred(k, want, r))

func _parse(b: PackedByteArray, near: bool) -> Dictionary:
	var o := 4 + b.decode_s32(0) * 24
	var r := {"walls": b.slice(4, o).to_float32_array(), "mesh": [], "deco": null}
	var hit := [0, 0]
	for s in 7:
		var nv := b.decode_s32(o); var ni := b.decode_s32(o + 4); o += 8
		var size := nv * 40 + ni * 4
		var use := nv > 0 and ((s < 4) if near else (s >= 4))
		if use:
			var a := []
			a.resize(Mesh.ARRAY_MAX)
			var q := o
			a[Mesh.ARRAY_VERTEX] = b.slice(q, q + nv * 12).to_vector3_array(); q += nv * 12
			a[Mesh.ARRAY_NORMAL] = b.slice(q, q + nv * 12).to_vector3_array(); q += nv * 12
			a[Mesh.ARRAY_TEX_UV] = b.slice(q, q + nv * 8).to_vector2_array(); q += nv * 8
			a[Mesh.ARRAY_CUSTOM0] = b.slice(q, q + nv * 4); q += nv * 4
			a[Mesh.ARRAY_CUSTOM1] = b.slice(q, q + nv * 4); q += nv * 4
			a[Mesh.ARRAY_INDEX] = b.slice(q, q + ni * 4).to_int32_array()
			var f := (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT)
			if s == 0:
				var d := ArrayMesh.new()
				d.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, f)
				r.deco = d
			else:
				var m := ArrayMesh.new()
				m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, f)
				m.surface_set_material(0, mats[(s - 1) % 3])
				r.mesh.append([m, (s - 1) % 3])
		o += size
	if near: r["occ"] = _occluder(r.walls)
	return r

func _occluder(w: PackedFloat32Array) -> ArrayOccluder3D:
	## tall wall segments become occluders for the CPU depth pass
	var v := PackedVector3Array(); var idx := PackedInt32Array()
	for i in range(0, w.size(), 6):
		if w[i + 4] < 8.0 or Vector2(w[i] - w[i + 2], w[i + 1] - w[i + 3]).length() < 7.0: continue
		var k := v.size(); var y := w[i + 5]; var h := 3.0
		v.append_array([Vector3(w[i], y - 0.5, w[i + 1]), Vector3(w[i + 2], y - 0.5, w[i + 3]), Vector3(w[i + 2], y + h, w[i + 3]), Vector3(w[i], y + h, w[i + 1])])
		idx.append_array([k, k + 1, k + 2, k, k + 2, k + 3])
	if v.is_empty(): return null
	var o := ArrayOccluder3D.new()
	o.set_arrays(v, idx)
	return o

func _finish(k: Vector2i, want: int, r: Dictionary) -> void:
	if _pending.has(k): WorkerThreadPool.wait_for_task_completion(_pending[k])      # hands the finished task back
	_pending.erase(k)
	_drop(k)
	var l := []
	for m in r.mesh:
		var n := MeshInstance3D.new()
		n.mesh = m[0]
		if want == 1 and m[1] != 0: n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if m[1] == 2: n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(n); l.append(n)
	if r.deco:
		var n := MeshInstance3D.new()
		n.mesh = r.deco
		n.material_override = deco_mat
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(n); l.append(n)
	if r.get("occ"):
		var n := OccluderInstance3D.new()
		n.occluder = r.occ
		add_child(n); l.append(n)
	_nodes[k] = l
	_state[k] = want
	if want == 2: walls[k] = r.walls

func _drop(k: Vector2i) -> void:
	for n in _nodes.get(k, []): n.queue_free()
	_nodes.erase(k); _state.erase(k); walls.erase(k)

func _exit_tree() -> void:
	for t in _pending.values(): WorkerThreadPool.wait_for_task_completion(t)
	_pending.clear()
