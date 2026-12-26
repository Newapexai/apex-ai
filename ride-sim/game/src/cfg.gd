extends Node
## Player settings, graphics presets and saving. Autoload "Cfg".
signal changed(key: String)
const FILE := "user://settings.cfg"
const PRESETS := ["Low", "Medium", "High", "Ultra", "Extreme"]
const GFX := {     #            Low    Medium  High    Ultra   Extreme
	"scale":       [0.59, 0.67, 0.72, 0.77, 0.77],
	"shadow_size": [1024, 2048, 3072, 4096, 4096],
	"shadow_dist": [70.0, 110.0, 150.0, 190.0, 220.0],
	"shadow_soft": [0, 1, 2, 2, 3],
	"grass":       [0.25, 0.45, 0.70, 0.90, 1.0],
	"trees":       [0.55, 0.70, 0.85, 1.0, 1.15],
	"terrain":     [0.70, 0.85, 1.0, 1.0, 1.15],
	"view":        [130.0, 150.0, 170.0, 190.0, 200.0],
	"far":         [800.0, 950.0, 1100.0, 1300.0, 1300.0],
	"ssao":        [0, 1, 2, 2, 3],
	"ssil":        [0, 0, 0, 0, 1],
	"reflections": [0, 0, 1, 1, 2],
	"volumetric":  [0, 0, 0, 1, 1],
	"lights":      [8, 14, 22, 32, 40],
	"light_shadow":[0, 0, 1, 2, 3],
	"aniso":       [1, 2, 3, 4, 4],
	"sky":         [0, 0, 1, 1, 1],
}
var d := {"preset": 4, "auto_scale": true, "aa": 0, "target_fps": 60, "vsync": true, "fullscreen": true, "width": 1920, "height": 1080, "blur": 1, "lens": 0.75, "grain": 0.5, "drops": true, "flare": true,
	"fov": 118.0, "mount": 0, "stabil": 0.35, "shake": 1.0, "horizon": false, "head_look": 1.0, "autoexp": true,
	"machine": "surron", "paint": 0, "rider_assist": true, "battery_drain": true, "steer_sens": 1.0, "invert_y": false,
	"hud": true, "hud_speed": true, "hud_battery": true, "hud_street": true, "hud_map": false, "hud_fps": false, "hud_scale": 1.0, "mph": false,
	"vol": 0.85, "vol_motor": 1.0, "vol_tyres": 1.0, "vol_wind": 0.9, "vol_world": 0.9,
	"time_mode": 1, "hour": 17.2, "weather_mode": 0, "weather": 1, "seen_help": false, "bench": {}}
var known := {}

func _ready() -> void:
	known = d.duplicate(true); var f := ConfigFile.new()
	if f.load(FILE) == OK:
		for k in f.get_section_keys("s") if f.has_section("s") else []:
			if d.has(k) and (typeof(f.get_value("s", k)) == typeof(d[k]) or (d[k] is float and f.get_value("s", k) is int)): d[k] = f.get_value("s", k)
	for k in ["fov", "lens", "grain", "stabil", "shake", "vol", "hour"]: if not is_finite(float(d[k])): d[k] = known[k]
	d.preset = clampi(d.preset, 0, 4); d.fov = clampf(d.fov, 80.0, 150.0); d.mount = clampi(d.mount, 0, 3); d.weather = clampi(d.weather, 0, 6); d.paint = clampi(d.paint, 0, 2)
	if not Spec.D.has(d.machine): d.machine = "surron"

func save() -> void:
	var f := ConfigFile.new()
	for k in d: f.set_value("s", k, d[k])
	f.save(FILE)

func put(k: String, v: Variant) -> void:
	if d[k] == v: return
	d[k] = v; changed.emit(k)

func g(k: String) -> Variant: return GFX[k][d.preset]

func window() -> void:
	if DisplayServer.get_name() == "headless": return
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if d.vsync else DisplayServer.VSYNC_DISABLED); Engine.max_fps = 0
	var full := DisplayServer.window_get_mode() >= DisplayServer.WINDOW_MODE_FULLSCREEN
	if d.fullscreen != full: DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if d.fullscreen else DisplayServer.WINDOW_MODE_WINDOWED)

## graphics that belong to the viewport, the sky and the world parts
func apply(world: Node, vp: Viewport) -> void:
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2 if d.aa == 0 else Viewport.SCALING_3D_MODE_BILINEAR; vp.scaling_3d_scale = d.get("_scale", g("scale")) if d.aa == 0 else 1.0; vp.fsr_sharpness = 0.55; vp.use_taa = d.aa == 1; vp.msaa_3d = Viewport.MSAA_4X if d.aa == 2 else Viewport.MSAA_DISABLED; vp.mesh_lod_threshold = 1.0; vp.anisotropic_filtering_level = g("aniso"); vp.use_occlusion_culling = true
	vp.positional_shadow_atlas_size = 2048 if d.preset > 1 else 1024
	RenderingServer.directional_shadow_atlas_set_size(g("shadow_size"), true); RenderingServer.directional_soft_shadow_filter_set_quality(g("shadow_soft")); RenderingServer.positional_soft_shadow_filter_set_quality(mini(g("shadow_soft"), 2))
	var e: Environment = world.sky.env; world.sky.sun.directional_shadow_max_distance = g("shadow_dist"); e.ssao_enabled = g("ssao") > 0
	RenderingServer.environment_set_ssao_quality(maxi(g("ssao") - 1, 0) as RenderingServer.EnvironmentSSAOQuality, true, 0.5, 2, 50, 300); RenderingServer.environment_set_ssil_quality(RenderingServer.ENV_SSIL_QUALITY_LOW, true, 0.5, 4, 50, 300)
	world.sky.ssr_level = g("reflections"); world.sky.vol_level = g("volumetric"); world.sky.gi = g("ssil") > 0; world.sky.live_sky = g("sky") > 0
	world.chunks.near_dist = g("view"); world.chunks.far_dist = g("far"); world.terrain.set_detail(g("terrain"))
	for p in world.parts:
		match p.get_meta("n"):
			"trees": p.set_lod(g("trees"))
			"grass": p.set_density(g("grass"))
			"props": p.max_lights = g("lights"); p.shadow_lights = g("light_shadow"); p._lit = -1.0
