extends Node3D
## Development tool: bakes eight views of every tree into the impostor atlas, one species per frame.
const S := 256
var trees; var vp := SubViewport.new(); var cam := Camera3D.new(); var mis := []; var jobs := []; var a: Image; var b: Image; var step := 0; var env := Environment.new()
func _ready() -> void:
	trees = load("res://src/trees.gd").new(); add_child(trees); trees.visible = false
	vp.size = Vector2i(S * 16, S * 2); vp.own_world_3d = true; vp.transparent_bg = true; vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS; add_child(vp); vp.add_child(cam); cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	env.background_mode = Environment.BG_COLOR; env.background_color = Color(0, 0, 0, 0); env.tonemap_mode = Environment.TONE_MAPPER_LINEAR; cam.environment = env
	for i in 8:
		var m := MeshInstance3D.new(); var mt: ShaderMaterial = trees.make_material(); mt.shader = load("res://src/dev_impostor.gdshader"); m.material_override = mt; vp.add_child(m); mis.append(m)
	var n: int = trees.species.size(); a = Image.create(S * 8, S * n, false, Image.FORMAT_RGBA8); b = Image.create(S * 8, S * n, false, Image.FORMAT_RGBA8)
	for s in n:
		for p in 2: jobs.append([s, p])
	_prep()
func _prep() -> void:
	var j: Array = jobs[0]; var sp: Array = trees.species[j[0]]; var h: float = sp[0] * 1.06; var w := maxf(sp[1].x, sp[1].z) * 2.3
	cam.size = h; cam.near = 0.1; cam.far = 100.0; cam.position = Vector3(0, h * 0.5, 40.0)
	for i in 8:
		# squeeze to a square cell: rotate first, then scale x in the parent frame
		var an := i * TAU / 8.0; var m: MeshInstance3D = mis[i]; m.mesh = sp[2][0]; m.transform = Transform3D(Basis.from_scale(Vector3(h / w, 1, 1)) * Basis(Vector3.UP, -an), Vector3((i - 3.5) * h, 0.15, 0))
		m.material_override.set_shader_parameter("pass_n", j[1]); m.material_override.set_shader_parameter("rot", -an)
func _process(_d: float) -> void:
	step += 1
	if step < 3: return
	step = 0
	var j: Array = jobs.pop_front(); var im := vp.get_texture().get_image(); im.convert(Image.FORMAT_RGBA8); im.resize(S * 8, S, Image.INTERPOLATE_BILINEAR); print(j, " ", Time.get_ticks_msec())
	(a if j[1] == 0 else b).blit_rect(im, Rect2i(0, 0, S * 8, S), Vector2i(0, j[0] * S))
	if jobs.is_empty():
		a.save_png("res://../_imp_a.png"); b.save_png("res://../_imp_n.png"); print("impostors baked"); get_tree().quit(); return
	_prep()
