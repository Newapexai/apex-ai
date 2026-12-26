extends Node3D
## The game: world, rider, camera, input, menus. States: menu (machine on show), ride, pause, benchmark.
const STEP := 1.0 / 120.0
const PAINTS := {"surron": [["Black", Color(0.012, 0.012, 0.013)], ["Green", Color(0.56, 0.62, 0.27)], ["White", Color(0.80, 0.80, 0.78)]]}
var world: Node3D; var ride: Ride; var machine: Machine; var rider: Rider; var rig := Node3D.new(); var cam: GoPro; var weather := Weather.new(); var fx: Fx; var roads: Roads; var ui: Node; var sound: Node
var state := "load"; var acc := 0.0; var prev := {}; var lamp := SpotLight3D.new(); var lamp2 := OmniLight3D.new(); var tail := SpotLight3D.new(); var lights := -1; var dash: Dash; var dash_vp: SubViewport; var dash_t := 0.0
var inp := {"thr": 0.0, "bf": 0.0, "br": 0.0, "steer": 0.0, "shift": 0.0, "back": 0.0}; var near_w: Array[Vector4] = []; var near_t := []; var near_at := Vector2(1e9, 0); var fade := 0.0; var orbit := 0.0; var auto: Roads.Follower; var scale_t := 0.0; var gpu := 0.0; var cpu := 0.0; var frame := 0.0
var bench: Dictionary = {}; var _look := Vector2.ZERO

func _ready() -> void:
	for x in OS.get_cmdline_user_args(): if x.begins_with("play="): RenderingServer.render_loop_enabled = false
	for x in OS.get_cmdline_user_args(): if x.begins_with("set="): for q in x.substr(4).split(";"): Cfg.d[q.split(":")[0]] = str_to_var(q.split(":")[1])      # development overrides
	_keys(); get_tree().auto_accept_quit = false; Cfg.window(); world = load("res://src/world.gd").new(); roads = Roads.new(); cam = GoPro.new(); add_child(cam); ui = load("res://src/ui.gd").new(); ui.main = self; add_child(ui); await get_tree().process_frame; await get_tree().process_frame
	add_child(world); weather.name = "weather"; add_child(weather); weather.setup(world.sky); fx = Fx.new(); add_child(fx); add_child(rig); Cfg.apply(world, get_viewport()); Cfg.changed.connect(_changed); RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	lamp.spot_range = 46.0; lamp.spot_angle = 50.0; lamp.spot_angle_attenuation = 3.2; lamp.spot_attenuation = 0.9; lamp.light_color = Color(1.0, 0.96, 0.90); lamp.shadow_enabled = true; lamp.shadow_caster_mask = 0xFFFFD; lamp.shadow_bias = 0.03; lamp.light_volumetric_fog_energy = 1.4; lamp2.omni_range = 4.0; lamp2.light_color = lamp.light_color; tail.spot_range = 5.0; tail.spot_angle = 75.0; tail.rotation.y = PI; tail.light_color = Color(1.0, 0.05, 0.03); rig.add_child(lamp); rig.add_child(lamp2); rig.add_child(tail)
	dash_vp = SubViewport.new(); dash_vp.disable_3d = true; dash_vp.render_target_update_mode = SubViewport.UPDATE_ONCE; dash = Dash.new(); dash_vp.add_child(dash); add_child(dash_vp); sound = load("res://src/sound.gd").new(); sound.main = self; add_child(sound); weather.struck.connect(sound.thunder)
	print("world ", Time.get_ticks_msec()); set_machine(Cfg.d.machine); var sp := spot(0); go_to(sp[0], sp[1]); state = "menu"; ui.show_menu("main"); var a := OS.get_cmdline_user_args(); if "bench" in a: start_bench()
	for x in a:
		if x.begins_with("play="): _dev(x.substr(5))
		if x.begins_with("sim="): _sim(x.substr(4))
		if x.begins_with("rec="): _rec(x.substr(4))

