class_name Ride
## Riding physics: suspension, tyres and weight transfer in the plane of the machine, lean and grip across it.
## Height, pitch and wheels are integrated at 600 Hz, everything else once per physics tick.
const G := 9.81
const SUB := 5
var s: Dictionary
var q_a_hi: float; var q_a_lo: float; var q_base: float; var q_brake_f: float; var q_brake_r: float; var q_cda: float; var q_cg: float; var q_crr: float; var q_drive_f: float; var q_force: float; var q_h: float; var q_inertia: float; var q_kt: float; var q_lean: float; var q_lock: float; var q_mass: float; var q_mu_f: float; var q_mu_r: float; var q_off: float; var q_power: float; var q_radius: float; var q_regen: float; var q_rf: float; var q_rider: float; var q_rider_hz: float; var q_rider_z: float; var q_road: float; var q_roll: float; var q_rr: float; var q_sag_f: float; var q_sag_r: float; var q_shift: float; var q_trav_f: float; var q_trav_r: float; var q_vmax: float; var q_wh: float; var q_wheel_i: float; var q_zc: float; var q_zr: float
var pos := Vector3.ZERO          # ground reference below the middle of the wheelbase
var yaw := 0.0                   # heading, left positive
var path := 0.0                  # direction of travel
var v := 0.0
var lean := 0.0; var lean_v := 0.0
var beta := 0.0; var beta_v := 0.0
var steer := 0.0
var y := 0.0; var vy := 0.0      # sprung body
var th := 0.0; var om := 0.0     # pitch, nose up positive
var yr := 0.0; var vr := 0.0     # rider against the machine
var zf := 0.0; var vf := 0.0; var zr := 0.0; var vz := 0.0
var nf := 0.0; var nr := 0.0; var gf := 0.0; var gr := 0.0
var us_f := 0.0; var us_r := 0.0 # slip speed of the tyres
var fx := 0.0; var fdrive := 0.0; var ax := 0.0; var ay := 0.0
var surf_f := 0; var surf_r := 0; var paved := 0.0; var bowl := 0.0
var grade := 0.0; var air := 0.0; var shift := 0.0
var soc := 1.0; var odo := 0.0; var mode := 0
var wet := 0.0
var assist := true
var drain := true
var crash := 0.0; var crash_side := 1.0; var why := ""
var hit := 0.0                   # strongest knock this tick, for sound and camera
var bottom := 0.0
var spin_f := 0.0; var spin_r := 0.0
var slide := 0.0; var _wash := 0.0; var _still := 0.0; var safe := Transform3D.IDENTITY; var _safe_t := 0.0
var ms: float; var kf: float; var kr: float; var cf: float; var cr: float; var a: float; var b: float; var wf: float; var wr: float; var krid: float; var crid: float; var y0: float; var yr0: float
var probe: Callable = Ground.probe; var walls: Callable; var round_things: Callable
static var rough: PackedFloat32Array

func _init(kind: String) -> void:
	s = Spec.D[kind]; mode = s.modes.size() - 1
	for k: String in s: if s[k] is float: set("q_" + k, s[k])
	if rough.is_empty():
		var r := RandomNumberGenerator.new(); r.seed = 3; rough.resize(4096)
		for i in 4096: rough[i] = r.randf_range(-1, 1)
	ms = q_mass - q_mu_f - q_mu_r; var tot: float = ms + q_rider; a = q_base * 0.5 + q_cg; b = q_base * 0.5 - q_cg     # distances from the centre of mass to the axles
	wf = tot * G * b / q_base; wr = tot * G * a / q_base; kf = wf / q_sag_f; kr = wr / q_sag_r; cf = 2.0 * q_zc * sqrt(kf * tot * b / q_base); cr = 2.0 * q_zr * sqrt(kr * tot * a / q_base) * 0.62
	krid = q_rider * pow(TAU * q_rider_hz, 2); crid = 2.0 * 0.42 * q_rider * TAU * q_rider_hz

