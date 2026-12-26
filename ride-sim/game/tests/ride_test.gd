extends Node
## Headless checks of the riding physics on made-up ground: godot --headless res://tests/ride_test.tscn
var fails := 0; const DT := 1.0 / 120.0
var surf := 0; var shape := func(_x: float, _z: float) -> float: return 0.0
func gnd(x: float, z: float) -> Array: return [100.0 + shape.call(x, z), surf, 2.0, 0.0]
func mk(k: String, sf := 0, sh := func(_x: float, _z: float) -> float: return 0.0) -> Ride:
	surf = sf; shape = sh; var r := Ride.new(k); r.probe = gnd; r.place(Vector3.ZERO, 0.0); return r
func inp(t := 0.0, st := 0.0, bf := 0.0, br := 0.0) -> Dictionary: return {"thr": t, "steer": st, "bf": bf, "br": br}
func ok(c: bool, w: String) -> void:
	if not c: fails += 1
	print("  ", "ok   " if c else "FAIL ", w)
func sane(r: Ride) -> bool: return is_finite(r.v) and is_finite(r.y) and is_finite(r.th) and is_finite(r.lean) and absf(r.th) < 1.6 and absf(r.lean) < 1.5 and absf(r.y - r.pos.y) < 6.0
func _ready() -> void:
	var t0 := Time.get_ticks_msec()
	for k in Spec.LIST:
		print(k); var r := mk(k)
		for i in 240: r.tick(DT, inp())
		ok(absf(r.travel_f()) < 0.004 and absf(r.travel_r()) < 0.004 and absf(r.v) < 0.01, "stands still at its ride height  f %.1f mm r %.1f mm" % [r.travel_f() * 1000, r.travel_r() * 1000])
		var t := 0.0; var t30 := 0.0; var t50 := 0.0; var amax := 0.0; var pit := 0.0; r = mk(k)
		while t < 45.0:
			r.tick(DT, inp(1.0)); t += DT; amax = maxf(amax, r.ax); pit = maxf(pit, r.th)
			if t30 == 0.0 and r.v > 30 / 3.6: t30 = t
			if t50 == 0.0 and r.v > 50 / 3.6: t50 = t
		var top := r.v * 3.6; print("  0-30 %.2f s  0-50 %.2f s  top %.1f km/h  peak %.1f m/s2  pitch %.1f deg  battery used %.1f%%" % [t30, t50, top, amax, rad_to_deg(pit), (1 - r.soc) * 100])
		var exp_: Array = {"surron": [74, 84, 1.0, 2.0], "g2m": [55, 64, 1.7, 3.4], "g4": [62, 73, 2.0, 4.2]}[k]; ok(top > exp_[0] and top < exp_[1], "top speed"); ok(t30 > exp_[2] and t30 < exp_[3], "0-30 time")
		for w in [0.0, 1.0]:
			r = mk(k); while r.v < 40 / 3.6: r.tick(DT, inp(1.0))
			r.wet = w; var x0 := r.odo; var pm := 0.0; var n := 0
			while r.v > 0.05 and n < 3000: r.tick(DT, inp(0, 0, 1.0, 1.0)); pm = minf(pm, r.th); n += 1
			ok(r.odo - x0 < (15.0 if w == 0.0 else 21.0) and r.odo - x0 > 6.0 and r.crash == 0.0, "stops from 40 km/h in %.1f m %s, dive %.1f deg" % [r.odo - x0, "wet" if w else "dry", rad_to_deg(-pm)])
		for sp in [8.0, 25.0, 45.0]:
			r = mk(k); while r.v < sp / 3.6: r.tick(DT, inp(1.0))
			var ml := 0.0; var h0 := r.path; var turned := 0.0; var od := r.odo
			for i in 360: r.tick(DT, inp(clampf((sp / 3.6 - r.v) * 1.5 + 0.25, 0, 1), 1.0)); ml = maxf(ml, r.lean); turned += angle_difference(h0, r.path); h0 = r.path
			ok(sane(r) and r.crash == 0.0 and turned > 0.3, "full turn at %d km/h: lean %.0f deg, radius %.1f m" % [sp, rad_to_deg(ml), (r.odo - od) / maxf(turned, 0.01)])
		# kerb, bumps, ramp, slope, loose ground
		for c in [["kerb 8 cm at 25 km/h", 25.0, func(_x, z): return 0.08 if z < -30.0 else 0.0], ["kerb 12 cm at 15 km/h", 15.0, func(_x, z): return 0.12 if z < -30.0 else 0.0], ["washboard at 35 km/h", 35.0, func(_x, z): return 0.02 * sin(z * 7.0)], ["drop of 0.5 m at 30 km/h", 30.0, func(_x, z): return -0.5 if z < -40.0 else 0.0], ["climb 15 %", 12.0, func(_x, z): return -0.15 * minf(z + 25.0, 0.0)], ["jump 0.6 m at 40 km/h", 40.0, func(_x, z): return clampf(-(z + 45.0) * 0.17, 0, 0.6) if z > -49.0 else 0.0]]:
			r = mk(k, 1, c[2]); var hmax := 0.0; var a_ := 0.0; var good := true; var vmin := 99.0; var reached := false
			for i in 1400:
				r.tick(DT, inp(clampf((c[1] / 3.6 - r.v) * 2.0 + 0.2, 0, 1))); good = good and sane(r); hmax = maxf(hmax, r.hit); a_ = maxf(a_, r.air)
				if r.v > c[1] / 3.6 * 0.95: reached = true
				if reached: vmin = minf(vmin, r.v * 3.6)
			ok(good and r.crash == 0.0, "%s: slowest %.0f km/h, in the air %.2f s, knock %.2f" % [c[0], vmin, a_, hmax])
		for q in 8:
			r = mk(k, q); r.wet = 0.0
			for i in 900: r.tick(DT, inp(1.0, 0.0 if i < 500 else 0.8 * signf(sin(i * 0.02))))
			ok(sane(r) and r.crash == 0.0, "%s: %.0f km/h, slide %.2f" % [Spec.NAMES[q], r.v * 3.6, r.slide])
		r = mk(k, 0, func(_x, z): return 0.12 * z)
		for i in 600: r.tick(DT, inp())
		ok(absf(r.v) < 0.05, "holds on a slope")
	var r2 := mk("g4"); var n2 := 4000; var t1 := Time.get_ticks_usec()
	for i in n2: r2.tick(DT, inp(0.5, 0.2))
	print("tick cost %.3f ms" % ((Time.get_ticks_usec() - t1) / 1000.0 / n2)); print("%d failures, %d ms" % [fails, Time.get_ticks_msec() - t0]); get_tree().quit(1 if fails else 0)