func _keys() -> void:
	var K := {"thr": [KEY_W, KEY_UP], "brake": [KEY_S, KEY_DOWN], "left": [KEY_A, KEY_LEFT], "right": [KEY_D, KEY_RIGHT], "rear": [KEY_SPACE], "lean_back": [KEY_SHIFT], "lean_fwd": [KEY_CTRL], "camera": [KEY_C], "light": [KEY_L], "mode": [KEY_M], "reset": [KEY_R], "hud": [KEY_H], "behind": [KEY_V], "pause": [KEY_ESCAPE], "photo": [KEY_F12], "map": [KEY_TAB]}
	var P := {"thr": [JOY_AXIS_TRIGGER_RIGHT, 1.0], "brake": [JOY_AXIS_TRIGGER_LEFT, 1.0], "left": [JOY_AXIS_LEFT_X, -1.0], "right": [JOY_AXIS_LEFT_X, 1.0], "lean_back": [JOY_AXIS_LEFT_Y, 1.0], "lean_fwd": [JOY_AXIS_LEFT_Y, -1.0], "lx-": [JOY_AXIS_RIGHT_X, -1.0], "lx+": [JOY_AXIS_RIGHT_X, 1.0], "ly-": [JOY_AXIS_RIGHT_Y, -1.0], "ly+": [JOY_AXIS_RIGHT_Y, 1.0]}
	var B := {"rear": JOY_BUTTON_A, "camera": JOY_BUTTON_Y, "light": JOY_BUTTON_X, "mode": JOY_BUTTON_RIGHT_SHOULDER, "reset": JOY_BUTTON_BACK, "pause": JOY_BUTTON_START, "behind": JOY_BUTTON_LEFT_SHOULDER, "map": JOY_BUTTON_DPAD_UP}
	for k in K.keys() + P.keys():
		if not InputMap.has_action(k): InputMap.add_action(k, 0.06)
	for k in K: for c in K[k]: var e := InputEventKey.new(); e.physical_keycode = c; InputMap.action_add_event(k, e)
	for k in P: var e := InputEventJoypadMotion.new(); e.axis = P[k][0]; e.axis_value = P[k][1]; InputMap.action_add_event(k, e)
	for k in B: var e := InputEventJoypadButton.new(); e.button_index = B[k]; InputMap.action_add_event(k, e)

## start places are found on the real street network once, from a rough position
func spot(i: int) -> Array:
	var S := [[Vector2(985, 868), Vector2(0.84, -0.54), 0, "Strada Nicolae Gribov"], [Vector2(1300, -968), Vector2(-1, -0.2), 0, "Strada Alba Iulia"], [Vector2(1394, 237), Vector2(-0.5, -0.8), 0, "Strada Tudor Vladimirescu"], [Vector2(-293, -176), Vector2(-0.34, -0.94), 2, ""], [Vector2(-300, 1500), Vector2(1, -0.4), 0, "Strada Nicolae Testemițanu"], [Vector2(-1100, -470), Vector2(0.88, -0.48), 0, ""], [Vector2(-1000, 1500), Vector2(1, 0), 2, ""]]
	var s: Array = S[clampi(i, 0, S.size() - 1)]; var n := roads.nearest(s[0], s[2], 12, s[3]); var d: Vector2 = n.dir * (1.0 if n.dir.dot(s[1]) >= 0 else -1.0); var p: Vector2 = n.p + Vector2(-d.y, d.x) * minf(roads.width[n.road] * 0.22, 1.7); return [p, atan2(-d.x, -d.y)]

func go_to(p: Vector2, h: float) -> void:
	var q := Vector3(p.x, 0, p.y); Ground.stream(q, true); ride.place(q, h); near_at = Vector2(1e9, 0); cam.snap(); prev = _snap(); acc = 0.0; world.preload_at(ride.pos)

func set_machine(k: String) -> void:
	var at := [ride.pos, ride.yaw, ride.soc] if ride else []; if machine: machine.queue_free(); rider.queue_free()
	Cfg.d.machine = k; ride = Ride.new(k); ride.walls = _walls; ride.round_things = _round; machine = Machine.new(k); rider = Rider.new(machine); rig.add_child(machine); rig.add_child(rider); set_paint(); machine.mat.set_shader_parameter("display_tex", dash_vp.get_texture()); dash.kind = k; dash_vp.size = {"surron": Vector2i(400, 122), "g4": Vector2i(512, 190), "g2m": Vector2i(400, 208)}[k]; dash.size = dash_vp.size
	if at: ride.place(at[0], at[1]); prev = _snap(); cam.snap()
	if sound: sound.set_machine(k)
	ride.assist = Cfg.d.rider_assist; ride.drain = Cfg.d.battery_drain

func _walls(_c: Vector2, _r: float) -> Array[Vector4]: return near_w
func _round(_c: Vector2, _r: float) -> Array: return near_t
func set_paint() -> void: if PAINTS.has(Cfg.d.machine): machine.mat.set_shader_parameter("paint", PAINTS[Cfg.d.machine][clampi(Cfg.d.paint, 0, 2)][1])

func _changed(k: String) -> void:
	match k:
		"preset", "aa": Cfg.d.erase("_scale"); Cfg.apply(world, get_viewport())
		"vsync", "fullscreen": Cfg.window()
		"rider_assist": ride.assist = Cfg.d[k]
		"battery_drain": ride.drain = Cfg.d[k]
		"paint": set_paint()
		"weather": weather.kind = Cfg.d.weather; weather.jump()
		"hour": world.sky.hour = Cfg.d.hour; world.sky.apply()
		"mount": cam.snap()
		"auto_scale": if not Cfg.d.auto_scale: Cfg.d.erase("_scale"); get_viewport().scaling_3d_scale = Cfg.g("scale")

