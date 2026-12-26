class_name Rider
extends Node3D
## The rider: gloved hands closed around the real grips, arms and legs that follow the machine, and a body for shadows and outside views.
const UPPER := 0.305; const FORE := 0.275; const THIGH := 0.435; const SHIN := 0.43
const BARC := Vector3(0.0, -0.0345, -0.080)
var m: Machine
var hands := {}            # side -> {sk, wrap, lever, len..}
var limbs := {}
var bones := []            # [name, a, b]
var mat_g: ShaderMaterial; var mat_a: ShaderMaterial; var mat_l: ShaderMaterial; var mat_s: ShaderMaterial; var mat_b: ShaderMaterial
var parts := {}
var torso: MeshInstance3D; var helmet: MeshInstance3D; var shoes := {}
var seated := false
var hip := Vector3.ZERO; var chest := Vector3.ZERO; var eye := Vector3.ZERO     # updated every frame, machine space
var grip_r := 0.0165
var on_lever := {1: 0.0, -1: 0.0}
static var cache := {}

func _init(machine: Machine) -> void:
	m = machine; seated = m.kind == "surron"; _load()
	mat_g = RigModel.make_material("glove"); mat_a = RigModel.make_material("limb"); mat_l = RigModel.make_material("limb"); mat_s = RigModel.make_material(); mat_b = RigModel.make_material()
	for x: ShaderMaterial in [mat_g, mat_a, mat_l, mat_b]: x.set_shader_parameter("lift", 1.0)
	mat_a.set_shader_parameter("cloth_col", Color(0.235, 0.255, 0.27)); mat_b.set_shader_parameter("seat_col", Color(0.27, 0.255, 0.225)); mat_b.set_shader_parameter("cloth_col", Color(0.235, 0.255, 0.27)); mat_g.set_shader_parameter("cloth_col", Color(0.15, 0.15, 0.155)); mat_l.set_shader_parameter("seat_col", Color(0.27, 0.255, 0.225)); mat_l.set_shader_parameter("lift", 0.35)
	for s in [1, -1]:
		_make_hand(s); limbs["arm%d" % s] = _limb("sleeve", mat_a); limbs["leg%d" % s] = _limb("leg", mat_l)
		var sh := MeshInstance3D.new(); sh.mesh = cache.shoe; sh.material_override = mat_s; add_child(sh); shoes[s] = sh
	torso = MeshInstance3D.new(); torso.mesh = cache.torso; torso.material_override = mat_b; add_child(torso)
	helmet = MeshInstance3D.new(); helmet.mesh = cache.helmet; helmet.material_override = mat_b; add_child(helmet)
	for k in limbs: _shadow(limbs[k], "sleeve" if k.begins_with("arm") else "leg")
	for s in shoes: _shadow(shoes[s], "shoe")
	_shadow(torso, "torso"); _shadow(helmet, "helmet")

## a light copy throws the shadow of a part
func _shadow(x: MeshInstance3D, n: String) -> void:
	x.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; var c := MeshInstance3D.new(); c.mesh = cache[n + "_s"]; c.material_override = x.material_override; c.custom_aabb = x.custom_aabb; c.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY; c.layers = 2; x.set_meta("shadow", c)
	if x.skin: c.skin = x.skin; x.add_sibling.call_deferred(c); c.skeleton = NodePath("..")
	else: x.add_child(c)

