extends Node3D
## Development tool: stills of the machines. args: out=DIR model=surron views="name:cx,cy,cz,tx,ty,tz,fov;..."
var views := []; var i := -1; var wait := 0; var out := "user://"; var cam := Camera3D.new(); var sky; var hour := 10.5
func _ready() -> void:
	var mname := "surron"; var rider := false; var fp := false; var st := [0.0, 0.0, 0.0, 0.0]
	for a in OS.get_cmdline_user_args():
		if a.begins_with("out="): out = a.substr(4)
		if a.begins_with("model="): mname = a.substr(6)
		if a.begins_with("hour="): hour = float(a.substr(5))
		if a.begins_with("rider="): rider = true; fp = a == "rider=fp"
		if a.begins_with("st="): st = Array(a.substr(3).split(",")).map(func(v): return float(v))
		if a.begins_with("views="):
			for s in a.substr(6).split(";"): views.append([s.split(":")[0], Array(s.split(":")[1].split(",")).map(func(v): return float(v))])
	sky = load("res://src/sky.gd").new(); add_child(sky); sky.hour = hour; sky.cloud = 0.3; sky.apply(); sky.env.sky.process_mode = Sky.PROCESS_MODE_QUALITY; sky.env.sky.radiance_size = Sky.RADIANCE_SIZE_128; sky.sun.directional_shadow_max_distance = 12.0; sky.env.ssao_enabled = false
	var m := Machine.new(mname); m.name = "machine"; add_child(m); m.set_state(deg_to_rad(st[0]), 0, 0, st[1], st[2], st[3])
	if rider: var r := Rider.new(m); add_child(r); r.on_lever = {1: 1.0 if st[2] > 0 else 0.0, -1: 1.0 if st[3] > 0 else 0.0}; r.pose(st[1], st[2], st[3], 0, 0, Vector3.ZERO, 0); r.first_person(fp); print("eye ", r.eye, " chest ", r.chest)
	if mname == "surron": m.mat.set_shader_parameter("paint", Color(0.56, 0.62, 0.27))
	var g := MeshInstance3D.new(); var p := PlaneMesh.new(); p.size = Vector2(60, 60); g.mesh = p; var sm := StandardMaterial3D.new(); sm.albedo_color = Color(0.42, 0.41, 0.40); sm.roughness = 0.9; g.material_override = sm; add_child(g)
	add_child(cam); cam.near = 0.03; cam.current = true; get_viewport().msaa_3d = Viewport.MSAA_2X; _next()
func _next() -> void:
	i += 1; wait = 0
	if i >= views.size(): get_tree().quit(); return
	var v: Array = views[i][1]; cam.fov = v[6]; cam.look_at_from_position(Vector3(v[0], v[1], v[2]), Vector3(v[3], v[4], v[5]), Vector3.UP)
func _process(_d: float) -> void:
	wait += 1
	if wait == 3: get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, views[i][0]]); print(views[i][0], " ", Time.get_ticks_msec()); _next()
