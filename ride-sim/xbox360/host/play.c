// PC test: plays the real game with a scripted controller. play OUT STEP...  STEP = pictures[,key=value|button ...][@name]; @name saves a picture and the last second of sound
#include "../src/game.h"
#include <stdio.h>
extern pad host_pad; extern bool host_fixed; extern void (*host_frame)(void); extern void (*host_mix)(float *, float *, int); extern float host_rumble[2]; int game_main(void); void host_cost(const char *) __attribute__((weak)); void host_memory(void) __attribute__((weak)); static char **V; static int n_, at_ = 1, left; static const char *name_; static char out[200]; static FILE *wav; static u32 wavn; 
static float val(const char *t, const char *k, float d) { char b[16]; snprintf(b, sizeof b, ",%s=", k); const char *p = strstr(t, b); return p ? (float)atof(p + strlen(b)) : d; }
static bool btn(const char *t, const char *k) { char b[16]; snprintf(b, sizeof b, ",%s", k); const char *p = strstr(t, b); return p && (p[strlen(b)] == ',' || !p[strlen(b)] || p[strlen(b)] == '@'); }
static void frame(void)
{
	if (!host_fixed) { host_fixed = true; } static float acc; acc += 1600; float l[256], r[256]; while (acc >= 256) { acc -= 256; host_mix(l, r, 256); if (wav) { s16 o[512]; for (int i = 0; i < 256; i++) { o[i * 2] = (s16)(l[i] * 32767); o[i * 2 + 1] = (s16)(r[i] * 32767); } fwrite(o, 4, 256, wav); wavn += 1024; } }
	if (left > 0) left--;
	while (!left) {
		if (name_) { char f[300]; snprintf(f, sizeof f, "%s/%s.ppm", out, name_); gfx_shot(f); snprintf(f, sizeof f, "%s/%s.cost", out, name_); if (host_cost) host_cost(f); log_line("%s: state %d %s %.1f km/h at %.0f,%.0f nose %.0f crash %.1f %s wheelie %.1f s %.0f m hour %.2f rain %.2f rumble %.2f %.2f draws %u tris %uk", name_, game_state, me.s->id, me.v * 3.6f, me.pos.x, me.pos.z, ride_nose(&me) / DEG, me.crash, me.why, me.wh_t, me.wh_d, sky.hour, sky.rain, host_rumble[0], host_rumble[1], gfx_st.draws, gfx_st.tris / 1000); name_ = NULL; }
		if (++at_ >= n_) { game_quit(); if (host_memory) host_memory(); if (wav) { u32 h[11] = { 0x46464952, wavn + 36, 0x45564157, 0x20746d66, 16, 0x20001, 48000, 192000, 0x100004, 0x61746164, wavn }; rewind(wav); fwrite(h, 4, 11, wav); fclose(wav); wav = NULL; } host_pad = (pad){ 0 }; left = -1; return; }
		char *t = V[at_]; left = atoi(t); char *a = strchr(t, '@'); name_ = a ? a + 1 : NULL; host_pad = (pad){ .on = true, .lx = val(t, "lx", 0), .ly = val(t, "ly", 0), .rx = val(t, "rx", 0), .ry = val(t, "ry", 0), .lt = val(t, "lt", 0), .rt = val(t, "rt", 0) };
		static const struct { const char *n; u32 b; } B[] = { { "A", B_A }, { "B", B_B }, { "X", B_X }, { "Y", B_Y }, { "LB", B_LB }, { "RB", B_RB }, { "U", B_UP }, { "D", B_DOWN }, { "L", B_LEFT }, { "R", B_RIGHT }, { "S", B_START }, { "K", B_BACK } }; for (int i = 0; i < N_OF(B); i++) if (btn(t, B[i].n)) host_pad.down |= B[i].b; float w; if ((w = val(t, "w", -1)) >= 0) sky_jump((int)w); if ((w = val(t, "hour", -1)) >= 0) { sky.hour = w; sky_now(); sky.expo = 0; } if ((w = val(t, "soc", -1)) >= 0) me.soc = w;
	}
}
int main(int c, char **v)
{
	setvbuf(stderr, NULL, _IONBF, 0); V = v; n_ = c; snprintf(out, sizeof out, "%s", v[1]); char f[300]; snprintf(f, sizeof f, "%s/sound.wav", out); wav = fopen(f, "wb"); if (wav) fseek(wav, 44, SEEK_SET); host_frame = frame; game_main(); log_line("left cleanly"); return 0;
}
