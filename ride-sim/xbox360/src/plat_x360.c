// The console under the game: files, clock, threads, controller, sound.
#include <pthread.h>
#include <stdarg.h>
#include <stdio.h>
#include <time.h>
#include "xsdk/audio.h"
#include "xsdk/gpu.h"
#include "xsdk/kernel.h"
#include "xsdk/log.h"
#include "xsdk/present.h"
#include "xsdk/splash.h"
#include "xsdk/terminate.h"
#include "xsdk/text.h"
#include "xsdk/thread.h"
#include "base.h"
const char *media_dir(void) { return "Media/"; } const char *save_dir(void) { return ""; }      // both in the folder of default.xex
void log_line(const char *f, ...) { char b[400]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); xsdk_log_write("%s", b); }
static pthread_t first; static volatile bool dying;
static void show(const char *what)      // why it stopped, on the screen for a while
{
	u32 w = 0, h = 0; (void)xsdk_gpu_open(); (void)xsdk_present_open(XSDK_DISPLAY_720P, 3, 2, &w, &h); if (!NT_SUCCESS(xsdk_text_open())) return;
	for (int i = 0; i < 360; i++) { u32 a; if (!NT_SUCCESS(xsdk_present_begin(&a, 2000))) return; xsdk_gpu_set_target(1280, 720); xsdk_gpu_set_viewport(0, 0, 1280, 720, 0, 1); xsdk_text_draw(96, 280, 2, 0xFFFFFFFF, "Durlesti Ride can't go on"); xsdk_text_draw(96, 340, 1, 0xFFD0D0D0, what); xsdk_text_draw(96, 380, 1, 0xFF909090, "Copy default.xex together with its Media folder. More in default.log."); xsdk_gpu_resolve(a, 1280, 720, 0xFF000000); xsdk_present_end(); }
}
void die(const char *f, ...)
{
	char b[400]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); xsdk_log_write("STOP: %s", b); bool again = dying; dying = true; if (!again && pthread_equal(pthread_self(), first)) show(b); if (!pthread_equal(pthread_self(), first) && !again) xsdk_thread_sleep(500); exit(1);
}
double now_s(void) { static time_t b; struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); if (!b) b = t.tv_sec; return (double)(t.tv_sec - b) + (double)t.tv_nsec * 1e-9; }
void sleep_ms(int ms) { xsdk_thread_sleep((u32)ms); }
void place_thread(int k) { (void)xsdk_thread_move(k < 0 ? 5 : 2u + (u32)k % 4); }      // the game draws on 0; 1 shares its core and stays free for the system
// ---- controller: whichever is connected
static int port_ = -1; static u16 shaken[2];
static float stick(int a, int b, int dead) { float x = (float)a, y = (float)b, l = sqrtf(x * x + y * y); if (l <= (float)dead) return 0; return clampf(x / l * minf((l - (float)dead) / (32000 - (float)dead), 1), -1, 1); }
void pad_read(pad *p)
{
	static u32 was; static int wait; memset(p, 0, sizeof *p); INPUT_STATE s; memset(&s, 0, sizeof s); bool on = port_ >= 0 && XamInputGetState((u32)port_, 0, &s) == 0;
	if (!on) { port_ = -1; if (--wait < 0) { wait = 15; for (int i = 0; i < 4 && !on; i++) { memset(&s, 0, sizeof s); if (XamInputGetState((u32)i, 0, &s) == 0) { port_ = i; on = true; shaken[0] = shaken[1] = 0; } } } }
	if (!on) { was = 0; return; } const INPUT_GAMEPAD *g = &s.gamepad; p->on = true; p->down = g->buttons; p->hit = p->down & ~was; was = p->down;
	p->lx = stick(g->thumb_lx, g->thumb_ly, 6500); p->ly = stick(g->thumb_ly, g->thumb_lx, 6500); p->rx = stick(g->thumb_rx, g->thumb_ry, 8000); p->ry = stick(g->thumb_ry, g->thumb_rx, 8000); p->lt = clampf((g->left_trigger - 20) / 225.0f, 0, 1); p->rt = clampf((g->right_trigger - 20) / 225.0f, 0, 1);
}
void pad_rumble(float a, float b) { u16 l = (u16)(clampf(a, 0, 1) * 255) << 8, h = (u16)(clampf(b, 0, 1) * 255) << 8; if (port_ < 0 || (l == shaken[0] && h == shaken[1])) return; shaken[0] = l; shaken[1] = h; INPUT_VIBRATION v = { l, h }; (void)XamInputSetState((u32)port_, 0, &v); }
bool guide_open(void) { return XamIsUIActive() != 0; }
// ---- sound, on its own thread
static void (*mix_)(float *, float *, int); static HANDLE feeder; static volatile bool silent;
static u32 feed(void *c)
{
	(void)c; place_thread(-1); static float l[256], r[256];
	while (!silent) { float *f; NTSTATUS s = xsdk_audio_next_frame(100, &f); if (s == STATUS_IO_TIMEOUT) continue; if (s != STATUS_SUCCESS) break; mix_(l, r, 256); memcpy(f, l, 1024); memcpy(f + 256, r, 1024); memset(f + 512, 0, 4096); xsdk_audio_queue_frame(); }
	return 0;
}
void audio_start(void (*m)(float *, float *, int)) { mix_ = m; NTSTATUS s = xsdk_audio_open(10); if (!NT_SUCCESS(s)) { log_line("no sound: 0x%08X", (unsigned)s); return; } s = xsdk_thread_create(&feeder, 128 << 10, feed, NULL); if (!NT_SUCCESS(s)) { feeder = 0; log_line("no sound thread: 0x%08X", (unsigned)s); } }
static void still(void) { static const INPUT_VIBRATION v; for (u32 i = 0; i < 4; i++) (void)XamInputSetState(i, 0, &v); }      // Xbox Home in the middle of a shake
int game_main(void);
int main(void)
{
	first = pthread_self(); (void)xsdk_thread_move(0); xsdk_on_terminate(still); int r = game_main(); silent = true; still();
	if (feeder) { XsdkAudioStats a; xsdk_audio_stats(&a); log_line("sound: %u pieces played, %u missed", (unsigned)a.played, (unsigned)a.silent); (void)xsdk_audio_close(); const int64_t t = -20000000; (void)NtWaitForSingleObjectEx(feeder, USER_MODE, 0, &t); (void)NtClose(feeder); } return r;
}
