class_name RigModel
extends Node3D
## Loads a machine from models/*.bin: named nodes with pivots plus named points.
var nodes := {}
var marks := {}
var mat: ShaderMaterial
static var detail: TextureLayered

func _init(file := "") -> void:
	if file: load_file(file)

static func make_material(shader := "vehicle") -> ShaderMaterial:
	var m := ShaderMaterial.new(); m.shader = load("res://shaders/%s.gdshader" % shader)
	if detail == null: detail = load("res://tex/detail.webp")
	m.set_shader_parameter("detail", detail)
	return m

func load_file(file: String) -> void:
	mat = make_material()
	var b := FileAccess.get_file_as_bytes("res://models/%s.bin" % file); var o := 4
	for i in b.decode_s32(0):
		var nm := b.slice(o, o + 32).get_string_from_ascii(); o += 32
		var pv := Vector3(b.decode_float(o), b.decode_float(o + 4), b.decode_float(o + 8)); var nv := b.decode_s32(o + 12); var ni := b.decode_s32(o + 16); o += 20
		var a := []; a.resize(Mesh.ARRAY_MAX)
		a[Mesh.ARRAY_VERTEX] = b.slice(o, o + nv * 12).to_vector3_array(); o += nv * 12
		a[Mesh.ARRAY_NORMAL] = b.slice(o, o + nv * 12).to_vector3_array(); o += nv * 12
		a[Mesh.ARRAY_TEX_UV] = b.slice(o, o + nv * 8).to_vector2_array(); o += nv * 8
		a[Mesh.ARRAY_CUSTOM0] = b.slice(o, o + nv * 4); o += nv * 4
		a[Mesh.ARRAY_INDEX] = b.slice(o, o + ni * 4).to_int32_array(); o += ni * 4
		var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
		var mi := MeshInstance3D.new(); mi.mesh = m; mi.material_override = mat; mi.position = pv; mi.name = nm; add_child(mi); nodes[nm] = mi; _light_shadow(mi, a)
	for i in b.decode_s32(o):
		var q := o + 4 + i * 44; marks[b.slice(q, q + 32).get_string_from_ascii()] = Vector3(b.decode_float(q + 32), b.decode_float(q + 36), b.decode_float(q + 40))

## shadows come from a much lighter copy: vertices closer than g are merged, which no shadow map can tell apart
static func light(v: PackedVector3Array, idx: PackedInt32Array, g: float) -> PackedInt32Array:
	var at := {}; var map := PackedInt32Array(); map.resize(v.size()); var n := PackedInt32Array(); var tri := {}
	for i in v.size():
		var k := Vector3i((v[i] / g).round())
		if not at.has(k): at[k] = i
		map[i] = at[k]
	for i in range(0, idx.size(), 3):
		var a := map[idx[i]]; var b := map[idx[i + 1]]; var c := map[idx[i + 2]]
		if a == b or b == c or a == c: continue
		var k := Vector3i(mini(a, mini(b, c)), a + b + c, maxi(a, maxi(b, c)))
		if tri.has(k): continue
		tri[k] = true; n.append(a); n.append(b); n.append(c)
	return n
func _light_shadow(mi: MeshInstance3D, a: Array) -> void:
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; full_tris += a[Mesh.ARRAY_INDEX].size() / 3; var n := light(a[Mesh.ARRAY_VERTEX], a[Mesh.ARRAY_INDEX], 0.012)
	if n.is_empty(): return
	var s := []; s.resize(Mesh.ARRAY_MAX); s[Mesh.ARRAY_VERTEX] = a[Mesh.ARRAY_VERTEX]; s[Mesh.ARRAY_INDEX] = n; var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, s)
	var c := MeshInstance3D.new(); c.mesh = m; c.material_override = shade; c.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; c.layers = 2; mi.add_child(c); shadow_tris += n.size() / 3
static var shade := _two_sided()
static func _two_sided() -> StandardMaterial3D: var s := StandardMaterial3D.new(); s.cull_mode = BaseMaterial3D.CULL_DISABLED; return s
var shadow_tris := 0; var full_tris := 0
