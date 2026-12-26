extends CanvasLayer
## Menus and the small riding display. Everything is built in code from a few row types.
var main: Node; var root := Control.new(); var panel := PanelContainer.new(); var box := VBoxContainer.new(); var hud := Hud.new(); var toast_l := Label.new(); var toast_t := 0.0; var help_p: PanelContainer; var help_t := 0.0; var page := ""; var stack := []; var loading := ColorRect.new(); var th := Theme.new(); var street_t := 0.0; var note: Label
const INK := Color(0.93, 0.94, 0.93); const DIM := Color(0.93, 0.94, 0.93, 0.56); const ACC := Color(0.98, 0.62, 0.20)
var F := load("res://fonts/Barlow-Medium.ttf"); var FB := load("res://fonts/Barlow-SemiBold.ttf"); var FC := load("res://fonts/BarlowSemiCondensed-SemiBold.ttf")
const PLACES := ["Strada Nicolae Gribov, Durlești", "Strada Alba Iulia, Chișinău", "Strada Tudor Vladimirescu, main street", "Forest track", "Strada Nicolae Testemițanu, the hills", "Șoseaua Balcani, the ring road", "Field track"]

func _ready() -> void:
	layer = 5; _theme(); root.theme = th; root.set_anchors_preset(Control.PRESET_FULL_RECT); root.mouse_filter = Control.MOUSE_FILTER_IGNORE; add_child(root); hud.ui = self; hud.set_anchors_preset(Control.PRESET_FULL_RECT); hud.mouse_filter = Control.MOUSE_FILTER_IGNORE; root.add_child(hud); hud.visible = false
	var st := StyleBoxFlat.new(); st.bg_color = Color(0.035, 0.038, 0.040, 0.80); st.content_margin_left = 46; st.content_margin_right = 44; st.content_margin_top = 56; st.content_margin_bottom = 44; panel.add_theme_stylebox_override("panel", st); panel.anchor_bottom = 1.0; panel.custom_minimum_size = Vector2(600, 0); panel.visible = false; root.add_child(panel); var sc := ScrollContainer.new(); sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED; sc.follow_focus = true; panel.add_child(sc); box.size_flags_horizontal = Control.SIZE_EXPAND_FILL; box.size_flags_vertical = Control.SIZE_EXPAND_FILL; box.add_theme_constant_override("separation", 5); var mc := MarginContainer.new(); mc.add_theme_constant_override("margin_left", 18); mc.size_flags_horizontal = Control.SIZE_EXPAND_FILL; sc.add_child(mc); mc.add_child(box)
	toast_l.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP); toast_l.offset_top = 70; toast_l.grow_horizontal = Control.GROW_DIRECTION_BOTH; toast_l.add_theme_font_size_override("font_size", 26); toast_l.add_theme_constant_override("outline_size", 7); toast_l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.45)); toast_l.modulate.a = 0; root.add_child(toast_l)
	loading.color = Color(0.03, 0.032, 0.035); loading.set_anchors_preset(Control.PRESET_FULL_RECT); root.add_child(loading); var l := Label.new(); l.text = "Loading Durlești and Chișinău"; l.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT); l.offset_left = 64; l.offset_top = -100; l.add_theme_font_size_override("font_size", 26); loading.add_child(l)