func start_ride(i := -1) -> void:
	if i >= 0: var s := spot(i); go_to(s[0], s[1])
	state = "ride"; ui.hide_menu(); Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if DisplayServer.get_name() != "headless" else Input.MOUSE_MODE_VISIBLE; cam.snap(); prev = _snap(); sound.fade_in()
	if not Cfg.d.seen_help: Cfg.d.seen_help = true; ui.help()
func pause() -> void: state = "pause"; Input.mouse_mode = Input.MOUSE_MODE_VISIBLE; ui.show_menu("pause"); Cfg.save()
func resume() -> void: state = "ride"; ui.hide_menu(); Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
func to_menu() -> void: state = "menu"; Input.mouse_mode = Input.MOUSE_MODE_VISIBLE; ui.show_menu("main"); Cfg.save()
func quit() -> void: Cfg.d.hour = world.sky.hour; Cfg.d.weather = weather.kind; Cfg.save(); state = "load"; sound.stop_all(); await get_tree().create_timer(0.12).timeout; get_tree().quit()
func _notification(w: int) -> void:
	if w == NOTIFICATION_WM_CLOSE_REQUEST: quit()
	elif w == NOTIFICATION_APPLICATION_FOCUS_OUT and state == "ride": pause()

func _unhandled_input(e: InputEvent) -> void:
	if state == "menu" or state == "bench":
		if state == "bench" and e.is_action_pressed("pause"): end_bench(true)
		return
	if e is InputEventMouseMotion and state == "ride": cam.look += Vector2(-e.relative.x, -e.relative.y * (-1.0 if Cfg.d.invert_y else 1.0)) * 0.0022; cam.look = cam.look.clamp(Vector2(-2.6, -0.9), Vector2(2.6, 0.9)); cam.look_t = 1.1
	if e.is_action_pressed("pause"):
		if state == "ride": pause()
		elif state == "pause": resume()
	if state != "ride": return
	if e.is_action_pressed("camera"): Cfg.put("mount", (Cfg.d.mount + 1) % 4); ui.toast(GoPro.MOUNTS[Cfg.d.mount] + " camera")
	if e.is_action_pressed("light"): lights = 1 - int(lamp.visible); ui.toast("Lights on" if lights else "Lights off"); sound.click()
	if e.is_action_pressed("mode"): ride.mode = (ride.mode + 1) % ride.s.modes.size(); ui.toast("Mode " + ride.s.modes[ride.mode][0]); sound.click()
	if e.is_action_pressed("reset"): respawn(true)
	if e.is_action_pressed("hud"): Cfg.put("hud", not Cfg.d.hud)
	if e.is_action_pressed("map"): Cfg.put("hud_map", not Cfg.d.hud_map)
	if e.is_action_pressed("photo"): var f := "user://ride_%s.png" % Time.get_datetime_string_from_system().replace(":", "-"); get_viewport().get_texture().get_image().save_png(f); ui.toast("Picture saved to " + ProjectSettings.globalize_path(f))

func respawn(to_road := false) -> void:
	var p := Vector2(ride.safe.origin.x, ride.safe.origin.z); var h := ride.safe.basis.get_euler().y
	if to_road:
		var n := roads.nearest(Vector2(ride.pos.x, ride.pos.z), 2, 12)
		if n: var d: Vector2 = n.dir * (1.0 if n.dir.dot(Vector2(-sin(ride.yaw), -cos(ride.yaw))) >= 0 else -1.0); p = n.p + Vector2(-d.y, d.x) * minf(roads.width[n.road] * 0.22, 1.7); h = atan2(-d.x, -d.y)
	go_to(p, h); fade = maxf(fade, 0.6)

func _controls(dt: float) -> void:
	var L := Input.get_axis("right", "left"); var a := absf(L); var digital := a > 0.99 or a < 0.01; var s := signf(L) * pow(a, 1.35) * clampf(Cfg.d.steer_sens, 0.3, 2.0); s = clampf(s, -1, 1)
	# keys go to full lock at once, so they are eased in; harder at speed
	var rate := (2.6 if signf(s) == signf(inp.steer) or absf(inp.steer) < 0.02 else 5.5) * lerpf(1.35, 0.85, clampf(absf(ride.v) / 18.0, 0, 1)); if absf(s) < absf(inp.steer): rate = 4.6
	inp.steer = move_toward(inp.steer, s, rate * dt) if digital else lerpf(inp.steer, s, minf(dt * 14.0, 1.0))
	var t := Input.get_action_strength("thr"); var b := Input.get_action_strength("brake"); inp.thr = move_toward(inp.thr, t, dt * (3.6 if t > inp.thr else 9.0)); inp.bf = move_toward(inp.bf, b * (0.0 if ride.v < 0.2 and b > 0 and absf(ride.v) < 0.3 else 1.0), dt * (4.0 if b > inp.bf else 9.0)); inp.br = move_toward(inp.br, maxf(b * 0.85, Input.get_action_strength("rear")), dt * (5.0 if b > 0 or Input.is_action_pressed("rear") else 9.0)); inp.back = b if absf(ride.v) < 0.9 and t < 0.05 else 0.0
	if inp.back > 0.0: inp.bf = 0.0 if ride.v < 0.25 else inp.bf; inp.br = 0.0 if ride.v < 0.25 else inp.br
	inp.shift = move_toward(inp.shift, Input.get_axis("lean_fwd", "lean_back"), dt * 3.5); var lk := Vector2(Input.get_axis("lx+", "lx-"), Input.get_axis("ly+", "ly-") * (-1.0 if Cfg.d.invert_y else 1.0))
	if lk.length() > 0.1: cam.look = cam.look.lerp(Vector2(lk.x * 2.2, lk.y * 0.7), minf(dt * 7.0, 1.0)); cam.look_t = 0.15
	if Input.is_action_pressed("behind"): cam.look.x = PI; cam.look_t = 0.02
	elif absf(cam.look.x) > 2.7: cam.look.x = 0.0

