// Durlești Ride for the Xbox 360: start, controls, the clock everything runs by, saving. Port of main.gd.
#include <stdio.h>
#include "game.h"
static const settings FRESH = { 0x52444C31, sizeof(settings), 118, .35f, 1, .75f, .5f, 1, .85f, 1, 1, .9f, .9f, .8f, 17.2f, 1, .05f, CHEST, SURRON, 0, 1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 0, 0, 0, { 0, 0, 0 }, { 0, 0, 0 } };
settings cfg; int game_state = ST_MENU; ride me; const char *const PAINT_NAME[3] = { "Black", "Green", "White" }; static const v3 PAINT[3] = { { .012f, .012f, .013f }, { .56f, .62f, .27f }, { .80f, .80f, .78f } };
const char *const PLACE_NAME[PLACES] = { "Strada Nicolae Gribov, Durlești", "Strada Alba Iulia, Chișinău", "Strada Tudor Vladimirescu", "Forest track", "Strada Nicolae Testemițanu", "Șoseaua Balcani, the ring road", "Field track" };
static const struct { v2 p, d; int kind; const char *name; } SPOT[PLACES] = { { { 985, 868 }, { .84f, -.54f }, 0, "Strada Nicolae Gribov" }, { { 1300, -968 }, { -1, -.2f }, 0, "Strada Alba Iulia" }, { { 1394, 237 }, { -.5f, -.8f }, 0, "Strada Tudor Vladimirescu" }, { { -293, -176 }, { -.34f, -.94f }, 2, "" }, { { -300, 1500 }, { 1, -.4f }, 0, "Strada Nicolae Testemițanu" }, { { -1100, -470 }, { .88f, -.48f }, 0, "" }, { { -1000, 1500 }, { 1, 0 }, 2, "" } };
// ---- saving, on a worker so that no picture waits for the disk
static settings on_disk; static job save_job; static volatile bool save_ok = true; static void save_run(job *j) { (void)j; save_ok = save_put("settings.bin", &on_disk, sizeof on_disk); }
static bool sane(const settings *s) { const float *f = &s->fov; for (int i = 0; i < 15; i++) if (!(f[i] >= -1 && f[i] <= 200)) return false; for (int i = 0; i < MACHINES; i++) if (!(s->best_m[i] >= 0 && s->best_m[i] < 1e6f)) return false; return s->magic == FRESH.magic && s->bytes == sizeof *s && s->mount >= 0 && s->mount < MOUNTS && s->machine >= 0 && s->machine < MACHINES && s->paint >= 0 && s->paint < 3 && s->weather >= 0 && s->weather < WEATHERS && s->clock >= 0 && s->clock < 4 && s->blur >= 0 && s->blur < 3 && s->fov >= 80 && s->fov <= 150 && s->hud_scale >= .5f && s->hour < 24.01f; }
void cfg_load(void) { settings s = FRESH; u32 n = save_get("settings.bin", &s, sizeof s); swap32(&s, sizeof s / 4); cfg = n == sizeof s && sane(&s) ? s : FRESH; if (n && memcmp(&cfg, &s, sizeof s)) log_line("settings.bin is from another version or damaged; starting fresh"); }
void cfg_save(void)
{
	static settings last; cfg.hour = fposmod(sky.hour, 24); cfg.weather = sky.kind; if (!memcmp(&last, &cfg, sizeof cfg)) return; job_wait(&save_job); last = cfg; on_disk = cfg; swap32(&on_disk, sizeof on_disk / 4); if (!save_ok) { static bool said; if (!said) log_line("settings can't be saved in this folder"); said = true; } save_job.run = save_run; job_put(&save_job);
}
// ---- places
static controls in; static int lights = -1; static float fade, orbit, acc, stop_t, wh_last; static wall walls[96]; static post posts[128]; static v2 near_at; static bool arriving; static double arrive_t; static int at_place; static xf was_rig; static struct { float tf, tr, sf, sr, st; } was;
static void snap(void) { was_rig = ride_frame(&me); was.tf = ride_travel_f(&me); was.tr = ride_travel_r(&me); was.sf = me.spin_f; was.sr = me.spin_r; was.st = me.steer; }
static void go_to(v2 p, float h) { ground_stream(V3(p.x, 0, p.y), true); ride_place(&me, p.x, p.y, h); near_at = V2(1e9f, 0); acc = 0; memset(&in, 0, sizeof in); cam_snap(); snap(); }
static bool beside(near_road n, v2 want, v2 *p, float *h) { v2 d = n.dir; if (d.x * want.x + d.y * want.y < 0) d = V2(-d.x, -d.y); *p = V2(n.p.x - d.y * 1.6f, n.p.y + d.x * 1.6f); *h = atan2f(-d.x, -d.y); return true; }
static void go_place(int i) { near_road n; v2 p; float h; at_place = clampi(i, 0, PLACES - 1); if (!road_nearest(SPOT[at_place].p, SPOT[at_place].kind, 12, SPOT[at_place].name, &n)) die("no road at %s", PLACE_NAME[at_place]); beside(n, SPOT[at_place].d, &p, &h); go_to(p, h); arriving = true; arrive_t = now_s(); }
static void respawn(bool to_road) { v2 p = V2(me.safe.x, me.safe.z); float h = me.safe_yaw; near_road n; if (to_road && road_nearest(V2(me.pos.x, me.pos.z), 2, 12, "", &n)) beside(n, V2(-sinf(me.yaw), -cosf(me.yaw)), &p, &h); go_to(p, h); fade = maxf(fade, .6f); }
void game_start(int i) { me.soc = me.soc < .05f ? 1 : me.soc; go_place(i); game_state = ST_RIDE; ui_show(P_NONE); fade = 1; cfg_save(); if (!cfg.seen_help) { cfg.seen_help = 1; ui_toast("RT gas   LT brakes   left stick steers   hold B for a wheelie   Start menu", 9); } }
static void new_ride(int k) { float soc = me.s ? me.soc : 1; v3 p = me.pos; float h = me.yaw; bool had = me.s != NULL; ride_init(&me, k); me.probe = ground_probe; me.walls = walls; me.posts = posts; me.soc = soc; bike_use(k); if (had) go_to(V2(p.x, p.z), h); }
void game_machine(int k) { if (k == cfg.machine) return; cfg.machine = k; new_ride(k); me.soc = 1; sound_machine(k); }
void game_resume(void) { game_state = ST_RIDE; ui_show(P_NONE); cfg_save(); } static void pause_(void) { game_state = ST_PAUSE; ui_show(P_PAUSE); cfg_save(); }
void game_to_menu(void) { game_state = ST_MENU; ui_show(P_MAIN); respawn(true); cfg_save(); } void game_back_to_road(void) { respawn(true); } void game_weather(void) { sky_jump(cfg.weather); }
static bool leaving; void game_quit(void) { leaving = true; }
// ---- hands
static void hands(const pad *p, float dt)
{
	float L = -p->lx, s = signf_(L) * powf(fabsf(L), 1.35f) * cfg.steer, a = fabsf(s); s = clampf(s, -1, 1); bool ends = a > .99f || a < .01f; float rate = (signf_(s) == signf_(in.steer) || fabsf(in.steer) < .02f ? 2.6f : 5.5f) * lerpf(1.35f, .85f, clampf(fabsf(me.v) / 18, 0, 1)); if (fabsf(s) < fabsf(in.steer)) rate = 4.6f; in.steer = ends ? toward(in.steer, s, rate * dt) : lerpf(in.steer, s, minf(dt * 14, 1));
	float t = p->rt, b = p->lt; bool rear = p->down & B_A; in.thr = toward(in.thr, t, dt * (t > in.thr ? 3.6f : 9)); in.bf = toward(in.bf, b * (me.v < .2f && fabsf(me.v) < .3f ? 0 : 1), dt * (b > in.bf ? 4 : 9)); in.br = toward(in.br, maxf(b * .85f, rear), dt * (b > 0 || rear ? 5 : 9)); in.back = fabsf(me.v) < .9f && t < .05f ? b : 0; if (in.back > 0 && me.v < .25f) in.bf = in.br = 0;
	in.wheelie = p->down & B_B ? 1 : 0; float y = clampf((fabsf(p->ly) - .3f) / .7f, 0, 1) * -signf_(p->ly); in.shift = toward(in.shift, y, dt * 3.5f); float lx = -p->rx, ly = p->ry * (cfg.invert ? -1 : 1); if (lx * lx + ly * ly > .01f) { float k = minf(dt * 7, 1); cam.yaw = lerpf(cam.yaw, lx * 2.2f, k); cam.pitch = lerpf(cam.pitch, ly * .7f, k); cam.look_t = .15f; }
	if (p->down & B_LB) { cam.yaw = PI; cam.look_t = .02f; } else if (fabsf(cam.yaw) > 2.7f) cam.yaw = 0;
	if (p->hit & B_Y) { char m[40]; cfg.mount = (cfg.mount + 1) % MOUNTS; cam_snap(); snprintf(m, sizeof m, "%s camera", MOUNT_NAME[cfg.mount]); ui_toast(m, 1.8f); }
	if (p->hit & B_RB) { char m[40]; me.mode = (me.mode + 1) % me.s->n_modes; snprintf(m, sizeof m, "Mode %s", me.s->modes[me.mode].name); ui_toast(m, 1.8f); sound_click(SND_CLICK); }
	if (p->hit & B_BACK) respawn(true); if (p->hit & B_UP) { cfg.hud_map = !cfg.hud_map; if (cfg.hud_map) cfg.hud = 1; } if (p->hit & B_DOWN) cfg.hud = !cfg.hud;
}
static void near_things(void)
{
	float dx = me.pos.x - near_at.x, dz = me.pos.z - near_at.y; static u32 st; if (dx * dx + dz * dz < 2.25f && st == chunks_stamp()) return; st = chunks_stamp(); near_at = V2(me.pos.x, me.pos.z); me.n_walls = chunks_walls(me.pos.x, me.pos.z, 4, walls, N_OF(walls)); me.n_posts = trees_posts(me.pos.x, me.pos.z, 4, posts, 64); me.n_posts += props_posts(me.pos.x, me.pos.z, 4, posts + me.n_posts, N_OF(posts) - me.n_posts);
}
static void rumble(float dt)
{
	static float low, high; if (game_state != ST_RIDE || arriving) { low = high = 0; pad_rumble(0, 0); return; } static const float ROUGH[SURFACES] = { .02f, .06f, .22f, .20f, .22f, .26f, .32f, .10f }; low = maxf(low - dt * 5, clampf(me.hit * .9f + me.bottom * .8f, 0, 1)); if (me.crash > 0 && me.crash < .25f) low = 1; float slip = clampf(fabsf(me.us_r) / 3 + me.slide * .4f, 0, 1), gnd = me.air > .03f ? 0 : 1;
	high = lerpf(high, clampf((ROUGH[me.surf_r] * minf(fabsf(me.v) / 9, 1.3f) + slip * .4f) * gnd + .05f * clampf(me.fdrive / me.s->force, 0, 1), 0, 1), minf(dt * 12, 1)); pad_rumble(low * cfg.rumble, high * cfg.rumble);
}
static float part_a, part_b; static const char *part_name = ""; static void part(const char *n, float a, float b) { static double t; double q = now_s(); if (*part_name) log_line("%s: %.1f s", part_name, q - t); t = q; part_name = n; part_a = a; part_b = b; if (TX.font) ui_loading(a, n); } static void tick(float k) { if (TX.font) ui_loading(lerpf(part_a, part_b, k), part_name); }
int game_main(void)
{
	cfg_load(); jobs_start(4); gfx_open(); ui_open(); part("Textures", 0, .5f); pak_open(tick); part("Ground", .5f, .65f); ground_open(tick); part("Streets", .65f, .68f); roads_open(); chunks_open(); part("Trees", .68f, .75f); plants_open(); props_open(); horizon_open(); part("Machines", .75f, .88f); bikes_open(tick);
	part("Sounds", .88f, .95f); sound_open(); part("Sky", .95f, .98f); sky_open(); fx_open(); scene_open(); TX.dash = tex_new(FMT_COLOR, 256, 128, 1, TX_CLAMP, 0); near_at = V2(1e9f, 0); new_ride(cfg.machine); dash_draw(&me, false); go_place(0); sky.hour = cfg.hour; sky.speed = cfg.clock; sky.changing = cfg.changing; sky_jump(cfg.weather); ui_show(P_MAIN); part("", .98f, 1);
	double last = now_s(), stat_t = last; int frames = 0, slow = 0; float gsum = 0, csum = 0, worst = 0; pad p; float dash_t = 0; fade = 1;
	while (!leaving) {
		double t0 = now_s(); float dt = (float)(t0 - last); last = t0; float n60 = roundf(dt * 60); if (n60 >= 1 && fabsf(dt * 60 - n60) < .3f) dt = n60 / 60; float real = dt; dt = clampf(dt, .001f, .1f); ui_fps = lerpf(ui_fps, 1 / maxf(real, .001f), .1f);
		if (arriving) {      // the first pictures of a place wait until it is there
			ground_stream(me.pos, false); chunks_stream(me.pos, false); grass_stream(me.pos, false); bool busy = ground_busy() || nets_busy() || chunks_busy() || grass_busy(); if (busy && now_s() - arrive_t < 40) { ui_loading(-1, PLACE_NAME[at_place]); sleep_ms(5); last = now_s(); sound_tick(&me, &in, .03f, 0); continue; }
			arriving = false; log_line("%s ready after %.1f s", PLACE_NAME[at_place], now_s() - arrive_t); ride_place(&me, me.pos.x, me.pos.z, me.yaw); near_at = V2(1e9f, 0); cam_snap(); snap(); sky.expo = 0; last = now_s();
		}
		pad_read(&p); bool frozen = guide_open() || !p.on; if (game_state == ST_RIDE && (frozen || p.hit & B_START)) pause_(); else if (!frozen) ui_input(&p, dt); if (arriving) continue;
		me.assist = cfg.assist; me.drain = cfg.drain; sky.speed = cfg.clock; sky.changing = cfg.changing; bool run = game_state == ST_RIDE;
		if (run) {
			hands(&p, dt); me.wet = sky.wet; acc += dt; const float STEP_ = 1 / 120.0f;
			while (acc >= STEP_) { acc -= STEP_; snap(); near_things(); ride_tick(&me, STEP_, &in); sound_note(&me); if (me.wh_t > 0) wh_last = me.wh_t; if (me.crash > 0 && me.crash < .012f) { char m[80]; snprintf(m, sizeof m, "%s", me.why); if (m[0] >= 'a' && m[0] <= 'z') m[0] -= 32; ui_toast(m, 1.8f); cam_kick(-1.6f, 2.2f); } }
			if (me.wh_done > 3) { char m[80]; bool best = me.wh_done > cfg.best_m[cfg.machine]; if (best) { cfg.best_m[cfg.machine] = me.wh_done; cfg.best_s[cfg.machine] = wh_last; } snprintf(m, sizeof m, best ? "Wheelie %.0f m, %.1f s, your longest" : "Wheelie %.0f m, %.1f s", me.wh_done, wh_last); ui_toast(m, 2.6f); } me.wh_done = 0;
			if (me.crash > 0) { fade = clampf((me.crash - 1.3f) * 1.6f, 0, 1); if (me.crash > 2.1f) { respawn(false); fade = 1; } } else fade = toward(fade, 0, dt * 1.6f); stop_t = 0;
		} else { fade = toward(fade, 0, dt * 1.6f); in.thr = in.bf = in.br = 0; }
		float d = game_state == ST_PAUSE ? 0 : dt, k = clampf(acc * 120, 0, 1); xf now = ride_frame(&me), rig = len(sub(now.o, was_rig.o)) < 3 ? xf_mix(was_rig, now, k) : now; bool night = sky.night > .25f || sky.fog > .3f || sky.rain > .4f; if (p.hit & B_X && run) { bool on = lights < 0 ? night : lights; lights = !on; ui_toast(lights ? "Lights on" : "Lights off", 1.8f); sound_click(SND_CLICK); }
		bool on = lights < 0 ? night : lights; float live = me.soc > .001f, brake = maxf(in.bf, in.br), tf = ride_travel_f(&me), tr = ride_travel_r(&me);
		bike_look l = { .rig = rig, .steer = lerpf(was.st, me.steer, k), .tf = lerpf(was.tf, tf, k), .tr = lerpf(was.tr, tr, k), .spin_f = fabsf(me.spin_f - was.sf) < 20 ? lerpf(was.sf, me.spin_f, k) : me.spin_f, .spin_r = fabsf(me.spin_r - was.sr) < 20 ? lerpf(was.sr, me.spin_r, k) : me.spin_r, .thr = in.thr, .bf = in.bf, .br = in.br, .lean = me.lean, .crouch = clampf(.042f * fabsf(me.ax) + maxf(me.v - 9, 0) * .03f, 0, 1), .sway = add(cam.sway, V3(0, me.yr * .6f, me.shift)), .rider = game_state != ST_MENU, .inside = cfg.mount != FOLLOW, .paint = cfg.machine == SURRON ? PAINT[cfg.paint] : PAINT[0], .lamp = (on ? 1 : .12f) * live, .brake = brake > .05f, .ground = me.pos.y }; bike_pose(&l, d);
		if (game_state == ST_MENU) { orbit += dt * .10f; cam_orbit(add(me.pos, V3(0, cfg.machine == SURRON ? .68f : .62f, 0)), orbit + me.yaw + .9f, orbit * .7f, dt); } else cam_follow(&rig, &me, d);
		sky_tick(dt, run, cam.at.o); ground_stream(me.pos, false); chunks_stream(me.pos, false); grass_stream(me.pos, false); fx_tick(&me, d); dash_t -= dt; if (dash_t <= 0) { dash_t = .1f; dash_draw(&me, on); }
		scene_fit(gfx_gpu_ms(), dt); gfx_st = (gfx_stats){ 0 }; scene s = { .r = &me, .lamp_on = on, .tail_on = sky.night > .3f && (on || in.bf > .05f), .lamp = live, .brake = brake, .dark = fade, .menu = game_state == ST_MENU }; scene_draw(&s, dt);
		ui_begin(SCREEN_W, SCREEN_H); if (game_state == ST_RIDE) ui_hud(&me, dt); else ui_menu(dt); ui_end(); float cpu = (float)(now_s() - t0) * 1000; ui_cpu_ms = lerpf(ui_cpu_ms, cpu, .1f); gfx_present(2); sound_tick(&me, &in, dt, me.n_posts); rumble(dt); me.hit = me.bottom = 0;
		// the log beside the game tells what this console really does
		frames++; gsum += gfx_gpu_ms(); csum += cpu; worst = maxf(worst, real); slow += real > .036f; if (t0 - stat_t > 20) { log_line("%.1f fps, longest picture %.0f ms, %d of %d late, chip %.1f ms, processor %.1f ms, %d%% size, detail %.2f, %u draws, %u k triangles, at %.0f %.0f", frames / (t0 - stat_t), worst * 1000, slow, frames, gsum / frames, csum / frames, (int)(scene_scale * 100 + .5f), detail, (unsigned)gfx_st.draws, (unsigned)gfx_st.tris / 1000, me.pos.x, me.pos.z); stat_t = t0; frames = slow = 0; gsum = csum = worst = 0; }
	}
	pad_rumble(0, 0); cfg_save(); job_wait_all(); return 0;
}
