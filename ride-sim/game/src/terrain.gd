extends Node3D
## Quadtree terrain with continuous level of detail. Every node shares one 64 x 64 grid mesh and one material.
const LEVELS := 9
const LEAF := 16.0
const HALF := 2048.0
var material: ShaderMaterial
var _mesh: ArrayMesh
var _pool: Array[RID] = []
var _used := 0
var _last := Vector3(1e9, 0, 0)
var detail := 2.1
var _ranges := PackedFloat32Array()

func _ready() -> void:
	material = ShaderMaterial.new()
	material.shader = load("res://shaders/terrain.gdshader")
	material.set_shader_parameter("height_tex", Ground.height_tex)
	material.set_shader_parameter("tiles_tex", Ground.tiles_tex)
	material.set_shader_parameter("page_tex", Ground.page_tex)
	material.set_shader_parameter("relief_tex", Ground.relief_tex)
	material.set_shader_parameter("h_range", Vector2(Ground.meta.h0, Ground.meta.h1 - Ground.meta.h0))
	for n in ["cover", "info", "roads", "tint"]:
		material.set_shader_parameter(n + "_tex", load("res://world/%s.png" % n))
	material.set_shader_parameter("albedo_arr", load("res://tex/ground_albedo.webp"))
	material.set_shader_parameter("normal_arr", load("res://tex/ground_normal.webp"))
	_mesh = _grid(64)
	set_detail(detail)

func set_detail(d: float) -> void:
	detail = d
	_ranges.clear()
	for l in LEVELS: _ranges.append(LEAF * pow(2.0, l) * d)
	_last = Vector3(1e9, 0, 0)
	material.set_shader_parameter("morph_k", d)

func _grid(n: int) -> ArrayMesh:
	var v := PackedVector3Array(); var idx := PackedInt32Array()
	for j in n + 1:
		for i in n + 1: v.append(Vector3(float(i) / n, 0, float(j) / n))
	for j in n:
		for i in n:
			var a := j * (n + 1) + i; var b := a + 1; var c := a + n + 1; var d := c + 1
			if (i + j) & 1: idx.append_array([a, b, c, b, d, c])
			else: idx.append_array([a, b, d, a, d, c])
	var arr := []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v; arr[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	m.surface_set_material(0, material)
	return m

func update(cam: Vector3) -> void:
	if Vector2(cam.x - _last.x, cam.z - _last.z).length_squared() < 1.0: return
	_last = cam
	RenderingServer.global_shader_parameter_set("lod_origin", cam)
	_used = 0
	_select(-HALF, -HALF, LEVELS - 1, cam)
	for i in range(_used, _pool.size()): RenderingServer.instance_set_visible(_pool[i], false)

func _select(x: float, z: float, l: int, cam: Vector3) -> void:
	var s := LEAF * (1 << l)
	if l > 0:
		var dx := maxf(maxf(x - cam.x, cam.x - x - s), 0.0); var dz := maxf(maxf(z - cam.z, cam.z - z - s), 0.0)
		if dx * dx + dz * dz < _ranges[l - 1] * _ranges[l - 1]:
			var h := s * 0.5
			_select(x, z, l - 1, cam); _select(x + h, z, l - 1, cam); _select(x, z + h, l - 1, cam); _select(x + h, z + h, l - 1, cam)
			return
	if _used == _pool.size():
		var r := RenderingServer.instance_create2(_mesh.get_rid(), get_world_3d().scenario)
		RenderingServer.instance_geometry_set_cast_shadows_setting(r, RenderingServer.SHADOW_CASTING_SETTING_OFF)
		_pool.append(r)
	var i := _pool[_used]
	_used += 1
	var mm := Ground.node_range(x, z, s)
	RenderingServer.instance_set_visible(i, true)
	RenderingServer.instance_set_custom_aabb(i, AABB(Vector3(0, mm.x, 0), Vector3(1, mm.y - mm.x, 1)))
	RenderingServer.instance_set_transform(i, Transform3D(Basis.from_scale(Vector3(s, 1, s)), Vector3(x, 0, z)))

func _exit_tree() -> void:
	for r in _pool: RenderingServer.free_rid(r)
