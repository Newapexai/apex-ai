extends Node3D
var sky := {"night": 0.0}
func _ready() -> void:
	var w: Array = []
	for a in OS.get_cmdline_user_args(): w = Array(a.split("+"))
	var p := Vector3(-1759, 0, 138); var par: Node = self
	for x in w:
		if x == "ground": Ground.stream(p, true)
		elif x == "ground2": Ground.stream(p, true); Ground.stream(p + Vector3(300, 0, 0), true)
		else:
			var n: Node3D = load("res://src/%s.gd" % x).new(); add_child(n)
			for i in 40:
				if x == "chunks" or x == "terrain": n.update(p)
				else: n.update(p, 0.1)
				await get_tree().process_frame
	await get_tree().process_frame; await get_tree().process_frame; get_tree().quit()
