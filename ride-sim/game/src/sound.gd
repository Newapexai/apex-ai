extends Node
## Mixes the machine, tyres, wind and surroundings from loops, by what the physics is doing.
var main: Node; var L := {}; var vol := {}; var shots := {}; var pool: Array[AudioStreamPlayer] = []; var pool3: Array[AudioStreamPlayer3D] = []; var crick: Array[AudioStreamPlayer3D] = []
var kind := ""; var refs := [60.0, 150.0, 290.0]; var hit := 0.0; var bump := 0.0; var cool := 0.0; var bird_t := 1.0; var gain := 0.0; var storm := []; var last_h := -1; var surf := PackedFloat32Array(); var _sv := 0.0; var rng := RandomNumberGenerator.new()
const TY := ["tyre_asphalt", "tyre_rough", "tyre_gravel", "tyre_dirt", "tyre_grass", "tyre_grass", "tyre_dirt", "tyre_paving"]

func _ready() -> void:
	for b in ["Motor", "Tyres", "Wind", "World"]: AudioServer.add_bus(); var i := AudioServer.bus_count - 1; AudioServer.set_bus_name(i, b); AudioServer.set_bus_send(i, "Master")
	var lim := AudioEffectHardLimiter.new(); lim.ceiling_db = -0.8; AudioServer.add_bus_effect(0, lim); var lp := AudioEffectLowPassFilter.new(); lp.cutoff_hz = 9000; AudioServer.add_bus_effect(AudioServer.get_bus_index("Wind"), lp); var eq := AudioEffectLowPassFilter.new(); eq.cutoff_hz = 11000; AudioServer.add_bus_effect(AudioServer.get_bus_index("Motor"), eq)
	for n in ["chain", "inverter"]: _loop(n, "Motor")
	for n in ["tyre_asphalt", "tyre_rough", "tyre_gravel", "tyre_dirt", "tyre_grass", "tyre_paving", "tyre_wet", "knobs", "skid", "brake"]: _loop(n, "Tyres")
	for n in ["wind_low", "wind_mid", "wind_high", "rain_helmet"]: _loop(n, "Wind")
	for n in ["leaves", "city", "rain_light", "rain_heavy"]: _loop(n, "World")
	for i in 3: _loop("motor%d" % i, "Motor", "")
	for i in 5: shots["knock_%d" % i] = load("res://snd/knock_%d.ogg" % i)
	for i in 3: shots["rattle_%d" % i] = load("res://snd/rattle_%d.ogg" % i); shots["thunder_%d" % i] = load("res://snd/thunder_%d.ogg" % i); shots["cricket_%d" % i] = _st("cricket_%d" % i); shots["cricket_%d" % i].loop = true
	for n in ["crash", "click", "ui", "bell"]: shots[n] = load("res://snd/%s.ogg" % n)
	for k in ["tit", "sparrow", "blackbird", "dove", "swift", "nightingale"]: for i in 3: shots["%s_%d" % [k, i]] = load("res://snd/bird_%s_%d.ogg" % [k, i])
	for i in 8: var p := AudioStreamPlayer.new(); add_child(p); pool.append(p)
	for i in 7: pool3.append(_p3(70.0, 9.0))
	for i in 5: var p := _p3(38.0, 3.0); p.stream = shots["cricket_%d" % (i % 3)]; crick.append(p); p.position = Vector3(1e6, 0, 0)
	surf.resize(8); set_machine(Cfg.d.machine)
func _p3(md: float, unit: float) -> AudioStreamPlayer3D: var p := AudioStreamPlayer3D.new(); p.bus = "World"; p.max_distance = md; p.unit_size = unit; p.doppler_tracking = AudioStreamPlayer3D.DOPPLER_TRACKING_IDLE_STEP; p.attenuation_filter_cutoff_hz = 9000; add_child(p); return p
func _st(n: String) -> AudioStreamOggVorbis: return load("res://snd/%s.ogg" % n)
func _loop(n: String, bus: String, file := "*") -> void:
	var p := AudioStreamPlayer.new(); p.bus = bus; p.volume_db = -80; add_child(p); L[n] = p; vol[n] = 0.0
	if file == "*": _start(p, n)
