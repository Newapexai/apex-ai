extends Node3D
## Sun, sky, clouds, fog and weather state.
var hour := 15.0
var cloud := 0.35
var rain := 0.0
var wet := 0.0
var pud := 0.0
var fog := 0.0
var sun := DirectionalLight3D.new()
var env := Environment.new()
var we := WorldEnvironment.new()
var mat := ShaderMaterial.new()
var phase := 0.0
var wind_speed := 3.0
var night := 0.0
var ssr_level := 0; var vol_level := 0; var gi := false; var live_sky := true; var flash := 0.0
const LAT := 47.03

func _ready() -> void:
	var n := FastNoiseLite.new()
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH; n.frequency = 0.035; n.fractal_octaves = 4; n.seed = 11
	var t := ImageTexture3D.new()
	var im := n.get_seamless_image_3d(64, 64, 64)
	t.create(Image.FORMAT_L8, 64, 64, 64, false, im)
	mat.shader = load("res://shaders/sky.gdshader")
	mat.set_shader_parameter("cloud_noise", t)
	var s := Sky.new()
	s.sky_material = mat; s.radiance_size = Sky.RADIANCE_SIZE_256; s.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	env.background_mode = Environment.BG_SKY; env.sky = s
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.ambient_light_sky_contribution = 1.0
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.0; env.tonemap_agx_contrast = 1.35
	env.ssao_enabled = true; env.ssao_radius = 1.2; env.ssao_intensity = 2.2; env.ssao_power = 1.4; env.ssao_light_affect = 0.15
	env.glow_enabled = true; env.glow_intensity = 0.35; env.glow_strength = 0.9; env.glow_bloom = 0.0; env.glow_hdr_threshold = 1.3; env.glow_blend_mode = Environment.GLOW_BLEND_MODE_SCREEN
	env.fog_enabled = true; env.fog_mode = Environment.FOG_MODE_EXPONENTIAL; env.fog_aerial_perspective = 0.85; env.fog_sky_affect = 0.0
	we.environment = env; add_child(we)
	sun.shadow_enabled = true; sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 220.0; sun.directional_shadow_split_1 = 0.045; sun.directional_shadow_split_2 = 0.14; sun.directional_shadow_split_3 = 0.40
	sun.directional_shadow_blend_splits = true; sun.directional_shadow_fade_start = 0.85; sun.light_angular_distance = 0.5; sun.shadow_bias = 0.04; sun.shadow_normal_bias = 1.2; sun.shadow_blur = 1.0
	add_child(sun)
	apply()

func sun_vector(h: float) -> Vector3:
	## late June in Chisinau; clock is local summer time
	var dec := deg_to_rad(23.0); var la := deg_to_rad(LAT); var ha := deg_to_rad((h - 13.1) * 15.0)
	var y := sin(la) * sin(dec) + cos(la) * cos(dec) * cos(ha)
	var ea := -cos(dec) * sin(ha); var no := cos(la) * sin(dec) - sin(la) * cos(dec) * cos(ha)
	return Vector3(ea, y, -no).normalized()

func sun_height() -> float: return sun_vector(hour).y

func apply() -> void:
	var s := sun_vector(hour)
	night = 1.0 - smoothstep(-0.09, 0.03, s.y)
	var am := 1.0 / maxf(s.y + 0.15 * pow(maxf(93.885 - rad_to_deg(acos(clampf(s.y, -1, 1))), 0.1), -1.253), 0.02)
	var tr := Vector3(exp(-0.055 * am), exp(-0.125 * am), exp(-0.285 * am)) * exp(-0.055 * am * (1.0 + fog * 2.0))
	var up := smoothstep(-0.01, 0.05, s.y)
	var c := Color(tr.x, tr.y, tr.z)
	var block := 1.0 - 0.985 * smoothstep(0.55, 0.92, cloud)
	var moon := Vector3(-0.35, 0.62, 0.45).normalized()
	if s.y > -0.01:
		var lc := c / maxf(c.r, 0.001); var awb := smoothstep(4.0, 14.0, am)      # low sun: the camera's white balance takes back part of the red
		sun.light_color = lc.lerp(Color(1.0, pow(lc.g, 0.65) * 0.88 + 0.12, pow(lc.b, 0.65) * 0.88 + 0.12), awb); sun.light_energy = 3.4 * c.r * up * block
		sun.look_at_from_position(Vector3.ZERO, -s, Vector3.UP if absf(s.y) < 0.98 else Vector3.RIGHT)
	else:
		sun.light_color = Color(0.62, 0.74, 1.0); sun.light_energy = 0.018 * night * (1.0 - 0.9 * cloud)
		sun.look_at_from_position(Vector3.ZERO, -moon, Vector3.UP)
	sun.shadow_enabled = sun.light_energy > 0.004
	sun.light_angular_distance = 0.5 + 3.0 * smoothstep(0.3, 0.7, cloud)
	mat.set_shader_parameter("coverage", cloud); mat.set_shader_parameter("density", 1.0 + 1.6 * rain + 0.8 * smoothstep(0.7, 1.0, cloud)); mat.set_shader_parameter("haze", 1.0 + 3.0 * fog + 0.6 * cloud)
	mat.set_shader_parameter("sun_color", Vector3(tr.x, tr.y, tr.z) * 3.2 * up); mat.set_shader_parameter("star_gain", night * (1.0 - smoothstep(0.4, 0.9, cloud))); mat.set_shader_parameter("moon_dir", moon); mat.set_shader_parameter("true_sun", s)
	env.fog_density = 0.00016 + 0.0009 * rain + 0.012 * fog * fog + 0.00012 * cloud
	var day := smoothstep(-0.1, 0.3, s.y)
	env.fog_light_color = Color(0.60, 0.68, 0.78).lerp(Color(0.62, 0.64, 0.66), cloud); env.fog_light_energy = 0.004 + 0.016 * (1.0 - night) + 0.85 * day; env.fog_sun_scatter = 0.15 * (1.0 - cloud)
	env.ambient_light_energy = 1.0 + flash * 3.0; env.background_energy_multiplier = 1.0 + flash * 2.0
	# screen-space effects only while they show
	env.ssr_enabled = ssr_level > 0 and wet > 0.12; env.ssr_max_steps = 40 if ssr_level < 2 else 64; env.ssr_fade_in = 0.12; env.ssr_fade_out = 1.6; env.ssr_depth_tolerance = 0.45
	env.ssil_enabled = gi and s.y > 0.02; env.ssil_radius = 3.0; env.ssil_intensity = 0.8
	var vol := vol_level > 0 and (fog > 0.15 or (night > 0.3 and rain + fog > 0.05)); env.volumetric_fog_enabled = vol
	if vol: env.volumetric_fog_density = 0.004 + 0.030 * fog * fog + 0.004 * rain; env.volumetric_fog_length = 70.0; env.volumetric_fog_albedo = Color(0.9, 0.92, 0.95); env.volumetric_fog_ambient_inject = 0.35 * (1.0 - night); env.volumetric_fog_anisotropy = 0.55; env.volumetric_fog_sky_affect = 0.0
	RenderingServer.global_shader_parameter_set("sun_dir", s if s.y > -0.12 else moon)
	RenderingServer.global_shader_parameter_set("night", night)
	RenderingServer.global_shader_parameter_set("wetness", wet); RenderingServer.global_shader_parameter_set("puddles", pud); RenderingServer.global_shader_parameter_set("rain", rain)

func tick(dt: float) -> void:
	phase += dt
	RenderingServer.global_shader_parameter_set("wind", Vector4(0.86, 0.5, wind_speed, phase))
