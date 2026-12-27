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
// ---- the end: a message on the screen and in default.log, never a silent black screen
void gfx_say(const char *a, const char *b, const char *c, bool (*leave)(void));
static pthread_t first; static char why[400]; static volatile int stopping;      // 1 some thread has a reason, 2 it is written down, 3 the first thread shows it
static bool leave(void) { for (u32 i = 0; i < 4; i++) { INPUT_STATE s; memset(&s, 0, sizeof s); if (XamInputGetState(i, 0, &s) == 0 && s.gamepad.buttons & 0xF030) return true; } return false; }      // any of A B X Y Start Back
static void show(void)
{
	stopping = 3; static char t[480]; int n = 0, k = 0; for (const char *c = why; *c && n < 470; c++) { if (k++ > 44 && *c == ' ') { t[n++] = '\n'; k = 0; } else t[n++] = *c; } t[n] = 0;
	gfx_say("Durlesti Ride can't go on", t, strstr(why, "Media") || strstr(why, "files") ? "Copy default.xex together with its whole Media folder.\nThe file default.log next to default.xex says more.\nPress A to leave." : "The file default.log next to default.xex says more.\nPress A to leave.", leave); exit(1);
}
void stand_by(void) { if (stopping == 2 && pthread_equal(pthread_self(), first)) show(); }      // the first thread asks now and then whether another one has failed
void die(const char *f, ...)
{
	char b[400]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); xsdk_log_write("STOP: %s", b); bool me = pthread_equal(pthread_self(), first); if (stopping == 3 && me) exit(1);      // even the message fails
	int none = 0; if (__atomic_compare_exchange_n(&stopping, &none, 1, false, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) { memcpy(why, b, sizeof why); __atomic_store_n(&stopping, 2, __ATOMIC_RELEASE); } if (me) show();
	jobs_wake(); xsdk_thread_sleep(140000); exit(1);
}
// A wrong address or a bad instruction: the kernel calls this on the thread that did it. It writes down where, then lets the thread go on in after_fault.
// (The kernel's handler and the places in its record as xsdk's docs/HARDWARE.md found them on a console.)
static char fault[200]; static void after_fault(void) { die("%s", fault); }
static int on_fault(u32 **two)
{
	static volatile int n; u32 *r = two[0], *c = two[1]; u32 sp = c[9]; if (n++) { xsdk_log_write("a second fault, at %08X: leaving", (unsigned)c[2]); XamLoaderTerminateTitle(); for (;;) xsdk_thread_sleep(1000); }
	snprintf(fault, sizeof fault, "A fault in the program: code %08X at %08X, address %08X", (unsigned)r[0], (unsigned)c[2], (unsigned)(r[4] > 1 ? r[6] : r[5])); xsdk_log_write("%s, called from %08X, stack %08X", fault, (unsigned)c[3], (unsigned)sp);
	u32 region; __asm__ volatile("mr %0, 13" : "=r"(region)); u32 top = *(volatile u32 *)(region + 0x70), low = *(volatile u32 *)(region + 0x74); char l[160] = ""; int k = 0; for (u32 p = sp, i = 0; i < 14 && p >= low && p + 8 < top && !(p & 3); i++) { u32 q = *(u32 *)p; if (q <= p || q + 8 >= top) break; k += snprintf(l + k, sizeof l - (size_t)k, " %08X", (unsigned)*(u32 *)(q + 4)); p = q; } xsdk_log_write("fault: under%s", l);
	u32 at = (sp - 1024) & ~15u; if (at < low + 8192 || at > top) { XamLoaderTerminateTitle(); for (;;) xsdk_thread_sleep(1000); } *(u32 *)at = 0; c[8] = 0; c[9] = at; c[2] = (u32)after_fault; return -1;
}
static void watch_faults(void)
{
	HANDLE k = 0; void *f = NULL; if (XexGetModuleHandle("xboxkrnl.exe", &k) || XexGetProcedureAddress(k, 0x36D, &f) < 0 || !f) { log_line("no fault handler"); return; } (void)((u32 (*)(u32, u32))f)((u32)on_fault, (u32)on_fault);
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
	log_line("Durlesti Ride 1.1"); first = pthread_self(); (void)xsdk_thread_move(0); watch_faults(); xsdk_on_terminate(still); int r = game_main(); silent = true; still();
	if (feeder) { XsdkAudioStats a; xsdk_audio_stats(&a); log_line("sound: %u pieces played, %u missed", (unsigned)a.played, (unsigned)a.silent); (void)xsdk_audio_close(); const int64_t t = -20000000; (void)NtWaitForSingleObjectEx(feeder, USER_MODE, 0, &t); (void)NtClose(feeder); } return r;
}