func _start(p: AudioStreamPlayer, n: String) -> void: var s := _st(n); s.loop = true; p.stream = s; p.play(rng.randf() * s.get_length())
func set_machine(k: String) -> void:
	if k == kind: return
	kind = k; refs = [60.0, 150.0, 290.0] if k == "surron" else [55.0, 130.0, 270.0]
	for i in 3: _start(L["motor%d" % i], "motor_%s_%d" % [k, i])
func note(r: Ride) -> void: hit = maxf(hit, r.hit + r.bottom * 1.2); bump = maxf(bump, absf(r.vf - r.vy) + absf(r.vz - r.vy)); if r.crash > 0.0 and r.crash < 0.012: one("crash", 0.0, "Tyres")
func one(n: String, db: float, bus := "Master", pitch := 1.0) -> void:
	for p in pool: if not p.playing: p.stream = shots[n]; p.bus = bus; p.volume_db = db; p.pitch_scale = pitch; p.play(); return
func click() -> void: one("click", -9.0)
func ui() -> void: one("ui", -15.0)
func fade_in() -> void: pass
func thunder(d: float) -> void: storm.append([d / 343.0, d])
func _mix(n: String, v: float, pitch := 1.0, k := 14.0, dt := 0.016) -> void:
	vol[n] = lerpf(vol[n], v, minf(dt * k, 1.0)); var p: AudioStreamPlayer = L[n]; var off: bool = vol[n] < 0.0008; p.stream_paused = off
	if not off: p.volume_db = linear_to_db(vol[n]); p.pitch_scale = clampf(pitch, 0.04, 4.0)

