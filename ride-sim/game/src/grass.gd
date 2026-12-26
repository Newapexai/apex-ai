extends Node3D
## Three rings of grass cells that follow the camera. All placement decisions are made on the GPU.
const RINGS := [[8.0, 0.0, 17.0, 620, 1.0, 3], [16.0, 17.0, 46.0, 560, 1.45, 2], [32.0, 46.0, 105.0, 620, 2.3, 1]]    # cell size, band start, band end, clumps per cell, size, cards
var mats := []
var _sets := []
var density := 1.0
var _last := Vector2(1e9, 0)

func _ready() -> void:
	_build()

func set_density(d: float) -> void:
	if is_equal_approx(d, density): return
	density = d
	_clear(); _build(); _last = Vector2(1e9, 0)

func _clear() -> void:
	for s in _sets:
		for i in s.inst: RenderingServer.free_rid(i)
		RenderingServer.free_rid(s.mm)
	_sets.clear(); mats.clear()

func _build() -> void:
	var rng := RandomNumberGenerator.new()
	for r in RINGS:
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/grass.gdshader")
		m.set_shader_parameter("height_tex", Ground.height_tex); m.set_shader_parameter("tiles_tex", Ground.tiles_tex); m.set_shader_parameter("page_tex", Ground.page_tex); m.set_shader_parameter("relief_tex", Ground.relief_tex)
		m.set_shader_parameter("cover_tex", load("res://world/cover.png")); m.set_shader_parameter("tint_tex", load("res://world/tint.png"))
		m.set_shader_parameter("leaf_albedo", load("res://tex/leaf_albedo.webp")); m.set_shader_parameter("leaf_normal", load("res://tex/leaf_normal.webp"))
		m.set_shader_parameter("h_range", Vector2(Ground.meta.h0, Ground.meta.h1 - Ground.meta.h0)); m.set_shader_parameter("band", Vector2(r[1], r[2])); m.set_shader_parameter("size_k", r[4]); m.set_shader_parameter("soft", 3.0 if r[1] == 0.0 else 8.0)
		mats.append(m)
		var mesh := _clump(r[5]); mesh.surface_set_material(0, m)
		rng.seed = 7
		var n := int(r[3] * density); var c: float = r[0]; var buf := PackedFloat32Array(); var g := int(ceil(sqrt(n)))
		if n < 4: continue
		for i in n:
			var x := (float(i % g) + rng.randf()) / g * c; var z := (float(i / g) + rng.randf()) / g * c
			buf.append_array([1, 0, 0, x, 0, 1, 0, 0, 0, 0, 1, z])
		var mm := RenderingServer.multimesh_create()
		RenderingServer.multimesh_allocate_data(mm, n, RenderingServer.MULTIMESH_TRANSFORM_3D)
		RenderingServer.multimesh_set_mesh(mm, mesh.get_rid()); RenderingServer.multimesh_set_buffer(mm, buf)
		_sets.append({"mm": mm, "mesh": mesh, "cell": c, "far": r[2], "near": r[1], "inst": []})

func _clump(cards: int) -> ArrayMesh:
	var v := PackedVector3Array(); var n := PackedVector3Array(); var u := PackedVector2Array(); var idx := PackedInt32Array()
	for k in cards:
		var a := PI * k / cards + 0.3; var d := Vector3(cos(a), 0, sin(a)); var nn := Vector3(-d.z, 0, d.x); var o := nn * (0.10 * (k - (cards - 1) * 0.5))
		for j in 3:
			var y := j * 0.5
			for s in 2:
				v.append(d * (s - 0.5) + o + nn * y * y * 0.12 + Vector3(0, y, 0)); n.append(nn); u.append(Vector2(s, 1.0 - y))
		var b := k * 6
		idx.append_array([b, b + 1, b + 2, b + 1, b + 3, b + 2, b + 2, b + 3, b + 4, b + 3, b + 5, b + 4])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX); arr[Mesh.ARRAY_VERTEX] = v; arr[Mesh.ARRAY_NORMAL] = n; arr[Mesh.ARRAY_TEX_UV] = u; arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m

func update(p: Vector3, _dt: float) -> void:
	if Vector2(p.x, p.z).distance_squared_to(_last) < 4.0: return
	_last = Vector2(p.x, p.z)
	for s in _sets:
		var c: float = s.cell; var r := int(ceil((s.far + 2.0) / c)); var cx := int(floor(p.x / c)); var cz := int(floor(p.z / c)); var used := 0
		for z in range(cz - r, cz + r + 1):
			for x in range(cx - r, cx + r + 1):
				var dx := maxf(maxf(x * c - p.x, p.x - x * c - c), 0.0); var dz := maxf(maxf(z * c - p.z, p.z - z * c - c), 0.0)
				var fx := maxf(absf(x * c - p.x), absf(x * c + c - p.x)); var fz := maxf(absf(z * c - p.z), absf(z * c + c - p.z))
				if dx * dx + dz * dz > (s.far + 2.0) * (s.far + 2.0) or sqrt(fx * fx + fz * fz) < s.near - 10.0: continue
				if used == s.inst.size():
					var i := RenderingServer.instance_create2(s.mm, get_world_3d().scenario)
					RenderingServer.instance_geometry_set_cast_shadows_setting(i, RenderingServer.SHADOW_CASTING_SETTING_OFF)
					s.inst.append(i)
				var y := Ground.base_height(x * c + c * 0.5, z * c + c * 0.5)
				RenderingServer.instance_set_transform(s.inst[used], Transform3D(Basis.IDENTITY, Vector3(x * c, y, z * c)))
				RenderingServer.instance_set_custom_aabb(s.inst[used], AABB(Vector3(-0.5, -c * 0.4 - 1.0, -0.5), Vector3(c + 1, c * 0.8 + 3.0, c + 1)))
				RenderingServer.instance_set_visible(s.inst[used], true); used += 1
		for k in range(used, s.inst.size()): RenderingServer.instance_set_visible(s.inst[k], false)

func _exit_tree() -> void:
	_clear()