func place(p: Vector3, heading: float) -> void:
	pos = p; yaw = heading; path = heading; v = 0; lean = 0; lean_v = 0; beta = 0; beta_v = 0; steer = 0; vy = 0; om = 0; vr = 0; vf = 0; vz = 0; us_f = 0; us_r = 0; fx = 0; crash = 0; _wash = 0; shift = 0; air = 0; slide = 0; yr = 0
	var f := fwd(yaw); var hf: float = probe.call(p.x + f.x * q_base * 0.5, p.z + f.z * q_base * 0.5)[0]; var hr: float = probe.call(p.x - f.x * q_base * 0.5, p.z - f.z * q_base * 0.5)[0]
	gf = hf; gr = hr; zf = hf + q_rf - (wf + q_mu_f * G) / q_kt; zr = hr + q_rr - (wr + q_mu_r * G) / q_kt; th = atan2(hf - hr, q_base); y = (hf * b + hr * a) / q_base + q_h; pos.y = (hf + hr) * 0.5; safe = Transform3D(Basis(Vector3.UP, yaw), pos); spin_f = 0; spin_r = 0

static func fwd(h: float) -> Vector3: return Vector3(-sin(h), 0, -cos(h))

func _mu(k: int) -> float:
	var m: float = lerpf(Spec.MU[k], Spec.MUW[k], clampf(wet * 1.3, 0, 1)); return m * (q_road if (k <= 1 or k == 7) else q_off)

## height the axle really follows: a round tyre bridges small dips and climbs edges before reaching them
func _profile(x: float, z: float, f: Vector3, r: float) -> Array:
	var c: Array = probe.call(x, z); var h: float = c[0]
	for k in [-0.66, -0.36, 0.36, 0.66]:
		var d: float = k * r; var q: float = probe.call(x + f.x * d, z + f.z * d)[0] - r * (1.0 - sqrt(1.0 - k * k)); h = maxf(h, q)
	c[0] = h; return c

func _noise(d: float, k: int, o: int) -> float:
	var u := d / (0.085 if k != 7 else 0.10) + o * 911.0; var i := int(floor(u)); var t := u - i; t = t * t * (3.0 - 2.0 * t); return lerpf(rough[i & 4095], rough[(i + 1) & 4095], t) * Spec.ROUGH[k] + rough[(i / 13) & 4095] * Spec.ROUGH[k] * 0.5

