extends Node
## Rides every machine from every place in dry, heavy rain and mist, by day and by night, 15 seconds each. Run:
## godot --path game --headless --fixed-fps 60 res://tests/matrix_test.tscn
const DT := 1.0 / 120.0
func _ready() -> void:
	var m: Node = load("res://src/main.tscn").instantiate(); add_child(m)
	while m.state != "menu": await get_tree().process_frame
	m.state = "test"; Cfg.d.time_mode = 0; Cfg.d.weather_mode = 1; Cfg.d.rider_assist = true
	var bad := 0; var n := 0; var used := {}
	for mk: String in Spec.LIST:
		m.set_machine(mk)
		for w in [0, 5, 6]:
			for h in [12.0, 23.5]:
				var line := ""
				for place in 7:
					m.weather.kind = w; m.weather.jump(); m.world.sky.hour = h; m.world.sky.apply()
					var s: Array = m.spot(place); m.go_to(s[0], s[1]); m.auto = Roads.Follower.new(); m.auto.start(m.roads, s[0], Vector2(-sin(s[1]), -cos(s[1])))
					var why := ""; var top := 0.0; var under := 0.0; var r: Ride = m.ride; r.odo = 0.0
					for i in 1800:
						m._autopilot(DT); r.wet = m.world.sky.wet; Ground.stream(r.pos, i % 60 == 0); m._near(); r.tick(DT, m.inp); top = maxf(top, r.v * 3.6); used[Spec.NAMES[r.surf_f]] = true
						if not (is_finite(r.v) and r.pos.is_finite() and is_finite(r.lean)): why = "not a number"; break
						if r.crash > 0.0: why = "fell: " + r.why; break
						under = minf(under, r.pos.y - Ground.height(r.pos.x, r.pos.z))
						if i % 300 == 0: await get_tree().process_frame
					if why == "" and under < -0.12: why = "%.2f m under the ground" % under
					if why == "" and r.odo < 40.0: why = "only %.0f m" % r.odo
					n += 1; line += " %3.0f m/%2.0f" % [r.odo, top]
					if why: bad += 1; print("  FAIL %s, place %d, %s, %02d:%02d: %s" % [mk, place, Weather.KINDS[w][0] if Weather.KINDS[w] is Array else str(Weather.KINDS[w]), int(h), int(fmod(h, 1.0) * 60), why])
				print("%-7s weather %d, %4.1f h: %s" % [mk, w, h, line])
	print("surfaces: ", used.keys()); print("%d rides, %d failures" % [n, bad]); m.sound.stop_all(); await get_tree().process_frame; get_tree().quit(1 if bad else 0)
