class_name Roads
## Street network: start places, nearest street, a simple route follower for tests and the benchmark.
var pts: Array[PackedVector2Array] = []; var name_of := PackedInt32Array(); var cls := PackedInt32Array(); var kind := PackedInt32Array(); var width := PackedFloat32Array(); var city := PackedFloat32Array()
var names: Array; var grid := {}
func _init() -> void:
	names = Ground.meta.street_names; var b := FileAccess.get_file_as_bytes("res://world/roads.bin"); var o := 4
	for i in b.decode_s32(0):
		var n := b.decode_s32(o); name_of.append(b.decode_s32(o + 4)); cls.append(b.decode_s32(o + 8)); kind.append(b.decode_s32(o + 12)); width.append(b.decode_float(o + 16)); city.append(b.decode_float(o + 20)); o += 24; var p := b.slice(o, o + n * 8).to_vector2_array(); o += n * 8; pts.append(p)
		for j in n - 1:
			var a := p[j]; var c := p[j + 1]; var m := maxi(1, int(a.distance_to(c) / 24.0)); var seen := {}
			for q in m + 1:
				var k := Vector2i(((a.lerp(c, float(q) / m)) / 32.0).floor())
				if not seen.has(k):
					seen[k] = true
					if not grid.has(k): grid[k] = []
					grid[k].append(Vector2i(i, j))
## nearest piece of road: {d, road, seg, p, dir}
func nearest(p: Vector2, max_kind := 2, reach := 3, name := "") -> Dictionary:
	var r := {}; var bd := 1e9; var c := Vector2i((p / 32.0).floor())
	for z in range(-reach, reach + 1):
		for x in range(-reach, reach + 1):
			for s: Vector2i in grid.get(c + Vector2i(x, z), []):
				if kind[s.x] > max_kind or (name and (name_of[s.x] < 0 or names[name_of[s.x]] != name)): continue
				var a := pts[s.x][s.y]; var e := pts[s.x][s.y + 1] - a; var q := a + e * clampf((p - a).dot(e) / maxf(e.length_squared(), 1e-6), 0, 1); var d := q.distance_to(p)
				if d < bd: bd = d; r = {"d": d, "road": s.x, "seg": s.y, "p": q, "dir": e.normalized()}
	return r
func street(p: Vector2) -> String:
	var r := nearest(p, 2, 1); return names[name_of[r.road]] if r and r.d < width[r.road] * 0.5 + 6.0 and name_of[r.road] >= 0 else ""
## point some metres ahead along the road, choosing the straightest way at junctions
class Follower:
	var R: Roads; var road := 0; var seg := 0; var dirn := 1; var rng := RandomNumberGenerator.new(); var max_kind := 1
	func start(r: Roads, p: Vector2, heading: Vector2) -> void: R = r; var n := r.nearest(p, 2, 6); max_kind = maxi(1, r.kind[n.road]); road = n.road; seg = n.seg; dirn = 1 if n.dir.dot(heading) >= 0 else -1; rng.seed = 7
	func target(p: Vector2, ahead: float) -> Vector2:
		for guard in 40:
			var a := R.pts[road]; var i := seg + (1 if dirn > 0 else 0); var e := a[i]; var b := a[seg + (0 if dirn > 0 else 1)]; var d := (e - b).normalized(); var left := (e - p).dot(d)
			if left > ahead: return p + d * ahead + (b + d * (p - b).dot(d) - p) + Vector2(-d.y, d.x) * minf(R.width[road] * 0.22, 1.7)
			if left > 0.6: return e + Vector2(-d.y, d.x) * minf(R.width[road] * 0.22, 1.7) * 0.8
			var nx := seg + dirn
			if nx >= 0 and nx < a.size() - 1: seg = nx; continue
			# streets are not split where a side street joins, so look at everything that passes the end point
			var best := -0.80; var pick := Vector3i(-1, 0, 0); var c := Vector2i((e / 32.0).floor())
			for gz in range(-1, 2): for gx in range(-1, 2): for s: Vector2i in R.grid.get(c + Vector2i(gx, gz), []):
				if s.x == road or R.kind[s.x] > max_kind: continue
				var u := R.pts[s.x][s.y]; var g := R.pts[s.x][s.y + 1] - u; var l := g.length(); var t := (e - u).dot(g) / maxf(l * l, 1e-6); if l < 0.3 or (u + g * clampf(t, 0, 1)).distance_to(e) > 2.5: continue
				for w in [1, -1]:
					if (w > 0 and t * l > l - 1.5 and s.y == R.pts[s.x].size() - 2) or (w < 0 and t * l < 1.5 and s.y == 0): continue      # leads nowhere
					var sc: float = (g / l * w).dot(d) + rng.randf() * 0.2 - R.cls[s.x] * 0.025 - R.kind[s.x] * 0.3
					if sc > best: best = sc; pick = Vector3i(s.x, s.y, w)
			if pick.x < 0: dirn = -dirn; return b
			road = pick.x; seg = pick.y; dirn = pick.z
		return p
