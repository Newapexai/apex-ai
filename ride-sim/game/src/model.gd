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
		var mi := MeshInstance3D.new(); mi.mesh = m; mi.material_override = mat; mi.position = pv; mi.name = nm; add_child(mi); nodes[nm] = mi
	for i in b.decode_s32(o):
		var q := o + 4 + i * 44; marks[b.slice(q, q + 32).get_string_from_ascii()] = Vector3(b.decode_float(q + 32), b.decode_float(q + 36), b.decode_float(q + 40))
