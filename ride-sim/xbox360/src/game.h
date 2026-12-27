// What the rest of the game shares: settings, camera, picture, menus, sound.
#pragma once
#include "bike.h"
#include "sky.h"
typedef struct {
	u32 magic, bytes; float fov, stabil, shake, lens, grain, steer, vol, v_motor, v_tyres, v_wind, v_world, rumble, hour, hud_scale, edge; s32 mount, machine, paint, weather, clock, changing, horizon, drops, blur, invert, assist, drain, mph, hud, hud_speed, hud_battery, hud_street, hud_map, hud_fps, seen_help; float best_m[MACHINES], best_s[MACHINES];
} settings;
extern settings cfg; void cfg_load(void); void cfg_save(void);
enum { CHEST, HELMET, BARS, FOLLOW, MOUNTS }; extern const char *const MOUNT_NAME[MOUNTS];

// cam.c: the action camera
typedef struct { xf at; float tanx, tany, alpha, shutter; float yaw, pitch, look_t, wet; v3 sway; bool cut; } camera; extern camera cam;      // cut: a new place, nothing to blur from
void cam_snap(void); void cam_kick(float pitch, float roll); void cam_follow(const xf *rig, const ride *r, float dt); void cam_orbit(v3 at, float angle, float bob, float dt);
void cam_lens(const ride *r, float dt, float fov_v);

// fx.c: rain, splashes, dust and spray
void fx_open(void); void fx_tick(const ride *r, float dt); void fx_draw(const view *v);

// scene.c: the whole picture
typedef struct { const ride *r; bool lamp_on, tail_on; float lamp, brake, dark; bool menu; } scene; extern float scene_scale; extern int scene_size, scene_skip;
void scene_open(void); void scene_draw(const scene *s, float dt); bool scene_fit(float gpu_ms, float dt);      // picks the size of the 3D picture

// ui.c: letters, riding display, menus, map, the machine's own display
void ui_open(void); void ui_begin(int w, int h); void ui_end(void); void ui_rect(float x, float y, float w, float h, u32 rgba); enum { F_SMALL, F_TEXT, F_TITLE, F_BOLD, F_DIGITS, F_PANEL }; float ui_text(int font, float size, float x, float y, const char *s, u32 rgba, int align); float ui_width(int font, float size, const char *s);
void ui_toast(const char *s, float t); void ui_loading(float k, const char *what); void ui_hud(const ride *r, float dt); void ui_menu(float dt); void dash_draw(const ride *r, bool lamp);
enum { P_NONE, P_MAIN, P_MACHINE, P_PLACE, P_SKY, P_CAMERA, P_SETTINGS, P_RIDING, P_HUD, P_AUDIO, P_KEYS, P_ABOUT, P_PAUSE, PAGES }; extern int ui_page; void ui_show(int page); void ui_input(const pad *p, float dt); extern float ui_fps, ui_cpu_ms;

// main.c: what menus ask for
enum { ST_MENU, ST_RIDE, ST_PAUSE }; extern int game_state; extern ride me; enum { PLACES = 7 }; extern const char *const PLACE_NAME[PLACES], *const PAINT_NAME[3];
void game_start(int place); void game_machine(int kind); void game_resume(void); void game_to_menu(void); void game_back_to_road(void); void game_quit(void); void game_weather(void); void plat_quit(void);

// sound.c
void sound_open(void); void sound_tick(const ride *r, const controls *in, float dt, int near_things); void sound_note(const ride *r); enum { SND_CLICK, SND_MENU }; void sound_click(int k); void sound_machine(int kind);
