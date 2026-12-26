class_name GoPro
extends Node3D
## Action camera on the rider: mounts, body damping, vibration, stabilisation, lens and shutter.
const MOUNTS := ["Chest", "Helmet", "Handlebar", "Follow"]
var cam := Camera3D.new()
var post := ShaderMaterial.new(); var layer := CanvasLayer.new(); var rect := ColorRect.new()
var blur: CompositorEffect
var att := CameraAttributesPractical.new()
var _yaw := Spring.new(); var _pit := Spring.new(); var _rol := Spring.new(); var _kp := Vector3.ZERO; var _kv := Vector3.ZERO      # shake angles: pitch, yaw, roll
var look := Vector2.ZERO; var look_t := 0.0; var sway := Vector3.ZERO; var _sv := Vector3.ZERO; var _seen := false; var _ovy := 0.0
var far := Vector3.ZERO; var wetlens := 0.0; var t := 0.0; var noise := FastNoiseLite.new()

class Spring:
	var x := 0.0; var v := 0.0
	func to(g: float, w: float, z: float, dt: float, ang := false) -> float:
		var n := maxi(1, ceili(dt * w / 0.25)); var h := dt / n
		for i in n:
			var e := angle_difference(x, g) if ang else g - x; v += (w * w * e - 2.0 * z * w * v) * h; x += v * h
		return x
	func snap(g: float) -> void: x = g; v = 0.0

func _ready() -> void:
	noise.frequency = 1.0; noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	cam.near = 0.045; cam.far = 14000.0; add_child(cam); cam.current = true; att.auto_exposure_enabled = true; att.auto_exposure_scale = 0.155; att.auto_exposure_speed = 1.6; att.auto_exposure_min_sensitivity = 45.0; att.auto_exposure_max_sensitivity = 620.0; cam.attributes = att
	if DisplayServer.get_name() != "headless" and RenderingServer.get_rendering_device():
		blur = load("res://src/blur.gd").new(); blur.near = cam.near; blur.far = cam.far; var c := Compositor.new(); c.compositor_effects = [blur]; cam.compositor = c
	post.shader = load("res://shaders/lens.gdshader"); rect.material = post; rect.set_anchors_preset(Control.PRESET_FULL_RECT); rect.mouse_filter = Control.MOUSE_FILTER_IGNORE; layer.layer = 1; layer.add_child(rect); add_child(layer)

func snap() -> void: _seen = false; look = Vector2.ZERO
func kick(p: float, r: float) -> void: _kv += Vector3(p, randf_range(-0.3, 0.3) * absf(p), r)

## alpha-lens constant and vertical field of view for a wanted horizontal field of view
func lens() -> Vector2:
	var al: float = 0.42 * Cfg.d.lens; var asp := 1.778; var rc := sqrt(1.0 + asp * asp); var k := asp if al < 0.01 else rc * tan(asp * al) / tan(rc * al); return Vector2(al, rad_to_deg(2.0 * atan(tan(deg_to_rad(Cfg.d.fov) * 0.5) / k)))