## a careful rider: follows the street, slows for bends
func _autopilot(dt: float) -> void:
	var p := Vector2(ride.pos.x, ride.pos.z); var ah := clampf(ride.v * 1.05, 3.5, 18.0); var t := auto.target(p, ah); var d := (t - p); var h := atan2(-d.x, -d.y); var e := angle_difference(ride.path, h); var t2 := auto_look(p, clampf(ride.v * 2.4, 9.0, 40.0)); var e2 := absf(angle_difference(ride.path, atan2(-(t2 - p).x, -(t2 - p).y)))
	var k := 2.0 * sin(e) / maxf(d.length(), 1.5); var sp := ride.v; var at := k * maxf(sp * sp, 1.0); var lim: float = minf(sp * sp * tan(ride.q_lock) / ride.q_base, lerpf(ride.q_a_hi, ride.q_a_lo, clampf(sp / 20.0, 0, 1))); inp.steer = lerpf(inp.steer, clampf(at / maxf(lim, 0.4), -1, 1), minf(dt * 12.0, 1.0)); var goal := clampf(13.5 - e2 * 17.0 - absf(e) * 14.0, 2.4, 13.5); inp.thr = move_toward(inp.thr, clampf((goal - sp) * 0.7 + 0.12, 0, 1), dt * 3.0); inp.bf = move_toward(inp.bf, clampf((sp - goal - 0.8) * 0.35, 0, 0.8), dt * 4.0); inp.br = inp.bf; inp.shift = 0.0; inp.back = 0.0
	if ride.v < 0.4: stuck += dt
	else: stuck = 0.0
	if stuck > 4.0: stuck = 0.0; respawn(true); auto.start(roads, Vector2(ride.pos.x, ride.pos.z), Vector2(-sin(ride.yaw), -cos(ride.yaw)))
var stuck := 0.0
func auto_look(p: Vector2, ah: float) -> Vector2: var f := Roads.Follower.new(); f.R = roads; f.road = auto.road; f.seg = auto.seg; f.dirn = auto.dirn; f.max_kind = auto.max_kind; f.rng.seed = 7; return f.target(p, ah)

func _snap() -> Dictionary: return {"T": ride.frame(), "tf": ride.travel_f(), "tr": ride.travel_r(), "sf": ride.spin_f, "sr": ride.spin_r, "st": ride.steer}
func _near() -> void:
	var c := Vector2(ride.pos.x, ride.pos.z); if c.distance_to(near_at) < 1.5: return
	near_at = c; near_w.clear(); var k := Vector2i(int((c.x + 2048.0) / 128.0), int((c.y + 2048.0) / 128.0))
	for z in range(-1, 2):
		for x in range(-1, 2):
			var q := k + Vector2i(x, z); var o := Vector2(q) * 128.0 - Vector2(2048, 2048); if c.x < o.x - 6 or c.x > o.x + 134 or c.y < o.y - 6 or c.y > o.y + 134: continue
			var w: PackedFloat32Array = world.chunks.walls.get(q, PackedFloat32Array())
			for i in range(0, w.size(), 6):
				if maxf(w[i], w[i + 2]) < c.x - 4 or minf(w[i], w[i + 2]) > c.x + 4 or maxf(w[i + 1], w[i + 3]) < c.y - 4 or minf(w[i + 1], w[i + 3]) > c.y + 4: continue
				near_w.append(Vector4(w[i], w[i + 1], w[i + 2], w[i + 3]))
	near_t.clear()
	for p in world.parts:
		if p.has_method("trunks"): near_t.append_array(p.trunks(c.x, c.y, 4.0))
		if p.has_method("solids"): near_t.append_array(p.solids(c.x, c.y))

