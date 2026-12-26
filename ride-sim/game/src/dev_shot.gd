extends Node3D
## Development tool: renders stills. Arguments after "--": out=DIR shots="name:x,z,yaw,pitch,height,fov,hour,cloud,rain,wet;..."
var world: Node3D
var shots := []
var i := -1
var wait := 0
var out := "user://"
var cam := Camera3D.new()
func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("out="): out = a.substr(4)
		if a.begins_with("shots="):
			for s in a.substr(6).split(";"): shots.append([s.split(":")[0], Array(s.split(":")[1].split(",")).map(func(v): return float(v))])
	world = load("res://src/world.gd").new()
	add_child(world); add_child(cam); cam.near = 0.05; cam.far = 14000.0; cam.current = true
	_next()
func _next() -> void:
	i += 1
	if i >= shots.size(): get_tree().quit(); return
	var v: Array = shots[i][1]
	world.sky.hour = v[6]; world.sky.cloud = v[7]; world.sky.rain = v[8]; world.sky.wet = v[9]; world.sky.pud = v[9]; world.sky.apply()
	var p := Vector3(v[0], 0, v[1]); world.preload_at(p)
	p.y = Ground.height(p.x, p.z) + v[4]
	cam.position = p; cam.rotation = Vector3(deg_to_rad(v[3]), deg_to_rad(v[2]), 0); cam.fov = v[5]
	wait = 0; t0 = Time.get_ticks_msec()
var t0 := 0
func _process(d: float) -> void:
	world.update(cam.global_position, d)
	if world.busy(): wait = 0
	RenderingServer.render_loop_enabled = wait > 0      # draw only once streaming has settled
	wait += 1
	if wait == 4:
		var t := Time.get_ticks_msec()
		get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, shots[i][0]])
		print(Time.get_ticks_msec() - t0, " ms ", "%s draws %d prims %d vram %d MB" % [shots[i][0], RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576])
		_next()
