class_name Fx
extends Node3D
## Rain around the camera, splashes on the ground, dust and spray thrown up by the wheels.
var rain := MultiMeshInstance3D.new(); var splash := MultiMeshInstance3D.new(); var rm := ShaderMaterial.new(); var sm := ShaderMaterial.new(); var dust := {}; var _v := Vector3.ZERO
func _ready() -> void:
	rm.shader = load("res://shaders/rain.gdshader"); sm.shader = load("res://shaders/splash.gdshader")
	for k in [[rain, 9000, rm, Vector2(0.004, 0.5)], [splash, 1400, sm, Vector2(0.09, 0.09)]]:
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.use_custom_data = true; var q := QuadMesh.new(); q.size = k[3]; mm.mesh = q; mm.instance_count = k[1]; var r := RandomNumberGenerator.new(); r.seed = 4
		for i in k[1]: mm.set_instance_transform(i, Transform3D.IDENTITY); mm.set_instance_custom_data(i, Color(r.randf(), r.randf(), r.randf(), r.randf()))
		var n: MultiMeshInstance3D = k[0]; n.multimesh = mm; n.material_override = k[2]; n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; n.custom_aabb = AABB(Vector3(-20, -20, -20), Vector3(40, 40, 40)); n.visible = false; add_child(n)
	var gm := GradientTexture1D.new(); var g := Gradient.new(); g.set_color(0, Color(1, 1, 1, 0.0)); g.set_color(1, Color(1, 1, 1, 0.0)); g.add_point(0.12, Color(1, 1, 1, 1)); g.add_point(0.5, Color(1, 1, 1, 0.45)); gm.gradient = g
	for w in ["f", "r"]:
		for kind in ["dust", "spray"]:
			var p := GPUParticles3D.new(); var pm := ParticleProcessMaterial.new(); var q := QuadMesh.new(); var m := ShaderMaterial.new(); m.shader = load("res://shaders/puff.gdshader"); m.set_shader_parameter("spray", 1.0 if kind == "spray" else 0.0); q.material = m; p.draw_pass_1 = q; p.process_material = pm; p.amount = 60 if kind == "dust" else 130; p.lifetime = 1.5 if kind == "dust" else 0.42; p.local_coords = false; p.emitting = false; p.fixed_fps = 0; p.visibility_aabb = AABB(Vector3(-12, -3, -12), Vector3(24, 10, 24)); p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			pm.color_ramp = gm; pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE; pm.emission_sphere_radius = 0.05; pm.angle_min = 0; pm.angle_max = 360; pm.damping_min = 1.2; pm.damping_max = 2.4
			if kind == "dust":
				var c := CurveTexture.new(); var cv := Curve.new(); cv.max_value = 1.0; cv.add_point(Vector2(0, 0.18)); cv.add_point(Vector2(1, 1.0)); c.curve = cv; pm.scale_curve = c; pm.scale_min = 0.7; pm.scale_max = 1.6; pm.gravity = Vector3(0, 0.12, 0); pm.initial_velocity_min = 0.3; pm.initial_velocity_max = 1.4; pm.spread = 40
			else: pm.scale_min = 0.03; pm.scale_max = 0.11; pm.gravity = Vector3(0, -9.8, 0); pm.initial_velocity_min = 1.2; pm.initial_velocity_max = 3.6; pm.spread = 26
			add_child(p); dust[kind + w] = p
func update(cam: Camera3D, r: Ride, sky: Node3D, dt: float) -> void:
	var on: bool = sky.rain > 0.02; rain.visible = on; splash.visible = on; var f := Ride.fwd(r.path) * r.v; _v = _v.lerp(f, minf(dt * 6.0, 1.0))
	if on:
		var a: float = clampf(sky.rain, 0, 1); rain.multimesh.visible_instance_count = int(900 + 8100 * a); splash.multimesh.visible_instance_count = int(200 + 1200 * a); rain.global_position = cam.global_position; splash.global_position = Vector3(cam.global_position.x, r.pos.y, cam.global_position.z); rm.set_shader_parameter("ego", _v); var n := Ground.normal(r.pos.x, r.pos.z, 3.0); sm.set_shader_parameter("ground", Vector3(-n.x / n.y, 0.0, -n.z / n.y))
	var half := Ride.fwd(r.yaw) * r.q_base * 0.5
	for w in ["f", "r"]:
		var k: int = r.surf_f if w == "f" else r.surf_r; var load_: float = r.nf if w == "f" else r.nr; var us := absf(r.us_f if w == "f" else r.us_r); var sp := absf(r.v); var gnd := load_ > 40.0; var p := r.pos + half * (1.0 if w == "f" else -1.0) - Ride.fwd(r.yaw) * 0.10; p.y = r.gf if w == "f" else r.gr
		var loose: float = [0.0, 0.03, 0.75, 1.0, 0.0, 0.12, 0.8, 0.0][k]; var q: float = loose * (1.0 - r.wet) * clampf((sp - 2.0) / 9.0 + us * 0.35, 0, 1); var d: GPUParticles3D = dust["dust" + w]; d.global_position = p + Vector3(0, 0.03, 0); d.emitting = gnd and q > 0.04 and r.crash <= 0.0; d.amount_ratio = clampf(q, 0.05, 1.0)
		var s: float = clampf(r.wet * 1.2 - 0.25 + sky.pud * smoothstep(-0.004, -0.02, r.bowl), 0, 1) * clampf((sp - 2.5) / 8.0, 0, 1) * (1.0 if k in [0, 1, 7, 2, 3] else 0.3); var y: GPUParticles3D = dust["spray" + w]; y.global_position = p + Vector3(0, 0.05, 0); y.emitting = gnd and s > 0.05; y.amount_ratio = clampf(s, 0.05, 1.0); (y.process_material as ParticleProcessMaterial).direction = (-Ride.fwd(r.yaw) * 0.5 + Vector3(0, 0.9, 0)); (y.process_material as ParticleProcessMaterial).initial_velocity_max = 1.4 + sp * 0.22; (d.process_material as ParticleProcessMaterial).direction = -Ride.fwd(r.yaw) + Vector3(0, 0.6, 0)
