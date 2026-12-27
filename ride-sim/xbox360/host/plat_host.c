// The PC test build: no window, a scripted controller, sound into a buffer.
#include "../src/base.h"
#include <stdarg.h>
#include <stdio.h>
#include <time.h>
#include <unistd.h>
const char *media_dir(void) { static char b[256]; const char *e = getenv("MEDIA"); snprintf(b, sizeof b, "%s/", e ? e : "Media"); return b; }
const char *save_dir(void) { static char b[256]; const char *e = getenv("SAVES"); snprintf(b, sizeof b, "%s/", e ? e : "."); return b; }
void log_line(const char *f, ...) { va_list a; va_start(a, f); vfprintf(stderr, f, a); va_end(a); fputc('\n', stderr); }
void stand_by(void) { }
void die(const char *f, ...) { va_list a; va_start(a, f); fprintf(stderr, "STOP: "); vfprintf(stderr, f, a); va_end(a); fputc('\n', stderr); fflush(NULL); _exit(3); }
bool host_fixed; static double virt; void (*host_frame)(void);      // fixed: every picture is a thirtieth of a second, however long it takes
double now_s(void) { static double b; struct timespec t; if (host_fixed) return virt; clock_gettime(CLOCK_MONOTONIC, &t); double s = (double)t.tv_sec + t.tv_nsec * 1e-9; if (!b) b = s; return virt = s - b; }
void sleep_ms(int ms) { usleep((useconds_t)ms * 1000); if (host_fixed) virt += ms * .001; }
void place_thread(int k) { (void)k; }
pad host_pad; void pad_read(pad *p) { static u32 was; if (host_fixed) virt += 1 / 30.0; if (host_frame) host_frame(); *p = host_pad; p->on = true; p->hit = p->down & ~was; was = p->down; }
float host_rumble[2]; void pad_rumble(float a, float b) { host_rumble[0] = a; host_rumble[1] = b; } bool guide_open(void) { return false; }
void (*host_mix)(float *, float *, int); void audio_start(void (*m)(float *, float *, int)) { host_mix = m; }