func _theme() -> void:
	th.default_font = F; th.default_font_size = 23; var e := StyleBoxEmpty.new(); e.content_margin_left = 0; e.content_margin_top = 7; e.content_margin_bottom = 7; var h := StyleBoxFlat.new(); h.bg_color = Color(1, 1, 1, 0.07); h.content_margin_left = 0; h.expand_margin_left = 15; h.content_margin_top = 7; h.content_margin_bottom = 7; h.border_width_left = 3; h.border_color = ACC; h.set_corner_radius_all(2)
	for c in ["Button", "CheckButton", "OptionButton"]:
		for s in ["normal", "disabled"]: th.set_stylebox(s, c, e)
		for s in ["hover", "focus", "pressed", "hover_pressed"]: th.set_stylebox(s, c, h)
		th.set_color("font_color", c, INK); th.set_color("font_hover_color", c, Color.WHITE); th.set_color("font_focus_color", c, Color.WHITE); th.set_color("font_pressed_color", c, Color.WHITE); th.set_color("font_hover_pressed_color", c, Color.WHITE)
	th.set_color("font_color", "Label", INK); var g := StyleBoxFlat.new(); g.bg_color = Color(1, 1, 1, 0.16); g.content_margin_top = 2; g.content_margin_bottom = 2; g.set_corner_radius_all(2); var ga := g.duplicate(); ga.bg_color = Color(0.93, 0.94, 0.93, 0.85); th.set_stylebox("slider", "HSlider", g); th.set_stylebox("grabber_area", "HSlider", ga); th.set_stylebox("grabber_area_highlight", "HSlider", ga)
	var im := Image.create(20, 20, false, Image.FORMAT_RGBA8)
	for y in 20: for x in 20: im.set_pixel(x, y, Color(1, 1, 1, clampf(9.2 - Vector2(x - 9.5, y - 9.5).length(), 0, 1)))
	var it := ImageTexture.create_from_image(im); th.set_icon("grabber", "HSlider", it); th.set_icon("grabber_highlight", "HSlider", it); th.set_icon("grabber_disabled", "HSlider", it)

func _clear() -> void: for c in box.get_children(): box.remove_child(c); c.queue_free()
func title(s: String, sub := "") -> void:
	var l := Label.new(); l.text = s; l.add_theme_font_override("font", FB); l.add_theme_font_size_override("font_size", 46); box.add_child(l)
	if sub: note = text(sub)
	space(14)
func text(s: String, z := 20, c := DIM) -> Label: var l := Label.new(); l.text = s; l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; l.custom_minimum_size.x = 470; l.add_theme_font_size_override("font_size", z); l.add_theme_color_override("font_color", c); box.add_child(l); return l
func space(h: float) -> void: var c := Control.new(); c.custom_minimum_size.y = h; box.add_child(c)
func head(s: String) -> void: space(10); var l := text(s, 21, ACC); l.add_theme_font_override("font", FB)
func button(s: String, f: Callable, z := 27) -> Button: var b := Button.new(); b.text = s; b.alignment = HORIZONTAL_ALIGNMENT_LEFT; b.add_theme_font_size_override("font_size", z); b.pressed.connect(func(): _click(); f.call()); box.add_child(b); return b
func _row(s: String) -> HBoxContainer: var h := HBoxContainer.new(); h.custom_minimum_size.y = 40; var l := Label.new(); l.text = s; l.size_flags_horizontal = Control.SIZE_EXPAND_FILL; h.add_child(l); box.add_child(h); return h
func toggle(s: String, k: String) -> void:
	var h := _row(s); var b := Button.new(); b.custom_minimum_size.x = 215; b.alignment = HORIZONTAL_ALIGNMENT_LEFT; b.text = "On" if Cfg.d[k] else "Off"; b.pressed.connect(func(): _click(); Cfg.put(k, not Cfg.d[k]); b.text = "On" if Cfg.d[k] else "Off"); h.add_child(b)
func choice(s: String, k: String, names: Array, f := Callable()) -> void:
	var h := _row(s); var b := Button.new(); b.custom_minimum_size.x = 215; b.alignment = HORIZONTAL_ALIGNMENT_LEFT; var sh := func(): b.text = names[clampi(Cfg.d[k], 0, names.size() - 1)]
	sh.call(); var st := func(n: int): _click(); Cfg.put(k, posmod(Cfg.d[k] + n, names.size())); sh.call(); if f.is_valid(): f.call()
	b.pressed.connect(st.bind(1)); b.gui_input.connect(func(e: InputEvent):
		if e.is_action_pressed("ui_left"): st.call(-1); b.accept_event()
		elif e.is_action_pressed("ui_right"): st.call(1); b.accept_event()
		elif e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_RIGHT: st.call(-1)); h.add_child(b)
