extends Node3D
## Everything that makes up the place: ground, buildings, plants, props, sky.
var terrain: Node3D
var chunks: Node3D
var sky: Node3D
var parts: Array[Node3D] = []
func _ready() -> void:
	sky = load("res://src/sky.gd").new(); add_child(sky)
	terrain = load("res://src/terrain.gd").new(); add_child(terrain)
	chunks = load("res://src/chunks.gd").new(); add_child(chunks)
	for n in ["horizon", "trees", "grass", "props"]:
		if ResourceLoader.exists("res://src/%s.gd" % n):
			var p: Node3D = load("res://src/%s.gd" % n).new(); p.name = n; p.set_meta("n", n); add_child(p); parts.append(p)
func preload_at(p: Vector3) -> void:
	Ground.stream(p, true); chunks.update(p); terrain._last = Vector3(1e9, 0, 0)
func update(p: Vector3, dt: float) -> void:
	Ground.stream(p); terrain.update(p); chunks.update(p); sky.tick(dt)
	for n in parts: n.update(p, dt)
func busy() -> bool:
	return chunks.busy() > 0 or chunks._more or not Ground._jobs.is_empty()