func _process(dt: float) -> void:
	if state == "load": return
	frame = dt; var rid := get_viewport().get_viewport_rid(); gpu = lerpf(gpu, RenderingServer.viewport_get_measured_render_time_gpu(rid), 0.1); cpu = lerpf(cpu, RenderingServer.viewport_get_measured_render_time_cpu(rid) + RenderingServer.get_frame_setup_time_cpu(), 0.1)
	var run := state in ["ride", "bench"]; var d := minf(dt, 0.1)
	if run:
		if state == "bench": _autopilot(d)
		else: _controls(d)
		ride.wet = world.sky.wet; acc += d
		while acc >= STEP:
			acc -= STEP; prev = _snap(); _near(); ride.tick(STEP, inp)
			if sound: sound.note(ride)
		if ride.crash > 0.0:
			fade = clampf((ride.crash - 1.3) * 1.6, 0, 1)
			if ride.crash < 0.03 and state == "ride": ui.toast(ride.why.capitalize()); cam.kick(-1.6, 2.2)
			if ride.crash > 2.1: respawn(false); fade = 1.0
		else: fade = move_toward(fade, 0.0, d * 1.6)
		weather.tick(d)
	elif state == "menu" and Engine.get_process_frames() % 30 == 0: world.sky.apply()
	if state != "dev": _draw(d if state != "pause" else 0.0, dt); _auto_scale(dt); ui.tick(dt)
	if state == "bench": bench_tick(dt)

func _draw(d: float, _rdt: float) -> void:
	var k := acc / STEP; var c := _snap(); var T: Transform3D = (prev.T as Transform3D).interpolate_with(c.T, k) if (prev.T as Transform3D).origin.distance_to(c.T.origin) < 3.0 else c.T; rig.global_transform = T; machine.spin_f = lerpf(prev.sf, c.sf, k) if absf(c.sf - prev.sf) < 20 else c.sf; machine.spin_r = lerpf(prev.sr, c.sr, k) if absf(c.sr - prev.sr) < 20 else c.sr
	var st: float = lerpf(prev.st, c.st, k); machine.set_state(st, lerpf(prev.tf, c.tf, k), lerpf(prev.tr, c.tr, k), inp.thr, inp.bf, inp.br); rider.pose(inp.thr, inp.bf, inp.br, ride.lean, clampf(0.35 * absf(ride.ax) * 0.12 + maxf(ride.v - 9.0, 0) * 0.03, 0, 1), cam.sway + Vector3(0, ride.yr * 0.6, ride.shift), d)
	var night: float = world.sky.night; var auto_on: bool = night > 0.25 or world.sky.fog > 0.3 or world.sky.rain > 0.4; var on: bool = (auto_on if lights < 0 else lights == 1); var dim := 1.0 if ride.soc > 0.001 else 0.0; lamp.visible = on; lamp2.visible = on and night > 0.2; tail.visible = night > 0.3 and (on or inp.bf > 0.05); var hl: Vector3 = machine.steer * (machine.marks.headlight + Vector3(0, 0, -0.04)); lamp.transform = Transform3D(machine.steer.basis * Basis(Vector3.RIGHT, -0.10 if rider.seated else (-0.02 if Cfg.d.machine == "g2m" else -0.13)), hl); lamp2.position = hl + Vector3(0, 0.1, -0.35); tail.position = machine.marks.tail + Vector3(0, 0, 0.12); lamp.light_energy = {"surron": 62.0, "g4": 40.0, "g2m": 30.0}[Cfg.d.machine] * dim; lamp2.light_energy = 0.35 * dim; tail.light_energy = 0.25 + 1.1 * maxf(inp.bf, inp.br)
	machine.mat.set_shader_parameter("lamp_on", (1.0 if on else 0.12) * dim); machine.mat.set_shader_parameter("brake_on", 1.0 if maxf(inp.bf, inp.br) > 0.05 else 0.0)
	dash_t -= d
	if dash_t <= 0.0: dash_t = 0.1; dash.kmh = absf(ride.v + ride.us_r); dash.kmh *= 3.6; dash.soc = ride.soc; dash.mode = ride.mode; dash.odo = ride.odo; dash.watts = ride.fdrive * ride.v; dash.light = on; dash.on = ride.soc > 0.0; dash.queue_redraw(); dash_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	if state == "menu":
		orbit += d * 0.10; rider.visible = false; var o := orbit + ride.yaw + 0.9; var ctr := ride.pos + Vector3(0, 0.62 if Cfg.d.machine != "surron" else 0.68, 0); var e := ctr + Vector3(sin(o) * 2.75, 0.42 + 0.22 * sin(orbit * 0.7), cos(o) * 2.75); e.y = maxf(e.y, Ground.height(e.x, e.z) + 0.25); cam.look_at_from_position(e, ctr, Vector3.UP); cam.global_position += cam.global_basis.x * -0.62; cam._finish(ride, world.sky, d); cam.cam.fov = 40.0; cam.post.set_shader_parameter("alpha", 0.0)
	else: rider.visible = true; rider.first_person(Cfg.d.mount != 3); cam.follow(T, ride, rider, machine, d, world.sky)
	cam.post.set_shader_parameter("dark", fade); fx.update(cam.cam, ride, world.sky, d); world.update(cam.global_position, d)