func slider(s: String, k: String, a: float, z: float, step: float, fmt: Callable, live := true) -> void:
	var h := _row(s); var sl := HSlider.new(); sl.min_value = a; sl.max_value = z; sl.step = step; sl.value = Cfg.d[k]; sl.custom_minimum_size = Vector2(140, 0); sl.size_flags_vertical = Control.SIZE_SHRINK_CENTER; var v := Label.new(); v.custom_minimum_size.x = 67; v.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT; v.text = fmt.call(Cfg.d[k]); sl.value_changed.connect(func(x: float): v.text = fmt.call(x); if live: Cfg.put(k, x)); if not live: sl.drag_ended.connect(func(_c): Cfg.put(k, sl.value))
	h.add_child(sl); h.add_child(v)
func pct(x: float) -> String: return "%d%%" % roundi(x * 100)
func _click() -> void: if main.sound: main.sound.ui()

func show_menu(p: String, push := true) -> void:
	if push and page and page != p and p not in ["main", "pause", "bench"]: stack.append(page)
	if p in ["main", "pause"]: stack.clear()
	page = p; loading.visible = false; panel.visible = true; hud.visible = false; _clear(); (panel.get_child(0) as ScrollContainer).scroll_vertical = 0
	match p:
		"main": _main()
		"pause":
			title("Paused", main.roads.street(Vector2(main.ride.pos.x, main.ride.pos.z))); button("Continue", main.resume); button("Back to the road", func(): main.respawn(true); main.resume()); button("Charge the battery", func(): main.ride.soc = 1.0; toast("Battery full"); main.resume()); button("Time and weather", show_menu.bind("sky")); button("Camera", show_menu.bind("camera")); button("Settings", show_menu.bind("settings")); button("Controls", show_menu.bind("keys")); button("Garage and places", main.to_menu); button("Quit", main.quit)
		"machine": _machine()
		"place":
			title("Start from")
			for i in PLACES.size(): button(PLACES[i], main.start_ride.bind(i))
			_back()
		"sky":
			title("Time and weather"); slider("Time of day", "hour", 0.0, 23.95, 0.05, func(x: float): return "%d:%02d" % [int(x), int(fmod(x, 1.0) * 60)]); choice("Clock", "time_mode", ["Stopped", "1 h = 3 min", "1 h = 1 min", "Real time"]); choice("Weather now", "weather", Weather.KINDS.map(func(k): return k[0])); choice("Weather changes", "weather_mode", ["On its own", "Stays"]); _back()
		"camera":
			title("Camera"); choice("Mount", "mount", GoPro.MOUNTS); slider("Field of view", "fov", 80, 150, 1, func(x): return "%d°" % x); slider("Stabilisation", "stabil", 0, 1, 0.05, pct); slider("Vibration", "shake", 0, 2, 0.05, pct); toggle("Level horizon", "horizon"); slider("Lens distortion", "lens", 0, 1, 0.05, pct); choice("Motion blur", "blur", ["Off", "Like the camera", "Long shutter"]); slider("Sensor noise", "grain", 0, 1, 0.05, pct); toggle("Drops on the lens", "drops"); toggle("Automatic exposure", "autoexp"); toggle("Invert look", "invert_y"); _back()
		"settings": title("Settings"); button("Graphics", show_menu.bind("gfx")); button("Riding", show_menu.bind("riding")); button("Display while riding", show_menu.bind("hudset")); button("Sound", show_menu.bind("audio")); button("Camera", show_menu.bind("camera")); _back()
		"gfx":
			title("Graphics", RenderingServer.get_video_adapter_name()); choice("Quality", "preset", Cfg.PRESETS); choice("Smoothing", "aa", ["FSR 2", "TAA, full size", "MSAA 4x, full size"]); toggle("Automatic resolution", "auto_scale"); choice_fps(); toggle("Vertical sync", "vsync"); toggle("Full screen", "fullscreen"); space(8); text("Automatic resolution keeps the frame rate by lowering only the 3D resolution, never the details. Run the benchmark to see what this computer does.", 18); button("Run the benchmark", main.start_bench, 23); _back()
		"riding": title("Riding"); toggle("Skilled rider help", "rider_assist"); text("Keeps braking, throttle and lean just inside the grip. Off means you can lock a wheel, slide out and loop.", 18); toggle("Battery runs down", "battery_drain"); slider("Steering", "steer_sens", 0.4, 1.6, 0.05, pct); _back()
		"hudset": title("Display while riding"); toggle("Show display", "hud"); toggle("Speed", "hud_speed"); toggle("Battery and mode", "hud_battery"); toggle("Street names", "hud_street"); toggle("Map", "hud_map"); toggle("Frame rate", "hud_fps"); toggle("Miles per hour", "mph"); slider("Size", "hud_scale", 0.7, 1.5, 0.05, pct); _back()
		"audio": title("Sound"); slider("Everything", "vol", 0, 1, 0.05, pct); slider("Motor", "vol_motor", 0, 1.5, 0.05, pct); slider("Tyres and suspension", "vol_tyres", 0, 1.5, 0.05, pct); slider("Wind", "vol_wind", 0, 1.5, 0.05, pct); slider("Surroundings", "vol_world", 0, 1.5, 0.05, pct); _back()
		"keys": title("Controls"); _keys(); _back()
		"credits": title("About the place"); text(ABOUT % Ground.meta.credits, 19, INK); _back()
		"bench": _bench()
	_focus()