func tick(dt: float, inp: Dictionary) -> void:
	hit = 0.0; bottom = 0.0
	if crash > 0.0: _tumble(dt); return
	var tot: float = q_mass + q_rider; var thr: float = clampf(inp.thr, 0, 1); var bf: float = clampf(inp.bf, 0, 1); var br: float = clampf(inp.br, 0, 1); var want: float = clampf(inp.steer, -1, 1); var md: Array = s.modes[mode]
	# ---- the rider moves: back when braking, forward under power
	var tsh: float = clampf(-ax * 0.030, -0.8, 0.8) * q_shift / 0.15 + inp.get("shift", 0.0) * q_shift * -1.0; shift += (clampf(tsh * 0.15 / maxf(q_shift, 0.01), -1, 1) * q_shift - shift) * minf(dt * 5.0, 1.0)
	# ---- ground under both wheels
	var f := fwd(yaw); var half: float = q_base * 0.5; var pf := _profile(pos.x + f.x * half, pos.z + f.z * half, f, q_rf); var pr := _profile(pos.x - f.x * half, pos.z - f.z * half, f, q_rr); surf_f = pf[1]; surf_r = pr[1]; paved = pr[2]; bowl = pf[3]
	var sp := absf(v); var g1f: float = pf[0] + _noise(odo, surf_f, 0) * minf(sp * 0.5, 1); var g1r: float = pr[0] + _noise(odo - q_base, surf_r, 0) * minf(sp * 0.5, 1); var ds := maxf(sp * dt, 1e-4)
	var sf := clampf((g1f - gf) / ds, -0.8, 0.8) * signf(v) if sp > 0.7 else (g1f - g1r) / q_base; var sr := clampf((g1r - gr) / ds, -0.8, 0.8) * signf(v) if sp > 0.7 else (g1f - g1r) / q_base; grade += ((g1f - g1r) / q_base - grade) * minf(dt * 8.0, 1.0)
	if absf(g1f - gf) > 0.6: gf = g1f
	if absf(g1r - gr) > 0.6: gr = g1r
	# ---- motor and brakes
	var muf := _mu(surf_f); var mur := _mu(surf_r); var top: float = q_vmax * md[2] * (0.93 + 0.07 * smoothstep(0.0, 0.5, soc)); var tv := pow(thr, 1.25); var pull: float = minf(q_force * lerpf(0.55, 1.0, md[1]), q_power * lerpf(md[1], 1.0, 0.2) / maxf(sp, 0.5)) * tv * clampf((top * 1.05 - v) / (top * 0.10), 0, 1) * smoothstep(0.0, 0.03, soc)
	if v < -0.05: pull *= 0.4
	var nose := th - atan(grade); var lim := 0.21 + 0.50 * maxf(inp.get("shift", 0.0), 0.0)
	if assist: pull *= 1.0 - smoothstep(lim * 0.55, lim, nose + om * 0.22)
	fdrive = pull; var regen: float = q_regen * (1.0 if thr < 0.02 and v > 0.6 else 0.0) * smoothstep(0.5, 3.0, v); var df: float = pull * q_drive_f - regen * q_drive_f; var dr: float = (pull - regen) * (1.0 - q_drive_f)
	var side := clampf(absf(ay) / maxf(G * minf(muf, mur), 0.1), 0, 0.96); var circ := sqrt(1.0 - side * side); var Bf: float = bf * q_brake_f; var Br: float = br * q_brake_r
	if assist: Bf = minf(Bf, maxf(nf * muf * circ * 0.93, 30.0)); Br = minf(Br, maxf(nr * mur * circ * 0.93, 20.0)); Bf *= 1.0 - 0.75 * smoothstep(0.05, 0.16, -nose - om * 0.15); df = minf(df, nf * muf * circ * 0.97); dr = minf(dr, maxf(nr * mur * circ * 0.985, 0.0))
	var sg := signf(v) if sp > 0.05 else 0.0; var res := _tyre(df - Bf * sg, nf * muf * circ, us_f, dt, q_wheel_i * (1.0 if q_drive_f > 0 else 0.45), bf > 0.0); var Ff: float = res[0]; us_f = res[1]
	res = _tyre(dr - Br * sg, nr * mur * circ, us_r, dt, q_wheel_i, br > 0.0); var Fr: float = res[0]; us_r = res[1]; fx = Ff + Fr
	# ---- vertical motion, pitch, wheels and rider
	var h := dt / SUB; var hc: float = q_h; var I: float = q_inertia; var sNf := 0.0; var sNr := 0.0; var g0f := gf; var g0r := gr; var ct := 260.0
	for i in SUB:
		var k := (i + 1.0) / SUB; gf = lerpf(g0f, g1f, k); gr = lerpf(g0r, g1r, k); var dgf := (g1f - g0f) / dt; var dgr := (g1r - g0r) / dt
		var tf: float = gf + q_rf - zf; var tr: float = gr + q_rr - zr; var Nf := maxf(q_kt * tf + ct * (dgf - vf), 0.0) if tf > 0.0 else 0.0; var Nr := maxf(q_kt * tr + ct * (dgr - vz), 0.0) if tr > 0.0 else 0.0
		# compression measured from the loaded rest position
		var yf := y + a * th - hc; var ybk := y - b * th - hc; var xf: float = zf - q_rf - yf + (wf + q_mu_f * G) / q_kt; var xr: float = zr - q_rr - ybk + (wr + q_mu_r * G) / q_kt; var dxf := vf - (vy + a * om); var dxr := vz - (vy - b * om)
		var Sf := wf + kf * xf + cf * (dxf if dxf > 0.0 else dxf * 1.25); var Sr := wr + kr * xr + cr * (dxr if dxr > 0.0 else dxr * 1.25); var ef: float = xf - (q_trav_f - q_sag_f); var er: float = xr - (q_trav_r - q_sag_r)
		if ef > 0.0: Sf += ef * 160000.0 + dxf * 420.0; bottom = maxf(bottom, dxf * 0.35)
		elif Sf < 0.0: Sf = maxf(Sf, -900.0) if xf < -q_sag_f else 0.0
		if er > 0.0: Sr += er * 160000.0 + dxr * 420.0; bottom = maxf(bottom, dxr * 0.35)
		elif Sr < 0.0: Sr = maxf(Sr, -900.0) if xr < -q_sag_r else 0.0
		var Fl: float = q_rider * G - krid * yr - crid * vr; Fl = clampf(Fl, 0.0 if q_rider_z < 0.3 else -150.0, q_rider * G * 5.0)        # legs push, they hardly pull
		var zs := shift; var acc := (Sf + Sr - Fl) / ms - G
		vy += acc * h; om += ((Sf * a - Sr * b) + fx * hc * 0.94 - Fl * zs * 1.6 - om * 26.0 - (th - 0.0) * 0.0) / I * h; vr += (Fl / q_rider - G - acc) * h; y += vy * h; th += om * h; yr = clampf(yr + vr * h, -0.42, 0.20)
		if yr <= -0.42 or yr >= 0.20: vr *= 0.5
		vf += ((Nf - Sf) / q_mu_f - G) * h; vz += ((Nr - Sr) / q_mu_r - G) * h; zf += vf * h; zr += vz * h; sNf += Nf; sNr += Nr
	nf = sNf / SUB; nr = sNr / SUB; hit = maxf(absf(nf - wf) / 4200.0, absf(nr - wr) / 4200.0) if nf + nr > 0 else 0.0; air = air + dt if nf + nr < 5.0 else 0.0
	# ---- along the road
	var crr: float = (Spec.CRR[surf_f] + Spec.CRR[surf_r]) * 0.5 * q_crr; var drag: float = 0.5 * 1.2 * q_cda * v * absf(v) + (nf + nr) * crr * smoothstep(0.0, 0.4, sp) * signf(v); var hill := nf * sf + nr * sr; var F := fx - drag - hill
	if sp < 0.35 and thr < 0.02 and air <= 0.0:
		if inp.get("back", 0.0) > 0.0: v = move_toward(v, -0.75, dt * 1.5)
		else: v = move_toward(v, 0.0, dt * 2.5)
		ax = 0.0
	else:
		var nv := v + F / tot * dt; if (bf > 0 or br > 0) and nv * v < 0.0: nv = 0.0
		ax += ((nv - v) / dt - ax) * minf(dt * 14.0, 1.0); v = nv
	if v < 0.0: v = maxf(v, -3.0)
	# ---- across the road
	sp = absf(v); var Nn := (nf + nr) / (tot * G); var cap := G * minf(muf, mur) * clampf(Nn, 0.0, 1.4); var tl := tan(q_lock); var ac: float = lerpf(q_a_hi, q_a_lo, clampf(sp / 20.0, 0, 1)); var at := want * minf(v * v * tl / q_base, ac)
	if assist: at = clampf(at, -cap * 0.88 * maxf(circ_used(cap), 0.35), cap * 0.88 * maxf(circ_used(cap), 0.35))
	if air > 0.05: at = ay
	var goal := clampf(atan(at / G), -q_lean, q_lean); var w: float = q_roll * lerpf(0.75, 1.0, smoothstep(1.0, 5.0, sp)); lean_v += (w * w * (goal - lean) - 2.0 * 0.88 * w * lean_v) * dt; lean += lean_v * dt
	var need := G * tan(lean); var got := clampf(need, -cap, cap); var ex := maxf(absf(need) - cap, 0.0); ay += (got - ay) * minf(dt * 20.0, 1.0)
	var r := ay / maxf(sp, 0.6) * (1.0 if v >= 0 else -1.0); if sp < 1.2: r = lerpf(want * v * tl / q_base, r, smoothstep(0.5, 1.2, sp))
	path = wrapf(path + r * dt, -PI, PI)
	# rear steps out when it spins or locks while leaning
	var loose := clampf(absf(us_r) / 2.5, 0, 1) * smoothstep(2.0, 6.0, sp); var push := (signf(lean) * clampf(absf(need) / 4.0, 0, 1) * loose * 7.5 + signf(lean) * ex * 0.55 + (rough[int(odo * 2.0) & 4095] * loose * 1.6)) if air <= 0.0 else 0.0
	beta_v += (push - beta * lerpf(34.0, 9.0, loose) - beta_v * lerpf(9.0, 4.0, loose)) * dt; beta += beta_v * dt; yaw = wrapf(path + beta, -PI, PI)
	slide = maxf(ex / maxf(cap, 1.0), absf(us_r) / maxf(sp, 4.0)); if absf(beta) > 0.1: v -= signf(v) * absf(sin(beta)) * cap * 0.5 * dt
	_wash = maxf(_wash + (ex / maxf(cap, 1.0) * 2.2 + (1.2 if us_f < -0.75 * sp and sp > 4.0 else 0.0) - 0.8) * dt, 0.0)
	if not assist and (_wash > 0.45 or absf(beta) > 0.95): _fall("slid out")
	# the bars: what the turn needs, plus the short counter-steer that starts it
	var ds_ := atan(r * q_base / maxf(sp, 0.6)) if sp > 1.0 else want * q_lock * 0.8; var cs: float = -clampf(lean_v * 0.055, -0.09, 0.09) * smoothstep(3.0, 9.0, sp) - beta * 0.75; steer += (clampf(ds_ * lerpf(1.0, 0.8, clampf(sp / 15.0, 0, 1)) + cs, -q_lock, q_lock) - steer) * minf(dt * 14.0, 1.0)
	# ---- move
	var d := fwd(path); var cg := cos(atan(grade)); pos += d * v * cg * dt; odo += sp * dt; pos.y = (gf + gr) * 0.5; _collide(d)
	spin_f = fmod(spin_f + (v + us_f) * dt / q_rf, TAU * 64.0); spin_r = fmod(spin_r + (v + us_r) * dt / q_rr, TAU * 64.0)
	if drain: soc = maxf(soc - (maxf(pull * maxf(v + us_r, 0.3) / 0.82, 0.0) + 12.0 - regen * sp * 0.4) * dt / 3600.0 / q_wh, 0.0)
	if th - atan(grade) > 1.25: _fall("looped out")
	if th - atan(grade) < -1.0: _fall("over the bars")
	_safe_t += dt
	if _safe_t > 1.5 and air <= 0.0 and paved > 0.3 and slide < 0.2: _safe_t = 0.0; safe = Transform3D(Basis(Vector3.UP, path), pos)