func follow(T: Transform3D, r: Ride, rider: Rider, m: Machine, dt: float, sky: Node3D) -> void:
	t += dt; dt = minf(dt, 0.05); var S: float = Cfg.d.stabil; var mt: int = Cfg.d.mount; var sp := absf(r.v)
	# ---- the body swings after the machine
	var acc := Vector3(-r.lean_v * 0.05, 0.0, r.ax * 0.011); _sv += ((acc - sway) * 70.0 - _sv * 11.0) * dt; sway += _sv * dt
	# ---- shake: high frequencies of the chassis reach the camera through the harness
	var jerk := (r.vy - _ovy); _ovy = r.vy; var amt: float = Cfg.d.shake * (1.0 - 0.90 * S) * (0.55 if mt == 1 else (1.5 if mt == 2 else 1.0))
	_kv += Vector3(-jerk * 0.62, 0.0, jerk * 0.35 * noise.get_noise_1d(t * 9.0 + 50.0) * 2.0) * amt; var rgh: float = Spec.ROUGH[r.surf_r] * (0.0 if r.air > 0 else 1.0) * minf(sp / 8.0, 1.6) * amt
	_kv += Vector3(noise.get_noise_1d(t * 31.0), noise.get_noise_1d(t * 27.0 + 90.0) * 0.6, noise.get_noise_1d(t * 29.0 + 200.0)) * rgh * 62.0 * dt * 60.0 * 0.1
	if r.hit > 0.35: _kv += Vector3(-minf(r.hit, 1.6) * 0.10, 0, randf_range(-0.06, 0.06)) * amt
	_kp += _kv * dt; _kv += (-_kp * 950.0 - _kv * 24.0) * dt; _kp = _kp.clampf(-0.05, 0.05)
	# ---- slow part: the rider turns, leans and pitches
	var f := lerpf(1.0, 0.42, S); var pitch := atan(r.grade) * 0.85 + (r.th - atan(r.grade)) * (0.35 if mt < 2 else 0.9); var roll: float = r.lean * [0.74, 0.34, 1.0, 0.0][mt]; if Cfg.d.horizon: roll = 0.0
	var yaw: float = r.yaw + clampf(r.ay / maxf(sp, 3.0), -0.8, 0.8) * [0.05, 0.22, 0.0, 0.0][mt]
	if r.crash > 0.0: roll = r.lean * 0.9
	if not _seen: _yaw.snap(yaw); _pit.snap(pitch); _rol.snap(roll); _seen = true; far = T.origin - Ride.fwd(r.yaw) * 2.6 + Vector3(0, 1.6, 0); sway = Vector3.ZERO; _sv = Vector3.ZERO; _kp = Vector3.ZERO; _kv = Vector3.ZERO
	var y := _yaw.to(yaw, 21.0 * f, 0.92, dt, true); var p := _pit.to(pitch, 15.0 * f, 0.80, dt); var ro := _rol.to(roll, 17.0 * f, 0.90, dt)
	var idle := Vector3(noise.get_noise_1d(t * 0.35), noise.get_noise_1d(t * 0.31 + 40), noise.get_noise_1d(t * 0.4 + 80)) * 0.011 * (1.0 - 0.6 * S)
	look_t -= dt
	if look_t < 0.0: look = look.lerp(Vector2.ZERO, minf(dt * 4.0, 1.0))
	var tilt: float = [-0.30, -0.49, -0.16, 0.0][mt] if rider.seated else [-0.285, -0.48, -0.17, 0.0][mt]
	var bs := Basis(Vector3.UP, y + idle.y + _kp.y) * Basis(Vector3.BACK, ro + idle.z + _kp.z); var pos: Vector3
	match mt:
		0: pos = T * (rider.chest + (Vector3(0, 0.118, 0.066) if rider.seated else Vector3(0, 0.055, 0.030)) + sway + Vector3(0, r.yr * 0.55, 0))
		1: pos = T * (rider.eye + Vector3(0, 0.03, 0.075) + sway * 1.4 + Vector3(0, r.yr * 0.75, 0))
		2: pos = T * (m.steer * (((m.marks.grip_l0 + m.marks.grip_r0) as Vector3) * 0.5 + (Vector3(0, 0.075, -0.15) if rider.seated else Vector3(0, 0.075, -0.17))))
		3:
			var want := r.pos - Ride.fwd(y + look.x) * (2.75 if r.crash <= 0.0 else 3.2) + Vector3(0, 1.42 + sin(-look.y) * 2.0, 0); want.y = maxf(want.y, Ground.height(want.x, want.z) + 0.35); far = far.lerp(want, 1.0 - exp(-dt * 11.0)) if far.distance_to(want) < 9.0 else want; var tg := r.pos + Vector3(0, 0.98, 0) + Ride.fwd(r.yaw) * 0.5
			look_at_from_position(far, tg, Vector3.UP); _finish(r, sky, dt); return
	global_transform = Transform3D(bs * Basis(Vector3.UP, look.x) * Basis(Vector3.RIGHT, p + tilt + idle.x + _kp.x + look.y), pos); _finish(r, sky, dt)

func _finish(r: Ride, sky: Node3D, dt: float) -> void:
	var l := lens(); cam.fov = l.y; var n: float = sky.night; att.auto_exposure_enabled = Cfg.d.autoexp; att.auto_exposure_scale = lerpf(0.180 * (1.0 + 0.40 * smoothstep(0.55, 1.0, sky.cloud)), 0.058, n)
	wetlens = move_toward(wetlens, clampf(sky.rain * 1.3 + (0.35 if sky.pud > 0.4 and absf(r.v) > 6 else 0.0), 0, 1) if Cfg.d.drops else 0.0, dt * (0.10 if sky.rain > 0.02 else 0.05))
	post.set_shader_parameter("alpha", l.x); post.set_shader_parameter("grain", Cfg.d.grain * lerpf(0.010, 0.050, clampf(n * 1.0 + 0.25 * sky.cloud, 0, 1))); post.set_shader_parameter("ca", 0.0003 * Cfg.d.lens); post.set_shader_parameter("drops", wetlens); post.set_shader_parameter("vig", 0.26 * Cfg.d.lens)
	if blur:
		# a small sensor picks a fast shutter in daylight and a slow one in the dark
		var sh := [0.0, lerpf(1.0 / 900.0, 1.0 / 60.0, clampf(n + smoothstep(0.35, -0.02, sky.sun_height()) * 0.35 + sky.cloud * 0.12, 0, 1)), 1.0 / 60.0][Cfg.d.blur] as float; blur.shutter = clampf(sh / maxf(dt, 0.004), 0.0, 1.2); blur.enabled = sh > 0.0