## keeps the wanted frame rate by changing the 3D resolution in small, rare steps
func _auto_scale(dt: float) -> void:
	if not Cfg.d.auto_scale or Cfg.d.aa > 0 or state == "menu" or gpu <= 0.0: return
	scale_t += dt; if scale_t < 2.5: return
	var goal: float = 1000.0 / Cfg.d.target_fps * 0.90; var s: float = get_viewport().scaling_3d_scale; var hi: float = 1.0 if Cfg.d.preset >= 3 else 0.87; var n := s
	if gpu > goal * 1.06: n = maxf(s - (0.06 if gpu > goal * 1.25 else 0.03), 0.50)
	elif gpu < goal * 0.78 and scale_t > 8.0: n = minf(s + 0.03, hi)
	if absf(n - s) > 0.005: scale_t = 0.0; get_viewport().scaling_3d_scale = n; Cfg.d["_scale"] = n

# ---- benchmark: 60 s along a fixed route, real frame times
func start_bench() -> void:
	bench = {"t": 0.0, "ms": PackedFloat32Array(), "gpu": PackedFloat32Array(), "cpu": PackedFloat32Array(), "keep": [Cfg.d.mount, world.sky.hour, weather.kind, Cfg.d.weather_mode, Cfg.d.auto_scale, Cfg.d.vsync]}; Cfg.d.mount = 0; world.sky.hour = 17.0; weather.kind = 1; weather.jump(); DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var s := spot(0); go_to(s[0], s[1]); auto = Roads.Follower.new(); auto.start(roads, s[0], Vector2(-sin(s[1]), -cos(s[1]))); state = "bench"; ui.hide_menu(); ui.toast("Benchmark running, Esc stops it", 4.0)
func bench_tick(dt: float) -> void:
	bench.t += dt
	if bench.t > 3.0: bench.ms.append(dt * 1000.0); bench.gpu.append(RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid())); bench.cpu.append(cpu)
	if bench.t > float(bench.get("len", 63.0)): end_bench(false)
func end_bench(stopped: bool) -> void:
	var k: Array = bench.keep; Cfg.d.mount = k[0]; world.sky.hour = k[1]; weather.kind = k[2]; weather.jump(); Cfg.window(); var ms: PackedFloat32Array = bench.ms; auto = null; state = "menu"; inp = {"thr": 0.0, "bf": 0.0, "br": 0.0, "steer": 0.0, "shift": 0.0, "back": 0.0}
	if ms.size() > 30:
		var so := ms.duplicate(); so.sort(); var sum := 0.0; for x in ms: sum += x
		var gs := 0.0; for x in bench.gpu: gs += x
		var r := {"fps": 1000.0 * ms.size() / sum, "low": 1000.0 / so[int(so.size() * 0.99)], "gpu": gs / ms.size(), "scale": get_viewport().scaling_3d_scale, "preset": Cfg.PRESETS[Cfg.d.preset], "size": "%d x %d" % [get_window().size.x, get_window().size.y], "card": RenderingServer.get_video_adapter_name(), "vram": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576, "stopped": stopped, "when": Time.get_date_string_from_system()}; Cfg.d.bench = r; Cfg.save(); print("BENCH ", JSON.stringify(r)); ui.show_menu("bench")
	else: ui.show_menu("main")