func circ_used(cap: float) -> float: return sqrt(maxf(1.0 - pow(fx / maxf((nf + nr) * maxf(cap / G, 0.1), 50.0), 2), 0.0))

func _tyre(F: float, lim: float, us: float, dt: float, mi: float, braking: bool) -> Array:
	## returns the force that reaches the road and the slip speed afterwards
	lim = maxf(lim, 0.0)
	if absf(us) < 0.02 and absf(F) <= lim: return [F, 0.0]
	var fr := lim * 0.90 * (signf(us) if absf(us) > 0.02 else signf(F)); var n := us + (F - fr) / mi * dt
	if us * n < 0.0 or (absf(n) < 0.05 and absf(F) <= lim): return [clampf(F, -lim, lim), 0.0]
	if v > 0.0: n = maxf(n, -v)
	n = minf(n, 14.0); return [fr, n]

func _collide(d: Vector3) -> void:
	var lim := 2040.0
	if absf(pos.x) > lim or absf(pos.z) > lim: pos.x = clampf(pos.x, -lim, lim); pos.z = clampf(pos.z, -lim, lim); v = move_toward(v, 0.0, 0.6)
	if not walls.is_valid(): return
	var f := fwd(yaw); var R: float = q_radius
	for k in [0.42, -0.35]:
		var c := Vector2(pos.x + f.x * q_base * k, pos.z + f.z * q_base * k); var n := Vector2.ZERO; var pen := 0.0
		for w: Vector4 in walls.call(c, R):
			var p0 := Vector2(w.x, w.y); var e := Vector2(w.z, w.w) - p0; var q := c - p0 - e * clampf((c - p0).dot(e) / maxf(e.length_squared(), 1e-6), 0, 1); var l := q.length()
			if l < R and R - l > pen and l > 1e-4: pen = R - l; n = q / l
		for t: Array in round_things.call(c, R):
			var q := c - Vector2(t[0], t[1]); var l := q.length(); var rr: float = t[2] + R * (0.75 if t[2] < 0.3 else 1.0)
			if l < rr and rr - l > pen and l > 1e-4: pen = rr - l; n = q / l
		if pen <= 0.0: continue
		pos.x += n.x * pen; pos.z += n.y * pen; var vel := Vector2(d.x, d.z) * v; var vn := vel.dot(n)
		if vn >= 0.0: continue
		hit = maxf(hit, -vn * 0.35)
		if -vn > 6.0: _fall("crashed"); return
		vel -= n * vn * 1.18; vel *= 1.0 - 0.10 * minf(-vn, 3.0); var nv := vel.length(); if vel.dot(Vector2(f.x, f.z)) < 0.0: v = -minf(nv, 1.2); return
		v = nv; if nv > 0.3: var np := atan2(-vel.x, -vel.y); path = lerp_angle(path, np, 0.6); d = fwd(path); lean_v += clampf(angle_difference(yaw, np), -0.5, 0.5) * 1.5

