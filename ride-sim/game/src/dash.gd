class_name Dash
extends Control
## What the machine's own display shows, drawn into a small texture.
var kind := "surron"; var kmh := 0.0; var soc := 1.0; var mode := 0; var odo := 0.0; var watts := 0.0; var night := 0.0; var on := true; var clock := 12.0; var light := false
const SEG := {0: "abcdef", 1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgedc", 7: "abc", 8: "abcdefg", 9: "abcdfg"}
var font: Font = load("res://fonts/BarlowSemiCondensed-SemiBold.ttf")
func digit(n: int, p: Vector2, s: Vector2, c: Color, off: Color, sl := 0.10) -> void:
	var t := s.y * 0.13; var w := s.x; var h := s.y; var o := t * 0.62
	var P := {"a": [Vector2(0, 0), Vector2(w, 0)], "g": [Vector2(0, h / 2), Vector2(w, h / 2)], "d": [Vector2(0, h), Vector2(w, h)], "f": [Vector2(0, 0), Vector2(0, h / 2)], "e": [Vector2(0, h / 2), Vector2(0, h)], "b": [Vector2(w, 0), Vector2(w, h / 2)], "c": [Vector2(w, h / 2), Vector2(w, h)]}
	for k: String in P:
		var a: Vector2 = P[k][0]; var b: Vector2 = P[k][1]; var d := (b - a).normalized(); var q := Vector2(-d.y, d.x) * t * 0.5; a += d * o * 0.62; b -= d * o * 0.62; var pts := PackedVector2Array([a, a + d * t * 0.5 + q, b - d * t * 0.5 + q, b, b - d * t * 0.5 - q, a + d * t * 0.5 - q])
		for i in 6: pts[i] = p + Vector2(pts[i].x + (h - pts[i].y) * sl, pts[i].y)
		var lit: bool = n >= 0 and k in SEG[n]
		if lit or off.a > 0: draw_colored_polygon(pts, c if lit else off)
func number(v: int, n: int, p: Vector2, s: Vector2, gap: float, c: Color, off := Color(0, 0, 0, 0), pad := false) -> void:
	for i in n:
		var q := int(v / pow(10, n - 1 - i)); digit(q % 10 if (q > 0 or i == n - 1 or pad) else -1, p + Vector2(i * (s.x + gap), 0), s, c, off)
func txt(s: String, p: Vector2, z: int, c: Color) -> void: draw_string(font, p, s, HORIZONTAL_ALIGNMENT_LEFT, -1, z, c)
func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0)); if not on: return
	var u := roundi(kmh * (0.6214 if Cfg.d.mph else 1.0)); var un: String = "mph" if Cfg.d.mph else "km/h"; var W := Color(0.92, 0.96, 1.0)
	match kind:
		"g4":      # wide colour panel: big white number, blue brand line, green gear bar
			number(u, 2, Vector2(182, 26), Vector2(52, 108), 26, W); txt(un, Vector2(348, 134), 24, Color(0.6, 0.7, 0.8)); txt("KuKirin", Vector2(20, 40), 30, Color(0.15, 0.50, 1.0)); draw_rect(Rect2(20, 54, 104, 4), Color(0.15, 0.50, 1.0))
			txt("GEAR", Vector2(20, 92), 20, Color(0.6, 0.7, 0.8)); txt(str(mode + 1), Vector2(76, 98), 40, Color(0.2, 1.0, 0.45))
			for i in 3: draw_rect(Rect2(20 + i * 36, 114, 30, 10), Color(0.2, 1.0, 0.45) if i <= mode else Color(0.06, 0.16, 0.09))
			for i in 10: draw_rect(Rect2(20 + i * 40, 160, 33, 16), (Color(0.2, 0.9, 0.4) if soc > 0.25 else Color(1.0, 0.25, 0.1)) if soc * 10.0 > i + 0.05 else Color(0.05, 0.07, 0.08))
			txt("%.1f V" % (49.5 + 17.7 * pow(soc, 0.8) - watts * 0.00075), Vector2(356, 48), 24, W); txt("%.1f km" % (odo / 1000.0), Vector2(356, 80), 24, W); if light: draw_circle(Vector2(430, 104), 7, Color(0.3, 0.7, 1.0))
		"g2m":     # monochrome white segments
			number(u, 2, Vector2(116, 44), Vector2(54, 104), 28, W, Color(0.035, 0.04, 0.045)); txt(un, Vector2(270, 146), 24, W); txt("%d" % (mode + 1), Vector2(66, 118), 46, W)
			for i in 5: draw_rect(Rect2(128 + i * 26, 172, 20, 14), W if soc * 5.0 > i + 0.1 else Color(0.05, 0.05, 0.06))
			txt("%.1f" % (odo / 1000.0), Vector2(270, 74), 26, W); txt("KM", Vector2(270, 98), 18, W); if light: txt("LED", Vector2(60, 66), 20, Color(0.3, 0.7, 1.0))
		_:         # small Sur-Ron meter, light digits on black
			var c := Color(0.80, 0.93, 1.0); number(u, 2, Vector2(20, 14), Vector2(36, 66), 20, c, Color(0.02, 0.024, 0.027)); txt(un, Vector2(138, 82), 22, c); txt(["ECO", "SPORT"][clampi(mode, 0, 1)], Vector2(138, 34), 24, Color(0.3, 1.0, 0.45) if mode == 0 else Color(1.0, 0.45, 0.15)); number(clampi(roundi(soc * 100), 0, 99), 2, Vector2(246, 18), Vector2(18, 34), 11, c); txt("%", Vector2(306, 52), 24, c)
			for i in 10: draw_rect(Rect2(212 + i * 17, 66, 13, 16), c if soc * 10.0 > i + 0.05 else Color(0.03, 0.036, 0.04))
