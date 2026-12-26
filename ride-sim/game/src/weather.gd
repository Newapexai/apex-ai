class_name Weather
extends Node
## Clock and changing weather. Drives the sky, wet roads, rain, fog and wind.
const KINDS := [   # name, cloud, rain, fog, wind
	["Clear", 0.12, 0.0, 0.0, 2.5], ["Scattered clouds", 0.38, 0.0, 0.0, 3.5], ["Broken clouds", 0.60, 0.0, 0.02, 4.5], ["Overcast", 0.92, 0.0, 0.06, 4.0], ["Light rain", 0.95, 0.35, 0.10, 4.5], ["Heavy rain", 1.0, 1.0, 0.16, 7.0], ["Mist", 0.70, 0.0, 0.62, 0.8]]
const NEXT := [[0, 1, 1, 6], [0, 1, 2, 2], [1, 2, 3, 3], [2, 3, 4, 4], [3, 3, 5, 2], [4, 4, 3], [0, 1, 3]]
const SPEEDS := [0.0, 20.0, 60.0, 1.0]        # stopped, 3 min per hour, 1 min per hour, real time
var sky: Node3D
var kind := 1; var left := 180.0; var _t := 0.0; var flash := 0.0; var thunder := -1.0
signal struck(distance: float)

func setup(s: Node3D) -> void:
	sky = s; sky.hour = Cfg.d.hour; kind = Cfg.d.weather; jump()

func jump() -> void:
	var k: Array = KINDS[kind]; sky.cloud = k[1]; sky.rain = k[2]; sky.fog = k[3]; sky.wind_speed = k[4]; sky.wet = 1.0 if k[2] > 0 else 0.0; sky.pud = clampf(k[2] * 1.4, 0, 1); left = randf_range(150, 330); sky.apply()

func set_kind(k: int) -> void: kind = k; left = randf_range(200, 360)

func tick(dt: float) -> void:
	sky.hour = fposmod(sky.hour + dt * SPEEDS[Cfg.d.time_mode] / 3600.0 * (2.2 if sky.night > 0.95 and Cfg.d.time_mode in [1, 2] else 1.0), 24.0); left -= dt
	if Cfg.d.weather_mode == 0 and left <= 0.0: set_kind(NEXT[kind].pick_random())
	var k: Array = KINDS[kind]; var r := dt / 45.0; sky.cloud = move_toward(sky.cloud, k[1], r); sky.fog = move_toward(sky.fog, k[3], r * 0.6); sky.wind_speed = move_toward(sky.wind_speed, k[4], r * 5.0); sky.rain = move_toward(sky.rain, k[2] if sky.cloud > 0.8 else 0.0, r * 1.3)
	var dry: float = (0.0016 + 0.0050 * maxf(sky.sun_height(), 0.0) * (1.0 - sky.cloud)) * 2.2; sky.wet = clampf(sky.wet + (sky.rain * 0.06 if sky.rain > 0.02 else -dry) * dt, 0, 1); sky.pud = clampf(sky.pud + (sky.rain * 0.022 if sky.rain > 0.02 else -dry * 0.6) * dt, 0, 1)
	flash = maxf(flash - dt * 6.0, 0.0)
	if sky.rain > 0.7 and randf() < dt / 28.0: flash = 1.0; struck.emit(randf_range(900, 4500))
	sky.flash = flash; _t += dt
	if _t > 0.1 or flash > 0.0: _t = 0.0; sky.apply()
