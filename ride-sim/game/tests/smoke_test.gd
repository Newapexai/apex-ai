extends Node
## Opens every menu page, presses every control, rides, falls, pauses and saves. Run:
## godot --path game --headless res://tests/smoke_test.tscn
var m: Node; var bad := 0
func ok(c: bool, s: String) -> void:
	print("  ok   " if c else "  FAIL ", s); if not c: bad += 1
func frames(n: int) -> void: for i in n: await get_tree().process_frame
func key(a: String, on: bool) -> void: var e := InputEventAction.new(); e.action = a; e.pressed = on; e.strength = 1.0 if on else 0.0; Input.parse_input_event(e)

func _ready() -> void:
	var keep := FileAccess.get_file_as_bytes(Cfg.FILE) if FileAccess.file_exists(Cfg.FILE) else PackedByteArray(); Cfg.d = Cfg.known.duplicate(true)
	m = load("res://src/main.tscn").instantiate(); add_child(m)
	while m.state != "menu": await get_tree().process_frame
	ok(m.ui.panel.visible and m.ui.page == "main", "starts in the main menu")
	# ---- every page and control
	var n := 0
	for p in ["machine", "place", "sky", "camera", "settings", "gfx", "riding", "hudset", "audio", "keys", "credits"]:
		m.ui.show_menu(p); await frames(2)
		for c in m.ui.box.find_children("*", "HSlider", true, false):
			for v in [c.min_value, c.max_value, (c.min_value + c.max_value) * 0.5]: c.value = v; n += 1
			c.drag_ended.emit(true)
		var k := 0
		while true:       # pages rebuild themselves, so the buttons are looked up again each time
			if m.ui.page != p: m.ui.show_menu(p); await frames(2)
			var b: Array = m.ui.box.find_children("*", "Button", true, false); if k >= b.size(): break
			if b[k].text not in ["Run the benchmark", "Back"] and p not in ["place", "settings"]: b[k].pressed.emit(); n += 1; await frames(1)
			k += 1
	ok(n > 60, "%d menu actions without an error" % n)
	Cfg.d = Cfg.known.duplicate(true); Cfg.d.seen_help = true; Cfg.apply(m.world, get_viewport())
	# ---- settings survive a restart
	Cfg.d.fov = 131.0; Cfg.d.machine = "g2m"; Cfg.d.hud_map = true; Cfg.save(); Cfg.d = Cfg.known.duplicate(true); Cfg._ready(); ok(Cfg.d.fov == 131.0 and Cfg.d.machine == "g2m" and Cfg.d.hud_map, "settings are saved and read back")
	var f := FileAccess.open(Cfg.FILE, FileAccess.WRITE); f.store_string("[s]\nfov=\"wide\"\nmount=99\nmachine=\"car\"\n"); f.close(); Cfg.d = Cfg.known.duplicate(true); Cfg._ready(); ok(Cfg.d.fov == Cfg.known.fov and Cfg.d.mount == 3 and Cfg.d.machine == "surron", "a damaged settings file does no harm"); Cfg.d = Cfg.known.duplicate(true)
	# ---- ride with the real keys, every machine, every place
	for mk in Spec.LIST:
		m.set_machine(mk); Cfg.d.seen_help = true
		for i in 7:
			m.start_ride(i); key("thr", true); await frames(170); key("thr", false); var v: float = m.ride.v; ok(v > 3.0 or m.ride.crash > 0.0 or m.fade > 0.0, "%s from place %d: %.0f km/h, %s" % [mk, i, v * 3.6, Spec.NAMES[m.ride.surf_r]])
		m.start_ride(0); key("thr", true); await frames(200); key("thr", false); key("left", true); var y0: float = m.ride.path; var st0 := 0.0
		for i in 45: await frames(1); st0 = minf(st0, m.ride.steer)
		var turn := wrapf(m.ride.path - y0, -PI, PI); var ln: float = m.ride.lean; key("left", false); key("brake", true); await frames(260)
		ok(turn > 0.02, "%s turns left: %.3f rad after 0.75 s, lean %.2f, bars first %.3f the other way" % [mk, turn, ln, st0]); ok(m.ride.v < 0.5, "%s stops: %.2f m/s, crash %.2f" % [mk, m.ride.v, m.ride.crash]); await frames(200); ok(m.ride.v < -0.05, "%s pushes back" % mk); key("brake", false); await frames(30)
	# ---- fall and return
	m.start_ride(0); m.ride.crash = 0.001; m.ride.why = "you fell"; await frames(420); ok(m.ride.crash <= 0.0 and m.state == "ride", "after a fall the ride goes on")
	m.respawn(true); await frames(5); ok(Spec.NAMES[m.ride.surf_f] in ["asphalt", "worn asphalt", "gravel", "dirt track", "paving"], "back to the road ends on a road")
	# ---- pause, cameras, weather, time
	m.pause(); await frames(3); var q: Vector3 = m.ride.pos; await frames(40); ok(m.ride.pos.is_equal_approx(q), "nothing moves while paused"); m.resume()
	for i in 4: Cfg.put("mount", i); await frames(8); ok(m.cam.global_position.distance_to(m.ride.pos) < 6.0 and is_finite(m.cam.global_position.y), "%s camera follows" % GoPro.MOUNTS[i])
	for i in Weather.KINDS.size(): m.weather.kind = i; m.weather.jump(); await frames(4)
	for h in range(0, 24, 3): m.world.sky.hour = h; m.world.sky.apply(); await frames(3)
	ok(is_finite(m.world.sky.sun.light_energy), "all weathers and times of day")
	m.weather.kind = 5; m.weather.jump(); m.ride.soc = 0.0; key("thr", true); await frames(200); ok(m.ride.v < 3.0, "an empty battery does not pull"); key("thr", false); m.ride.soc = 1.0
	# ---- a short benchmark
	m.to_menu(); m.start_bench(); m.bench.len = 6.0; while m.state == "bench": await get_tree().process_frame
	ok(m.ui.page == "bench" and Cfg.d.bench.has("fps"), "the benchmark ends with a result")
	f = FileAccess.open(Cfg.FILE, FileAccess.WRITE); if f: f.store_buffer(keep); f.close()
	if keep.is_empty(): DirAccess.remove_absolute(ProjectSettings.globalize_path(Cfg.FILE))
	print("%d failures" % bad); m.sound.stop_all(); await frames(20); get_tree().quit(1 if bad else 0)