## development: play=SPOT,machine,seconds,mount,hour,weather,out.png[,frames[,key:value...]] rides on its own and saves a picture.
## Several can be joined with "+"; SPOT "same" keeps the place and only changes the settings
func _dev(all: String) -> void:
	state = "dev"; cam.att.auto_exposure_speed = 40.0; Cfg.d.auto_scale = false; Cfg.d.time_mode = 0; Cfg.d.weather_mode = 1; ui.hide_menu()
	for a in all.split("+"):
		var p := a.split(","); for q in p.slice(8): Cfg.d[q.split(":")[0]] = str_to_var(q.split(":")[1])
		if p[0] == "menu":
			state = "menu"; ui.show_menu(p[1]); RenderingServer.render_loop_enabled = true; orbit = float(p[2])
			for i in int(p[7]): _draw(1.0 / 60, 1.0 / 60); await get_tree().process_frame
			await RenderingServer.frame_post_draw; get_viewport().get_texture().get_image().save_png(p[6]); print("SHOT ", p[6].get_file()); state = "dev"; continue
		ui.hide_menu()
		if p[0] != "same":
			set_machine(p[1]); Cfg.d.mount = int(p[3]); world.sky.hour = float(p[4]); weather.kind = int(p[5]); weather.jump(); var s := spot(int(p[0])); go_to(s[0], s[1]); auto = Roads.Follower.new(); auto.start(roads, s[0], Vector2(-sin(s[1]), -cos(s[1])))
			RenderingServer.render_loop_enabled = false; var n := int(float(p[2]) * 120.0)
			for i in n:
				_autopilot(STEP); ride.wet = world.sky.wet; Ground.stream(ride.pos, i % 60 == 0); prev = _snap()
				if i % 10 == 0: world.chunks.update(ride.pos)
				if i % 100 == 0: await get_tree().process_frame
				_near(); ride.tick(STEP, inp)
			cam.snap()
		RenderingServer.render_loop_enabled = false; Cfg.apply(world, get_viewport()); world.update(ride.pos, 0.0); await get_tree().process_frame
		while world.busy(): world.update(ride.pos, 0.0); await get_tree().process_frame
		RenderingServer.render_loop_enabled = true; var t0 := Time.get_ticks_msec()
		for i in 14: prev = _snap(); acc = 0.0; ride.tick(STEP, inp); prev = _snap(); ride.tick(STEP, inp)
		for i in int(p[7]) if p.size() > 7 else 5: _autopilot(1.0 / 60); prev = _snap(); ride.tick(STEP, inp); ride.tick(STEP, inp); _draw(1.0 / 60, 1.0 / 60); ui.tick(1.0 / 60); if i < int(p[7]) - 1: await get_tree().process_frame
		await RenderingServer.frame_post_draw; get_viewport().get_texture().get_image().save_png(p[6]); print("SHOT %s v %.1f km/h at %.0f,%.0f lean %.2f draws %d prims %d vram %d MB in %d ms, shutter %.2f" % [p[6].get_file(), ride.v * 3.6, ride.pos.x, ride.pos.z, ride.lean, RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576, Time.get_ticks_msec() - t0, cam.blur.shutter if cam.blur else 0.0])
		if "count" in OS.get_cmdline_user_args(): await _count()
	get_tree().quit()
## development: what every part of the picture costs
var ms := 0
func _count() -> void:
	var v := get_viewport().get_viewport_rid(); var get_ := func() -> Array:
		await get_tree().process_frame; var t0 := Time.get_ticks_msec(); await RenderingServer.frame_post_draw; await get_tree().process_frame; await RenderingServer.frame_post_draw; ms = Time.get_ticks_msec() - t0; var o := []
		for t in [RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW]: o.append(RenderingServer.viewport_get_render_info(v, t, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME) / 1000); o.append(RenderingServer.viewport_get_render_info(v, t, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME))
		return o
	var a: Array = await get_.call(); print("COUNT all: %d ms, " % ms, "view %d k tris %d draws, shadow %d k tris %d draws; machine %d, its shadow %d" % (a + [machine.full_tris, machine.shadow_tris]))
	var q := {"machine": machine, "rider": rider, "chunks": world.chunks, "sky": world.sky}
	for n in world.parts: q[n.get_meta("n")] = n
	q["terrain"] = world.terrain; var tr: Node = q.trees; var rid := {"terrain": world.terrain._pool.slice(0, world.terrain._used), "grass": [], "trees": [], "impostors": []}
	for s in q.grass._sets: for i in s.inst: rid.grass.append(i)
	for c in tr._cells.values(): for row in c[2].size(): for e in c[2][row].size(): if c[3][row] > 0: rid.trees.append(c[2][row][e][0])
	for i in range(1, tr._imp.size(), 2): rid.impostors.append(tr._imp[i])
	for k in rid:
		for r in rid[k]: RenderingServer.instance_set_scenario(r, RID())
		var b: Array = await get_.call(); print("COUNT %s: left %d ms, view %d k %d, shadow %d k %d" % [k, ms, a[0] - b[0], a[1] - b[1], a[2] - b[2], a[3] - b[3]])
		for r in rid[k]: RenderingServer.instance_set_scenario(r, get_world_3d().scenario)
		q.erase(k)
	for k in q:
		var pr: Node = q[k].get_parent()
		if k in ["machine", "rider"]: pr.remove_child(q[k])
		else: q[k].hide()
		var b: Array = await get_.call(); print("COUNT %s: left %d ms, view %d k %d, shadow %d k %d" % [k, ms, a[0] - b[0], a[1] - b[1], a[2] - b[2], a[3] - b[3]])
		if k in ["machine", "rider"]: pr.add_child(q[k])
		else: q[k].show()
	var e: Environment = world.sky.env
	for k in ["ssao_enabled", "ssil_enabled", "ssr_enabled", "glow_enabled", "fog_enabled", "volumetric_fog_enabled"]:
		if e.get(k): e.set(k, false); await get_.call(); print("COUNT %s off: %d ms" % [k, ms]); e.set(k, true)
	world.sky.sun.shadow_enabled = false; await get_.call(); print("COUNT sun shadow off: %d ms" % ms); world.sky.sun.shadow_enabled = true; var m: Material = e.sky.sky_material; e.background_mode = Environment.BG_COLOR; await get_.call(); print("COUNT sky off: %d ms" % ms); e.background_mode = Environment.BG_SKY
	cam.cam.compositor = null; await get_.call(); print("COUNT blur off: %d ms" % ms)