func _load() -> void:
	if cache.has("bones"): bones = cache.bones; return
	var b := FileAccess.get_file_as_bytes("res://models/rider.bin"); var o := 4
	for i in b.decode_s32(0):
		var nm := b.slice(o, o + 32).get_string_from_ascii(); var nv := b.decode_s32(o + 32); var ni := b.decode_s32(o + 36); var sk := b.decode_s32(o + 40); o += 44
		var a := []; a.resize(Mesh.ARRAY_MAX); var f := Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
		a[Mesh.ARRAY_VERTEX] = b.slice(o, o + nv * 12).to_vector3_array(); var raw := b.slice(o, o + nv * 12).to_float32_array(); o += nv * 12
		a[Mesh.ARRAY_NORMAL] = b.slice(o, o + nv * 12).to_vector3_array(); o += nv * 12
		a[Mesh.ARRAY_TEX_UV] = b.slice(o, o + nv * 8).to_vector2_array(); o += nv * 8
		a[Mesh.ARRAY_CUSTOM0] = b.slice(o, o + nv * 4); o += nv * 4
		a[Mesh.ARRAY_INDEX] = b.slice(o, o + ni * 4).to_int32_array(); o += ni * 4
		if sk:
			a[Mesh.ARRAY_BONES] = b.slice(o, o + nv * 16).to_int32_array(); o += nv * 16; a[Mesh.ARRAY_WEIGHTS] = b.slice(o, o + nv * 16).to_float32_array(); o += nv * 16
			a[Mesh.ARRAY_CUSTOM1] = raw; f |= Mesh.ARRAY_CUSTOM_RGB_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT
		var me := ArrayMesh.new(); me.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, f); cache[nm] = me
		a[Mesh.ARRAY_INDEX] = RigModel.light(a[Mesh.ARRAY_VERTEX], a[Mesh.ARRAY_INDEX], {"hand_r": 0.006, "hand_l": 0.006}.get(nm, 0.018)); var lo := ArrayMesh.new(); lo.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, f); cache[nm + "_s"] = lo
	for i in b.decode_s32(o):
		var q := o + 4 + i * 32; bones.append([b.slice(q, q + 8).get_string_from_ascii(), Vector3(b.decode_float(q + 8), b.decode_float(q + 12), b.decode_float(q + 16)), Vector3(b.decode_float(q + 20), b.decode_float(q + 24), b.decode_float(q + 28))])
	cache["bones"] = bones

func _limb(n: String, mt: Material) -> MeshInstance3D:
	var i := MeshInstance3D.new(); i.mesh = cache[n]; i.material_override = mt; i.custom_aabb = AABB(Vector3(-1.2, -0.3, -1.2), Vector3(2.4, 2.6, 2.4)); add_child(i); return i

func _make_hand(s: int) -> void:
	var sk := Skeleton3D.new(); var skin := Skin.new(); var A := []; var L := []
	for i in bones.size():
		var a: Vector3 = bones[i][1]; var b: Vector3 = bones[i][2]; a.x *= s; b.x *= s; A.append(a); L.append(b - a); sk.add_bone(bones[i][0]); sk.set_bone_rest(i, Transform3D(Basis.IDENTITY, a)); skin.add_bind(i, Transform3D(Basis.IDENTITY, -a))
	var mi := MeshInstance3D.new(); mi.mesh = cache["hand_r" if s > 0 else "hand_l"]; mi.skin = skin; mi.material_override = mat_g; mi.custom_aabb = AABB(Vector3(-0.2, -0.2, -0.3), Vector3(0.4, 0.4, 0.5)); sk.add_child(mi); add_child(sk); mi.skeleton = NodePath(".."); _shadow(mi, "hand_r" if s > 0 else "hand_l")
	var h := {"sk": sk, "A": A, "L": L, "s": s}; hands[s] = h
	# close every finger around the grip: turn each joint until the finger touches it
	var wrap := []; const RAD := [0.0110, 0.0103, 0.0095]
	for f in 4:
		var p := Vector2(A[1 + f * 3].y, A[1 + f * 3].z); var a := 0.15; var an := []
		for j in 3:
			var l: float = L[1 + f * 3 + j].length(); var t := a
			while t < a + 1.75:
				var e := p + Vector2(-sin(t), -cos(t)) * l; var c := Vector2(BARC.y, BARC.z); if _seg(c, p, e) < grip_r + RAD[j] * 0.90 - 0.0002 * f: break
				t += 0.02
			t = maxf(t - 0.02, a); an.append(t); p += Vector2(-sin(t), -cos(t)) * l; a = t + (0.12 if j == 0 else 0.05)
		wrap.append(an)
	h["wrap"] = wrap

static func _seg(c: Vector2, a: Vector2, b: Vector2) -> float:
	var d := b - a; return (c - a - d * clampf((c - a).dot(d) / d.length_squared(), 0, 1)).length()

