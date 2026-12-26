class_name Machine
extends RigModel
## A machine with moving parts: steering, suspension, wheels, controls and lights.
const STEERED := ["steer", "fork_low", "wheel_f", "lever_l", "lever_r", "throttle", "display", "lamp", "arm_f"]
const REARSET := ["swingarm", "arm_r", "wheel_r", "tail2"]
var kind := ""
var rest := {}
var steer := Transform3D.IDENTITY
var axis := Vector3.UP
var spin_f := 0.0
var spin_r := 0.0
var screen: SubViewport

func _init(k := "") -> void:
	kind = k; load_file(k)
	for n in nodes: rest[n] = nodes[n].position
	axis = -(marks.fork_dir as Vector3).normalized()
	for n in ["wheel_f", "wheel_r", "shock"]: if nodes.has(n): nodes[n].lod_bias = 2.0

## steering angle to the left positive, travel in metres upwards from the parked position
func set_state(angle: float, tf: float, tr: float, throttle: float, bf: float, br: float) -> void:
	var o: Vector3 = marks.head_top; steer = Transform3D(Basis(axis, angle), Vector3.ZERO); steer.origin = o - steer.basis * o
	for n in STEERED:
		if not nodes.has(n): continue
		var b := Basis.IDENTITY; var p: Vector3 = rest[n]
		match n:
			"fork_low": p -= (marks.fork_dir as Vector3) * tf
			"arm_f": b = Basis(Vector3.RIGHT, _swing(rest.arm_f, marks.axle_f, tf))
			"wheel_f":
				b = Basis(Vector3.RIGHT, -spin_f)
				if nodes.has("arm_f"): p = rest.arm_f + Basis(Vector3.RIGHT, _swing(rest.arm_f, marks.axle_f, tf)) * (marks.axle_f - rest.arm_f)
				else: p -= (marks.fork_dir as Vector3) * tf
			"throttle": b = Basis((marks.throttle_axis as Vector3).normalized(), throttle * (0.95 if kind == "surron" else 0.42))
			"lever_l": b = Basis((marks.lever_l_axis as Vector3).normalized(), -0.20 * (br if kind == "surron" else br))
			"lever_r": b = Basis((marks.lever_r_axis as Vector3).normalized(), 0.20 * bf)
		(nodes[n] as Node3D).transform = steer * Transform3D(b, p)
	var pv: String = "swingarm" if nodes.has("swingarm") else "arm_r"; var s := Basis(Vector3.RIGHT, _swing(rest[pv], marks.axle_r, tr))
	for n in REARSET:
		if not nodes.has(n): continue
		var p: Vector3 = rest[pv] + s * (rest[n] - rest[pv])
		(nodes[n] as Node3D).transform = Transform3D(s if n != "wheel_r" else Basis(Vector3.RIGHT, -spin_r), p)
	if nodes.has("shock"): (nodes.shock as Node3D).scale = Vector3(1, 1.0 - tr * 1.6, 1.0 - tr * 0.6)

func _swing(pv: Vector3, axle: Vector3, t: float) -> float:
	var d := axle - pv; var l := d.length(); var a := asin(clampf(d.y / l, -1, 1)); return (asin(clampf((d.y + t) / l, -1, 1)) - a) * (1.0 if d.z < 0.0 else -1.0)