## development: rec=SPOT,machine,seconds,hour,weather,out.wav records what the ride sounds like
func _rec(a: String) -> void:
	var p := a.split(","); set_machine(p[1]); start_bench(); var s := spot(int(p[0])); go_to(s[0], s[1]); auto.start(roads, s[0], Vector2(-sin(s[1]), -cos(s[1]))); bench.len = float(p[2]); world.sky.hour = float(p[3]); weather.kind = int(p[4]); weather.jump(); var r := AudioEffectRecord.new(); AudioServer.add_bus_effect(0, r); r.set_recording_active(true); var tr := []
	while state == "bench":
		if Engine.get_process_frames() % 60 == 0: tr.append("%.1f" % (ride.v * 3.6))
		await get_tree().process_frame
	r.set_recording_active(false); r.get_recording().save_to_wav(p[5]); print("REC ", p[5], " ", " ".join(tr)); get_tree().quit()

## development: sim=SPOT,machine,seconds rides along the streets without drawing and reports what happened
func _sim(a: String) -> void:
	var p := a.split(","); set_machine(p[1]); var s := spot(int(p[0])); go_to(s[0], s[1]); auto = Roads.Follower.new(); auto.start(roads, s[0], Vector2(-sin(s[1]), -cos(s[1]))); state = "dev"; var off := 0; var vm := 0.0; var falls := {}; var t0 := Time.get_ticks_usec(); var tick_us := 0; var walls_n := 0; var hits := 0.0; var surfs := {}; var n := int(float(p[2]) * 120.0); var airt := 0.0; var bot := 0; var mw := 0.0; var rs := 0; var _pos := ride.pos
	for i in n:
		if i % 60 == 0: Ground.stream(ride.pos, true); world.chunks.update(ride.pos)
		if i % 240 == 0:
			await get_tree().process_frame
			if p.size() > 3: var rn := roads.nearest(Vector2(ride.pos.x, ride.pos.z), 1, 4); print("  t%.0f %.0f,%.0f v %.1f steer %.2f off %.1f road %d seg %d %d" % [i / 120.0, ride.pos.x, ride.pos.z, ride.v * 3.6, inp.steer, rn.get("d", 99.0), auto.road, auto.seg, auto.dirn])
		_autopilot(STEP); _near(); walls_n = maxi(walls_n, near_w.size()); var t1 := Time.get_ticks_usec(); ride.tick(STEP, inp); tick_us += Time.get_ticks_usec() - t1; vm = maxf(vm, ride.v * 3.6); hits = maxf(hits, ride.hit); surfs[ride.surf_f] = surfs.get(ride.surf_f, 0) + 1; airt = maxf(airt, ride.air); bot += int(ride.bottom > 0.3); mw = maxf(mw, absf(ride.vr))
		if ride.surf_f > 3 and ride.surf_f != 7: off += 1
		if ride.crash > 0.0: falls[ride.why] = falls.get(ride.why, 0) + 1; respawn(true); auto.start(roads, Vector2(ride.pos.x, ride.pos.z), Vector2(-sin(ride.yaw), -cos(ride.yaw)))
	if "spots" in OS.get_cmdline_user_args():
		for i in 7: var q := spot(i); var nr := roads.nearest(q[0], 3, 12); go_to(q[0], q[1]); ride.tick(STEP, inp); print("SPOT %d at %s yaw %.2f road %d kind %d width %.1f '%s' surface %s, slope %.2f" % [i, q[0].round(), q[1], nr.road, roads.kind[nr.road], roads.width[nr.road], roads.street(q[0]), Spec.NAMES[ride.surf_f], ride.grade])
	if "lamps" in OS.get_cmdline_user_args():
		world.sky.hour = 23.2; world.sky.apply(); var pr: Node = world.parts[3]; pr.update(ride.pos, 0.0); var lt := []
		for l in pr._lights: if l.visible: lt.append("%.0f m away, %.1f over ground, e%.0f %s" % [Vector2(l.position.x - ride.pos.x, l.position.z - ride.pos.z).length(), l.position.y - Ground.height(l.position.x, l.position.z), l.light_energy, l.global_transform.basis.z.round()])
		print("LAMPS night %.2f, %d lamps, %d lights, most %d: " % [world.sky.night, pr.lamps.size(), pr._lights.size(), pr.max_lights], lt.slice(0, 6))
	print("SIM spot %s %s: %.0f m, top %.0f km/h, off road %.1f%%, falls %s, knock %.2f, air %.2f s, bottomed %d, tick %.3f ms, all %.0f ms, surfaces %s, soc %.3f, walls %d" % [p[0], p[1], ride.odo, vm, 100.0 * off / n, falls, hits, airt, bot, tick_us / 1000.0 / n, (Time.get_ticks_usec() - t0) / 1000.0, surfs, ride.soc, walls_n]); get_tree().quit()
