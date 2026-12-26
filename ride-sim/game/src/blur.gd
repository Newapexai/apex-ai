extends CompositorEffect
## Motion blur along the motion of every pixel, for as long as the shutter is open.
var _prev := Transform3D.IDENTITY; var _frame := -9
var rd: RenderingDevice; var shader: RID; var pipe: RID; var samp: RID; var shutter := 0.3; var near := 0.045; var far := 14000.0      # set by the camera: the projection the renderer hands out has its depth reversed and gives wrong planes
func _init() -> void:
	effect_callback_type = CompositorEffect.EFFECT_CALLBACK_TYPE_POST_TRANSPARENT; needs_motion_vectors = true; rd = RenderingServer.get_rendering_device(); RenderingServer.call_on_render_thread(_setup)
func _setup() -> void:
	shader = rd.shader_create_from_spirv((load("res://shaders/blur.glsl") as RDShaderFile).get_spirv()); pipe = rd.compute_pipeline_create(shader); var s := RDSamplerState.new(); s.min_filter = RenderingDevice.SAMPLER_FILTER_LINEAR; s.mag_filter = RenderingDevice.SAMPLER_FILTER_LINEAR; samp = rd.sampler_create(s)
func _notification(w: int) -> void:
	if w == NOTIFICATION_PREDELETE and rd:
		if shader.is_valid(): rd.free_rid(shader)
		if samp.is_valid(): rd.free_rid(samp)
func _render_callback(_t: int, data: RenderData) -> void:
	if not pipe.is_valid(): return
	var sd := data.get_render_scene_data(); var T := sd.get_cam_transform(); var P := sd.get_cam_projection(); var f := Engine.get_frames_drawn(); var rel := _prev.affine_inverse() * T; var jump := f - _frame > 3 or rel.origin.length() > 3.0; _prev = T; _frame = f
	if shutter < 0.02 or jump: return
	var b: RenderSceneBuffersRD = data.get_render_scene_buffers(); var size := b.get_internal_size()
	if size.x == 0: return
	if not b.has_texture("ride", "copy"): b.create_texture("ride", "copy", RenderingDevice.DATA_FORMAT_R16G16B16A16_SFLOAT, RenderingDevice.TEXTURE_USAGE_SAMPLING_BIT | RenderingDevice.TEXTURE_USAGE_CAN_COPY_TO_BIT | RenderingDevice.TEXTURE_USAGE_STORAGE_BIT, RenderingDevice.TEXTURE_SAMPLES_1, size, 1, 1, true, false)
	var col := b.get_color_layer(0); var vel := b.get_velocity_layer(0); var cp := b.get_texture_slice("ride", "copy", 0, 0, 1, 1); if not vel.is_valid(): return
	var B := rel.basis; var o := rel.origin; var pc := PackedFloat32Array([B.x.x, B.y.x, B.z.x, o.x, B.x.y, B.y.y, B.z.y, o.y, B.x.z, B.y.z, B.z.z, o.z, 1.0 / P.x.x, absf(1.0 / P.y.y), near, far, size.x, size.y, shutter, 0.0]).to_byte_array(); var gx := (size.x + 7) / 8; var gy := (size.y + 7) / 8; var dep := b.get_depth_layer(0)
	for p in 2:       # pass 0 copies, pass 1 blurs
		var u0 := _tex(0, col if p == 0 else cp); var u1 := _tex(1, vel); var u2 := RDUniform.new(); u2.uniform_type = RenderingDevice.UNIFORM_TYPE_IMAGE; u2.binding = 2; u2.add_id(cp if p == 0 else col); pc.encode_float(76, float(p))
		var us := UniformSetCacheRD.get_cache(shader, 0, [u0, u1, u2, _tex(3, dep)]); var l := rd.compute_list_begin(); rd.compute_list_bind_compute_pipeline(l, pipe); rd.compute_list_bind_uniform_set(l, us, 0); rd.compute_list_set_push_constant(l, pc, pc.size()); rd.compute_list_dispatch(l, gx, gy, 1); rd.compute_list_end()
func _tex(b: int, t: RID) -> RDUniform:
	var u := RDUniform.new(); u.uniform_type = RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE; u.binding = b; u.add_id(samp); u.add_id(t); return u
