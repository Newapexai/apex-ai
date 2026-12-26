extends Node3D
## Land and city beyond the rideable map, from real elevation, satellite colour and building footprints.
func _ready() -> void:
	var h := FileAccess.get_file_as_bytes("res://world/horizon.bin").decompress(768 * 768 * 4, FileAccess.COMPRESSION_ZSTD).to_float32_array()
	var v := PackedVector3Array(); var n := PackedVector3Array(); var idx := PackedInt32Array(); var st := 4; var m := 768 / st
	for j in m + 1:
		for i in m + 1:
			var a := mini(i * st, 767); var b := mini(j * st, 767); var o := b * 768 + a
			v.append(Vector3(a * 16.0 - 6136.0, h[o], b * 16.0 - 6136.0))
			n.append(Vector3(h[b * 768 + maxi(a - 2, 0)] - h[b * 768 + mini(a + 2, 767)], 64.0, h[maxi(b - 2, 0) * 768 + a] - h[mini(b + 2, 767) * 768 + a]).normalized())
	for j in m:
		for i in m:
			var x := i * 64.0 - 6136.0; var z := j * 64.0 - 6136.0
			if x > -2040.0 and x < 1984.0 and z > -2040.0 and z < 1984.0: continue
			var a := j * (m + 1) + i
			idx.append_array([a, a + 1, a + m + 1, a + 1, a + m + 2, a + m + 1])
	for i in v.size():      # tuck the seam below the detailed ground
		if maxf(absf(v[i].x), absf(v[i].z)) < 2040.0: v[i].y -= 2.5
	var arr := []
	arr.resize(Mesh.ARRAY_MAX); arr[Mesh.ARRAY_VERTEX] = v; arr[Mesh.ARRAY_NORMAL] = n; arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new()
	am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	var mat := ShaderMaterial.new(); mat.shader = load("res://shaders/horizon.gdshader"); mat.set_shader_parameter("albedo_tex", load("res://world/horizon.jpg"))
	var mi := MeshInstance3D.new(); mi.mesh = am; mi.material_override = mat; mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(mi)
	var cnt: int = Ground.meta.far_buildings
	var b := FileAccess.get_file_as_bytes("res://world/far_buildings.bin").decompress(cnt * 32, FileAccess.COMPRESSION_ZSTD).to_float32_array()
	var buf := PackedFloat32Array(); var box := BoxMesh.new()
	for i in cnt:
		var o := i * 8; var c := cos(b[o + 6]); var s := sin(b[o + 6]); var r := b[o + 7]; var g := 0.42 + 0.30 * r
		buf.append_array([c * b[o + 3], 0, s * b[o + 5], b[o], 0, b[o + 4], 0, b[o + 1] + b[o + 4] * 0.5, -s * b[o + 3], 0, c * b[o + 5], b[o + 2], g, g * 0.95, g * 0.86, 1.0])
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_colors = true; mm.mesh = box; mm.instance_count = cnt; mm.buffer = buf
	var fm := ShaderMaterial.new(); fm.shader = load("res://shaders/farbuilding.gdshader")
	var mmi := MultiMeshInstance3D.new(); mmi.multimesh = mm; mmi.material_override = fm; mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(mmi)
func update(_p: Vector3, _dt: float) -> void: pass