func choice_fps() -> void:
	var h := _row("Frame rate to hold"); var b := Button.new(); b.custom_minimum_size.x = 215; b.alignment = HORIZONTAL_ALIGNMENT_LEFT; var L := [30, 45, 60, 75, 90, 120, 144]; b.text = "%d" % Cfg.d.target_fps; b.pressed.connect(func(): _click(); Cfg.put("target_fps", L[(L.find(int(Cfg.d.target_fps)) + 1) % L.size()]); b.text = "%d" % Cfg.d.target_fps); h.add_child(b)
func _focus() -> void:
	await get_tree().process_frame
	for c in box.find_children("*", "Button", true, false): c.grab_focus(); return
func _back() -> void: space(12); button("Back", back)
func back() -> void: _click(); var p: String = stack.pop_back() if stack else "main"; show_menu(p, false)
func _unhandled_input(e: InputEvent) -> void:
	if panel.visible and e.is_action_pressed("ui_cancel") and page not in ["main", "pause"] and main.state != "load": back(); get_viewport().set_input_as_handled()
func _main() -> void:
	var s: Dictionary = Spec.D[Cfg.d.machine]; title(s.title, s.sub); button("Ride", show_menu.bind("place"), 34); space(8); button("Change machine", show_menu.bind("machine")); button("Time and weather", show_menu.bind("sky")); button("Camera", show_menu.bind("camera")); button("Settings", show_menu.bind("settings")); button("Controls", show_menu.bind("keys")); button("About the place", show_menu.bind("credits")); button("Quit", main.quit)
func _machine() -> void:
	title("Machine")
	for k: String in Spec.LIST:
		var s: Dictionary = Spec.D[k]; var b := button(s.title, func(): main.set_machine(k); show_menu("machine", false), 30); b.add_theme_color_override("font_color", ACC if k == Cfg.d.machine else INK); text(s.sub, 19); space(6)
	if main.PAINTS.has(Cfg.d.machine): choice("Colour", "paint", main.PAINTS[Cfg.d.machine].map(func(p): return p[0]))
	_back()