func _fall(w: String) -> void:
	if crash > 0.0: return
	crash = 0.001; why = w; crash_side = signf(lean + 0.001 + beta); hit = 2.0

func _tumble(dt: float) -> void:
	crash += dt; v = move_toward(v, 0.0, dt * 7.0); var d := fwd(path); pos += d * v * dt; var c: Array = probe.call(pos.x, pos.z); pos.y = c[0]; surf_r = c[1]; surf_f = c[1]; lean = lerp_angle(lean, crash_side * 1.38, minf(dt * 6.0, 1.0)); th = lerpf(th, atan(grade), minf(dt * 7.0, 1.0)); y = pos.y + q_h; zf = pos.y + q_rf; zr = zf; yr = lerpf(yr, 0, dt * 5); beta += crash_side * dt * v * 0.12; yaw = path + beta; us_f = 0; us_r = 0; fdrive = 0; nf = 0; nr = 0; slide = clampf(v / 6.0, 0, 1); steer = lerpf(steer, crash_side * 0.4, dt * 3.0); _collide(d)

## where the frame is drawn: origin on the ground plane of the unloaded model
func frame() -> Transform3D:
	var yf := y + a * th - q_h; var ybk := y - b * th - q_h; var t := atan2(yf - ybk, q_base); return Transform3D(Basis(Vector3.UP, yaw) * Basis(Vector3.BACK, lean) * Basis(Vector3.RIGHT, t), Vector3(pos.x, (yf + ybk) * 0.5, pos.z))
func travel_f() -> float: return zf - q_rf + (wf + q_mu_f * G) / q_kt - (y + a * th - q_h)
func travel_r() -> float: return zr - q_rr + (wr + q_mu_r * G) / q_kt - (y - b * th - q_h)