func _chain(p: Array, l: Array, target: Vector3) -> Array:
	## three segments reaching for a point, starting from the given joint positions
	var root: Vector3 = p[0]
	for it in 8:
		p[3] = target
		for i in [2, 1, 0]: p[i] = p[i + 1] + (p[i] - p[i + 1]).normalized() * l[i]
		p[0] = root
		for i in 3: p[i + 1] = p[i] + (p[i + 1] - p[i]).normalized() * l[i]
	return p

func pose(throttle: float, bf: float, br: float, lean: float, crouch: float, sway: Vector3, dt: float) -> void:
	var mk := m.marks
	# ---- body
	if seated: hip = Vector3(0, 0.990 - crouch * 0.02, 0.285)
	else: hip = Vector3(0, 0.275 + 0.80 - crouch * 0.10, 0.215)
	hip += sway * Vector3(0.45, 0.35, 0.45) + Vector3(-lean * (0.05 if seated else 0.10), 0, 0)
	var fwd := (0.46 if seated else 0.26) + crouch * 0.22; var tb := Basis(Vector3.RIGHT, -fwd) * Basis(Vector3.BACK, lean * 0.35)
	torso.transform = Transform3D(tb, hip); chest = hip + tb * Vector3(0, 0.47, 0) + sway * 0.4; var neck := hip + tb * Vector3(0, 0.55, -0.02); eye = neck + Vector3(0, 0.145, -0.085) + sway * 0.6
	helmet.transform = Transform3D(Basis(Vector3.BACK, lean * 0.75) * Basis(Vector3.RIGHT, -0.10), eye)
	for s: int in [1, -1]:
		var g0: Vector3 = mk.grip_r0 if s > 0 else mk.grip_l0; var g1: Vector3 = mk.grip_r1 if s > 0 else mk.grip_l1; g0 = m.steer * g0; g1 = m.steer * g1
		var x := (g1 - g0).normalized() * s; var bar := g0.lerp(g1, 0.50 if not seated else 0.46)
		var sh := chest + tb * Vector3(s * 0.185, -0.015, -0.02)
		# the hand points along the forearm, tilted by the wrist
		var to := (bar - sh); to -= x * to.dot(x); var fdir := to.normalized().slerp(Vector3(0, 0, -1), 0.52); fdir = (fdir - x * fdir.dot(x)).normalized(); fdir = fdir.rotated(x, -0.06)
		if s > 0 and seated: fdir = fdir.rotated(x, throttle * 0.42)
		var hb := Basis(x, (-fdir).cross(x), -fdir); var ht := Transform3D(hb, bar - hb * Vector3(BARC.x, BARC.y, BARC.z)); var h: Dictionary = hands[s]; var sk: Skeleton3D = h.sk; sk.transform = ht
		# ---- fingers
		var inv := ht.affine_inverse(); var pull := bf if s > 0 else br; var rest_on := 0.0; on_lever[s] = move_toward(on_lever[s], 1.0 if pull > 0.02 else rest_on, dt * 7.0); var ol := smoothstep(0.0, 1.0, on_lever[s]); var ln: Node3D = m.nodes["lever_r" if s > 0 else "lever_l"]
		for f in 4:
			var b := 1 + f * 3; var p: Vector3 = h.A[b]; var an: Array = h.wrap[f].duplicate(); var on := ol if f <= 1 else 0.0
			if on > 0.0:
				var lv := inv * (ln.transform * (Vector3(s * (0.100 - f * 0.021 + 0.005), 0.0, -0.0145) if not seated else Vector3(s * (0.112 - f * 0.021), 0.0, -0.012))); var tg := lv + Vector3(0, 0.002, -0.0135); var ch := [Vector3(0, p.y, p.z)]; var ls := []; var q: Vector3 = ch[0]; var a0 := [0.15, 0.75, 1.35]
				for j in 3: ls.append(h.L[b + j].length()); q += Vector3(0, -sin(a0[j]), -cos(a0[j])) * ls[j]; ch.append(q)
				ch = _chain(ch, ls, Vector3(0, tg.y - 0.012, tg.z))
				for j in 3: var d: Vector3 = ch[j + 1] - ch[j]; an[j] = lerpf(an[j], atan2(-d.y, -d.z), on)
			for j in 3:
				var l: Vector3 = h.L[b + j]; var ar := atan2(-l.y, -l.z); var r := Basis(Vector3.RIGHT, -(an[j] - ar)); sk.set_bone_pose_position(b + j, p); sk.set_bone_pose_rotation(b + j, r.get_rotation_quaternion()); p += r * l
		# ---- thumb: under the bar, or on the throttle paddle
		var tt := Vector3(-s * 0.040, BARC.y - grip_r - 0.004, BARC.z - 0.022)
		if s > 0 and not seated:
			var th: Node3D = m.nodes.throttle; tt = inv * (th.transform * Vector3(0.006, -0.016, 0.044)); 
		var pc := [h.A[13]]; var tl := []; var q2: Vector3 = pc[0]
		for j in 3: tl.append(h.L[13 + j].length()); q2 += h.L[13 + j]; pc.append(q2)
		pc = _chain(pc, tl, tt)
		for j in 3: var d: Vector3 = (pc[j + 1] - pc[j]).normalized(); var r := Quaternion((h.L[13 + j] as Vector3).normalized(), d); sk.set_bone_pose_position(13 + j, pc[j]); sk.set_bone_pose_rotation(13 + j, r)
		# ---- arm
		var w := ht * Vector3(0, -0.004, 0.022); _two(limbs["arm%d" % s], sh, w, UPPER, FORE, Vector3(s * 0.75, -0.62, 0.30))
		# ---- leg and foot
		var ft: Vector3; var yaw := 0.0
		if seated: ft = (mk.peg_r if s > 0 else mk.peg_l) + Vector3(s * 0.022, 0.012, 0.045); yaw = -s * 0.12
		else:
			ft = Vector3(0.030, mk.deck_f.y + 0.001, mk.deck_f.z + 0.235) if s < 0 else Vector3(-0.012, mk.deck_f.y + 0.001, mk.deck_f.z + 0.02); yaw = 0.42 if s < 0 else -0.16
			if s < 0: ft = Vector3(-0.038, mk.deck_f.y + 0.001, 0.015); yaw = 0.10
			else: ft = Vector3(0.045, mk.deck_f.y + 0.001, 0.235); yaw = -0.62
		var fb := Basis(Vector3.UP, yaw); (shoes[s] as Node3D).transform = Transform3D(fb.scaled(Vector3(s, 1, 1)) if false else fb, ft)
		_two(limbs["leg%d" % s], hip + Vector3(s * 0.090, -0.015, 0), ft + fb * Vector3(0, 0.112, 0.042), THIGH, SHIN, Vector3(s * (0.42 if seated else 0.22), 0.25, -1.0))

func _two(mi: MeshInstance3D, a: Vector3, c: Vector3, l1: float, l2: float, pole: Vector3) -> void:
	var d := c - a; var l := clampf(d.length(), 0.12, (l1 + l2) * 0.997); var n := d.normalized(); if d.length() > (l1 + l2) * 0.997: a = c - n * l
	var x := (l1 * l1 - l2 * l2 + l * l) / (2.0 * l); var h := sqrt(maxf(l1 * l1 - x * x, 1e-6)); var p := (pole - n * pole.dot(n)).normalized(); var b := a + n * x + p * h
	for q: MeshInstance3D in [mi, mi.get_meta("shadow")]: _joints(q, a, b, c)
func _joints(mi: MeshInstance3D, a: Vector3, b: Vector3, c: Vector3) -> void:
	mi.set_instance_shader_parameter("ja", a); mi.set_instance_shader_parameter("jb", b); mi.set_instance_shader_parameter("jc", c); mi.set_instance_shader_parameter("jn", (b - a).cross(c - b).normalized())

func first_person(on: bool) -> void:
	for x: MeshInstance3D in [torso, helmet]: x.transparency = 0.0; x.layers = 0 if on else 1       # the shadow copy stays