func _bench() -> void:
	var r: Dictionary = Cfg.d.bench; title("Benchmark", r.card); for x in [["Average", "%.1f fps" % r.fps], ["Slowest 1%", "%.1f fps" % r.low], ["Graphics card time", "%.1f ms" % r.gpu], ["3D resolution", pct(r.scale)], ["Quality", r.preset], ["Window", r.size], ["Video memory", "%d MB" % r.vram]]: var h := _row(x[0]); var l := Label.new(); l.text = str(x[1]); l.add_theme_font_override("font", FB); h.add_child(l)
	if r.fps < 58.0 and Cfg.d.preset > 0: text("Below 60. Automatic resolution will correct most of it while you ride. If not, choose %s quality." % Cfg.PRESETS[Cfg.d.preset - 1], 19)
	space(12); button("Run again", main.start_bench); button("Done", show_menu.bind("main"))
func hide_menu() -> void: loading.visible = false; panel.visible = false; page = ""; stack.clear(); hud.visible = true; get_viewport().gui_release_focus()
func toast(s: String, t := 1.8) -> void: toast_l.text = s; toast_t = t
func help() -> void: toast("W gas   S brake   A D steer   Space rear brake   C camera   Esc menu", 9.0)
func tick(dt: float) -> void:
	toast_t -= dt; toast_l.modulate.a = clampf(toast_t * 3.0, 0, 1); var on: bool = Cfg.d.hud and not panel.visible; hud.visible = on; if on: hud.step(dt)
	if page == "main" and main.state == "menu": pass

const KEYS := [["W  or  Up", "gas"], ["S  or  Down", "both brakes, hold to push back"], ["A D  or  Left Right", "steer"], ["Space", "rear brake"], ["Shift, Ctrl", "weight back, forward"], ["Mouse", "look around"], ["V", "look behind"], ["C", "camera mount"], ["M", "power mode"], ["L", "lights"], ["R", "back to the road"], ["H, Tab", "display, map"], ["F12", "picture"], ["Esc", "menu"]]
const PAD := "Gamepad: right trigger gas, left trigger brakes, left stick steers and shifts weight, right stick looks. A rear brake, X lights, Y camera, RB power mode, LB look behind, D-pad up map, Back button back to the road, Start menu."
func _keys() -> void:
	var g := GridContainer.new(); g.columns = 2; g.add_theme_constant_override("h_separation", 26); g.add_theme_constant_override("v_separation", 5); box.add_child(g)
	for k in KEYS:
		for n in 2:
			var l := Label.new(); l.text = k[n]; l.add_theme_font_size_override("font_size", 20); l.add_theme_color_override("font_color", INK if n == 0 else DIM); g.add_child(l)
	space(10); text(PAD, 18)
const ABOUT := "The map is a real square of 4.1 km: Durlești, the western edge of Chișinău and the forest between them. Streets, buildings, heights, tree cover and street names come from open data. House fronts, yards and small things are filled in.\n\n%s\n\nSurfaces and leaves from photoscans by Poly Haven, CC0. Made with Godot Engine. Barlow typeface, SIL Open Font License.\n\nSur-Ron and KuKirin are trademarks of their owners. This game is not connected with them."