func _process(dt: float) -> void:
	if main == null or main.ride == null or main.world == null: return
	var r: Ride = main.ride; var sky: Node3D = main.world.sky; var run: bool = main.state in ["ride", "bench", "dev"]; gain = move_toward(gain, 1.0 if run else 0.0, dt * 2.0); var g := gain; dt = minf(dt, 0.1); var B := func(n: String, v: float) -> void: AudioServer.set_bus_volume_db(AudioServer.get_bus_index(n), linear_to_db(maxf(v, 0.0001)))
	B.call("Master", Cfg.d.vol); B.call("Motor", Cfg.d.vol_motor); B.call("Tyres", Cfg.d.vol_tyres); B.call("Wind", Cfg.d.vol_wind); B.call("World", Cfg.d.vol_world * (0.45 if main.state == "pause" else 1.0))
	var sp := absf(r.v); var gnd := 1.0 if r.air < 0.03 and r.crash <= 0.0 else 0.0
	# ---- motor
	var fe: float = absf(r.v + r.us_r) / (TAU * r.q_rr) * float(r.s.gear) * int(r.s.poles); var ld: float = clampf(r.fdrive / r.q_force, 0, 1); var rg := 0.30 if r.fdrive <= 0.0 and sp > 1.5 else 0.0; var a: float = smoothstep(2.0, 26.0, fe) * (0.10 + 0.90 * maxf(pow(ld, 0.65), rg)) * lerpf(0.75, 1.15, clampf(fe / 300.0, 0, 1)) * (1.05 if kind == "surron" else 0.86) * g * (1.0 if r.crash <= 0.0 else 0.0); var lf := log(maxf(fe, 1.0)); var w := [0.0, 0.0, 0.0]; var l0 := log(refs[0]); var l1 := log(refs[1]); var l2 := log(refs[2])
	if lf <= l0: w[0] = 1.0
	elif lf < l1: var q := (lf - l0) / (l1 - l0); w[0] = cos(q * PI * 0.5); w[1] = sin(q * PI * 0.5)
	elif lf < l2: var q := (lf - l1) / (l2 - l1); w[1] = cos(q * PI * 0.5); w[2] = sin(q * PI * 0.5)
	else: w[2] = 1.0
	for i in 3: _mix("motor%d" % i, a * w[i], fe / refs[i], 18.0, dt)
	_mix("inverter", (0.05 + 0.22 * ld) * g * smoothstep(0.02, 0.4, r.fdrive / 60.0), 1.0, 12.0, dt); _mix("chain", (0.30 * clampf(sp / 16.0, 0, 1) * (0.6 + 0.4 * ld) if kind == "surron" else 0.0) * g, clampf(sp / 9.0, 0.1, 2.6), 10.0, dt)
	# ---- tyres
	for i in 8: surf[i] = lerpf(surf[i], 1.0 if i == r.surf_r else 0.0, minf(dt * 9.0, 1.0))
	var by := {}; for i in 8: by[TY[i]] = by.get(TY[i], 0.0) + surf[i]
	var tv: float = pow(clampf(sp / 17.0, 0, 1.3), 1.15) * gnd * g; var lvl := {"tyre_asphalt": 0.55, "tyre_rough": 0.75, "tyre_gravel": 1.15, "tyre_dirt": 1.05, "tyre_grass": 1.0, "tyre_paving": 0.80}
	for n in lvl: var s: float = minf(sp / 5.0, 4.0) if n == "tyre_paving" else 0.70 + 0.030 * sp; _mix(n, lvl[n] * by.get(n, 0.0) * tv, s, 16.0, dt)
	var hard: float = surf[0] + surf[1] + surf[7]; _mix("knobs", ({"surron": 0.65, "g2m": 0.30, "g4": 0.0}[kind]) * hard * clampf(sp / 9.0, 0, 1) * gnd * g, maxf(sp / (7.0 if kind == "surron" else 5.3), 0.1), 14.0, dt); _mix("tyre_wet", r.wet * hard * pow(clampf(sp / 14.0, 0, 1.2), 1.3) * gnd * g * 0.9, 0.8 + sp * 0.02, 8.0, dt)
	var sl := clampf(absf(r.us_r) / 3.0 + absf(r.us_f) / 3.0 + r.slide * 0.5 - 0.1, 0, 1) * smoothstep(0.6, 3.0, sp + absf(r.us_r)) * g; if r.crash > 0.0: sl = clampf(sp / 6.0, 0, 1)
	_mix("skid", sl * hard * (1.0 - 0.7 * r.wet) * 0.9, 0.85 + 0.12 * clampf(sp / 10.0, 0, 1), 20.0, dt); if sl * (1.0 - hard) > 0.05: L.tyre_gravel.volume_db = linear_to_db(clampf(vol.tyre_gravel + sl * 0.6, 0, 1.3)); L.tyre_gravel.stream_paused = false
	_mix("brake", clampf(maxf(main.inp.bf, main.inp.br), 0, 1) * smoothstep(0.4, 4.0, sp) * 0.34 * g * gnd, 0.75 + sp * 0.022, 14.0, dt)
	# ---- knocks from the suspension and the frame
	cool -= dt; _sv = maxf(bump, _sv * (1.0 - dt * 8.0))
	if hit > 0.24 and cool <= 0.0 and run: var v := clampf(hit, 0, 1.5); one("knock_%d" % (rng.randi() % 5), linear_to_db(clampf(v * 0.75, 0.05, 1.0)), "Tyres", rng.randf_range(0.88, 1.14) * (0.82 if kind == "surron" else 1.08)); if v > 0.5: one("rattle_%d" % (rng.randi() % 3), linear_to_db(v * 0.4), "Tyres", rng.randf_range(0.85, 1.2)); cool = 0.085
	elif bump > 1.5 and cool <= 0.0 and run and rng.randf() < 0.5: one("rattle_%d" % (rng.randi() % 3), linear_to_db(clampf(bump * 0.05, 0.02, 0.32)), "Tyres", rng.randf_range(0.8, 1.3)); cool = 0.12
	hit = 0.0; bump = 0.0
	# ---- wind at the microphone; a head wind counts
	var wd := Vector2(0.86, 0.5) * float(sky.wind_speed); var air := (Vector2(Ride.fwd(r.path).x, Ride.fwd(r.path).z) * r.v * g - wd * 0.55).length(); var u := air / 22.0; var foam: float = 0.75 if Cfg.d.mount == 0 else 1.0
	_mix("wind_low", clampf(pow(u, 1.9) * 2.1, 0, 1.5) * foam, 0.85 + u * 0.35, 5.0, dt); _mix("wind_mid", clampf(pow(u, 2.1) * 1.5, 0, 1.3) * foam, 0.80 + u * 0.45, 5.0, dt); _mix("wind_high", clampf(pow(u, 2.8) * 1.1, 0, 1.0) * foam, 0.85 + u * 0.35, 5.0, dt)
	# ---- surroundings
	var cam: Camera3D = main.cam.cam; var cp := cam.global_position; var day: float = 1.0 - sky.night; var near_trees: float = clampf(main.near_t.size() / 6.0, 0.15, 1.0); _mix("leaves", clampf(sky.wind_speed / 7.0, 0.05, 1.0) * (0.25 + 0.75 * near_trees) * 0.75, 1.0, 1.2, dt); _mix("city", 0.30 + 0.25 * clampf((cp.x + 400.0) / 1600.0, 0, 1) * (0.4 + 0.6 * day), 1.0, 1.0, dt); _mix("rain_light", clampf(sky.rain * 2.0, 0, 0.8) * (1.0 - 0.4 * sky.rain), 1.0, 1.5, dt); _mix("rain_heavy", clampf(sky.rain * 1.2 - 0.25, 0, 1.0), 1.0, 1.5, dt); _mix("rain_helmet", clampf(sky.rain * 1.1, 0, 0.8) if Cfg.d.mount < 2 else 0.0, 1.0, 1.5, dt)
	bird_t -= dt
	if bird_t < 0.0:
		var hr: float = sky.hour; var act := day * (1.0 - clampf(sky.rain * 2.5, 0, 1)) * (1.4 if hr < 9.0 or hr > 18.5 else 0.8); bird_t = rng.randf_range(0.7, 3.4) / maxf(act, 0.25)
		if act > 0.12 or (sky.night > 0.7 and sky.rain < 0.1 and rng.randf() < 0.3):
			var k: String = "nightingale" if sky.night > 0.5 else ["sparrow", "sparrow", "tit", "tit", "dove", "blackbird" if hr > 18 or hr < 9 else "swift", "swift"][rng.randi() % 7]; var an := rng.randf() * TAU; var ds := rng.randf_range(10, 48); var q := cp + Vector3(cos(an) * ds, 0, sin(an) * ds) + Ride.fwd(r.path) * r.v * 1.2; q.y = Ground.height(q.x, q.z) + (22.0 if k == "swift" else rng.randf_range(3, 9))
			for p in pool3: if not p.playing: p.stream = shots["%s_%d" % [k, rng.randi() % 3]]; p.max_distance = 80; p.unit_size = 7.0; p.position = q; p.volume_db = rng.randf_range(-15, -6); p.pitch_scale = rng.randf_range(0.93, 1.08); p.play(); break
	var cr: float = sky.night * (1.0 - clampf(sky.rain * 3.0, 0, 1))
	for p in crick:
		if cr < 0.05: p.stop(); continue
		if p.position.distance_to(cp) > 34.0: var an := rng.randf() * TAU; var ds := rng.randf_range(7, 28); p.position = cp + Vector3(cos(an) * ds, 0, sin(an) * ds) + Ride.fwd(r.path) * minf(r.v, 12.0); p.position.y = Ground.height(p.position.x, p.position.z) + 0.1; p.pitch_scale = rng.randf_range(0.94, 1.05); p.play(rng.randf() * 6.0)
		p.volume_db = linear_to_db(cr * 0.55)
	var h := int(sky.hour)
	if h != last_h and last_h >= 0 and h in [8, 12, 18]: var p := pool3[0]; p.stream = shots.bell; p.max_distance = 900; p.unit_size = 60; p.position = cp + Vector3(160, 20, -120); p.volume_db = -4; p.pitch_scale = 1.0; p.play()
	last_h = h
	for s in storm.duplicate():
		s[0] -= dt
		if s[0] <= 0.0: storm.erase(s); one("thunder_%d" % clampi(int((s[1] - 900.0) / 1200.0), 0, 2), linear_to_db(clampf(1500.0 / s[1], 0.15, 1.0)), "World", rng.randf_range(0.85, 1.05))

func stop_all() -> void:
	set_process(false)
	for p in get_children():
		if p is AudioStreamPlayer or p is AudioStreamPlayer3D: p.stop(); p.stream = null
	shots.clear()