class Hud extends Control:
	var ui: Node; var kmh := 0.0; var street := ""; var st_a := 0.0; var st_t := 0.0; var chk := 0.0; var fps := 60.0
	func step(dt: float) -> void:
		var r: Ride = ui.main.ride; kmh = lerpf(kmh, absf(r.v) * 3.6, minf(dt * 12.0, 1.0)); fps = lerpf(fps, 1.0 / maxf(dt, 0.0005), minf(dt * 2.0, 1.0)); chk -= dt; st_t -= dt; st_a = move_toward(st_a, 1.0 if st_t > 0 else 0.0, dt * 1.4)
		if chk < 0.0:
			chk = 0.5; var s: String = ui.main.roads.street(Vector2(r.pos.x, r.pos.z))
			if s and s != street: street = s; st_t = 5.0
		queue_redraw()
	func _t(f: Font, s: String, p: Vector2, z: int, c: Color, al := HORIZONTAL_ALIGNMENT_LEFT) -> void:
		var x := p.x - (f.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, z).x if al == HORIZONTAL_ALIGNMENT_RIGHT else 0.0); draw_string_outline(f, Vector2(x, p.y), s, HORIZONTAL_ALIGNMENT_LEFT, -1, z, maxi(3, z / 9), Color(0, 0, 0, 0.30 * c.a)); draw_string(f, Vector2(x, p.y), s, HORIZONTAL_ALIGNMENT_LEFT, -1, z, c)
	func _draw() -> void:
		var r: Ride = ui.main.ride; var k: float = Cfg.d.hud_scale; var e := size - Vector2(52, 48); var w := Color(1, 1, 1, 0.94)
		if Cfg.d.hud_speed: _t(ui.FC, str(roundi(kmh * (0.6214 if Cfg.d.mph else 1.0))), e - Vector2(64 * k, 14 * k), int(92 * k), w, HORIZONTAL_ALIGNMENT_RIGHT); _t(ui.F, "mph" if Cfg.d.mph else "km/h", e - Vector2(56 * k, 14 * k), int(24 * k), Color(1, 1, 1, 0.75))
		if Cfg.d.hud_battery:
			var L := 190.0 * k; draw_rect(Rect2(e - Vector2(L, 0), Vector2(L, 4 * k)), Color(0, 0, 0, 0.35)); draw_rect(Rect2(e - Vector2(L, 0), Vector2(L * r.soc, 4 * k)), w if r.soc > 0.15 else Color(1.0, 0.45, 0.2)); _t(ui.F, "%d%%" % roundi(r.soc * 100), e - Vector2(L + 12 * k, -7 * k), int(20 * k), Color(1, 1, 1, 0.75), HORIZONTAL_ALIGNMENT_RIGHT); _t(ui.F, r.s.modes[r.mode][0], e - Vector2(0, -28 * k), int(18 * k), Color(1, 1, 1, 0.7), HORIZONTAL_ALIGNMENT_RIGHT)
		if Cfg.d.hud_street and st_a > 0.01: _t(ui.FB, street, Vector2(52, size.y - 48), int(30 * k), Color(1, 1, 1, 0.92 * st_a))
		if Cfg.d.hud_fps or ui.main.state == "bench": _t(ui.F, "%d fps   gpu %.1f ms   %d%%" % [roundi(fps), ui.main.gpu, roundi(get_viewport().scaling_3d_scale * 100)], Vector2(size.x - 40, 40), 19, Color(1, 1, 1, 0.8), HORIZONTAL_ALIGNMENT_RIGHT)
		if Cfg.d.hud_map:
			var R := 118.0 * k; var c := Vector2(52 + R, size.y - 100 - R); var P := Vector2(r.pos.x, r.pos.z); var a := r.yaw; var z := 0.42 * k; var ro: Roads = ui.main.roads; draw_circle(c, R, Color(0.03, 0.035, 0.04, 0.55)); var seen := {}; var g := Vector2i((P / 32.0).floor()); var n := int(R / z / 32.0) + 1
			for y in range(-n, n + 1): for x in range(-n, n + 1): for s: Vector2i in ro.grid.get(g + Vector2i(x, y), []):
				if seen.has(s) or ro.kind[s.x] == 3: continue
				seen[s] = true; var q := (ro.pts[s.x][s.y] - P).rotated(a) * z; var u := (ro.pts[s.x][s.y + 1] - P).rotated(a) * z; var hit := Geometry2D.segment_intersects_circle(q, u, Vector2.ZERO, R)
				if q.length() > R and u.length() > R and hit < 0: continue
				if q.length() > R: q = q.lerp(u, maxf(hit, 0.0))
				if u.length() > R: var h2 := Geometry2D.segment_intersects_circle(u, q, Vector2.ZERO, R); u = u.lerp(q, maxf(h2, 0.0))
				draw_line(c + q, c + u, Color(1, 1, 1, 0.78 if ro.kind[s.x] == 0 else 0.36), clampf(ro.width[s.x] * z * 0.55, 1.2, 6.0), true)
			draw_colored_polygon(PackedVector2Array([c + Vector2(0, -9), c + Vector2(6, 7), c + Vector2(0, 4), c + Vector2(-6, 7)]), Color(0.98, 0.62, 0.20))
