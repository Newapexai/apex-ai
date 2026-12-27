// Runs the finished default.xex on this PC. The program's own machine code runs on Unicorn's PowerPC; the kernel, the display and the graphics chip
// around it are pretend ones that check what they are given and draw nothing. It finds what the other tests can't: a failed start, a refused call,
// memory the game doesn't own, a bad command to the chip. It says nothing about speed, and a real chip can still stop where this one goes on.
//   xex_run IMAGE IMPORTS SYMBOLS FOLDER [name=value ...]   (host/xex_test.sh makes the first three out of a .xex and its ELF)
#include <unicorn/unicorn.h>
#include <ctype.h>
#include <dirent.h>
#include <malloc.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64; typedef int64_t i64;
static uc_engine *uc; static u8 *mem; static const char *folder; static int problems, quiet;
static struct { u32 addr; char name[64]; } *sym; static int n_sym;
static struct { u32 slot, thunk, ordinal; char name[64]; long calls; } imp[256]; static int n_imp;
enum { PAGE = 4096, HEAP = 0x40000000, STACKS = 0x70000000, PCR = 0x80010000, KDATA = 0x80100000, OBJECTS = 0x80200000, PHYS = 0xA0000000, REGS = 0x7FC80000, RETURN = 0x80300000, SPRINGS = 0x83000000 };
static bool called; static volatile bool tick;      // after a call the processor stops and goes on at once; the tick lets others have their turn. Only at a call or a look at the clock: a stop asked for from outside can make Unicorn do an instruction twice
// ---- settings
static double o_scale = 0.2, o_seconds = 60, o_real = 1e9, o_gpu_ms = 3; static u32 o_w = 1280, o_h = 720, o_inter, o_wide = 1, o_frames = 200, o_hang = 0, o_guide = 0, o_trace = 0, o_held = 0, o_mem = 0, o_crash = 0, o_odd = 0, o_sd_view = 1; static char *o_pad = "";
// ---- time: the PC's clock slowed down, and pushed on when everything waits
static double skew; static double host(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (double)t.tv_sec + (double)t.tv_nsec * 1e-9; }
static double t0; static double now(void) { return (host() - t0) * o_scale + skew + 100; }
static u32 rd(u32 a) { return __builtin_bswap32(*(u32 *)(mem + a)); } static void wr(u32 a, u32 v) { *(u32 *)(mem + a) = __builtin_bswap32(v); }
static u16 rd16(u32 a) { return __builtin_bswap16(*(u16 *)(mem + a)); } static void wr16(u32 a, u16 v) { *(u16 *)(mem + a) = __builtin_bswap16(v); }
static u64 rd64(u32 a) { return (u64)rd(a) << 32 | rd(a + 4); } static void wr64(u32 a, u64 v) { wr(a, (u32)(v >> 32)); wr(a + 4, (u32)v); }
static u32 reg(int r) { u64 v = 0; uc_reg_read(uc, UC_PPC_REG_0 + r, &v); return (u32)v; } static void set(int r, u64 v) { uc_reg_write(uc, UC_PPC_REG_0 + r, &v); }
static u32 spr(int id) { u64 v = 0; uc_reg_read(uc, id, &v); return (u32)v; } static void sspr(int id, u64 v) { uc_reg_write(uc, id, &v); }
static const char *where(u32 a) { static char b[4][96]; static int k; char *s = b[k++ & 3]; int lo = 0, hi = n_sym; while (hi - lo > 1) { int m = (lo + hi) / 2; if (sym[m].addr <= a) lo = m; else hi = m; } snprintf(s, 96, "%08X %s+0x%X", a, n_sym ? sym[lo].name : "?", n_sym ? a - sym[lo].addr : 0); return s; }
// ---- memory: what each 4 KB page is. Physical memory is 512 MB; about 20 of them are the kernel's.
enum { P_NONE, P_CACHED, P_WC, P_NOCACHE }; static u8 kind[0x20000]; static u32 phys_free = (512 - 32) << 20, low_free = (512 - 32) << 20; static u32 seen_guard;
static bool gpu_owns(u32 phys, u32 n) { if (!n) n = 1; u32 a = phys >> 12, b = (phys + n - 1) >> 12; if (phys >= 0x20000000 || b >= 0x20000) return false; for (; a <= b; a++) if (!kind[a]) return false; return true; }
static void map(u32 a, u32 n, int prot) { uc_err e = uc_mem_map_ptr(uc, a, n, (u32)prot, mem + a); if (e) { printf("map %08X %X: %s\n", a, n, uc_strerror(e)); exit(3); } }
static void backtrace(void) { printf("   at %s\n   lr %s\n", where(spr(UC_PPC_REG_PC)), where(spr(UC_PPC_REG_LR))); u32 f = reg(1); for (int i = 0; i < 12; i++) { u32 a = rd(f); if (a <= f || a - f > 0x100000) break; printf("      from %s\n", where(rd(a + 4))); f = a; } }
static void problem(const char *f, ...) { va_list a; va_start(a, f); if (++problems < 60) { printf("PROBLEM %.2fs: ", now() - 100); vprintf(f, a); printf("\n"); } va_end(a); fflush(stdout); }
// ---- threads, events, files behind handles
enum { O_NONE, O_THREAD, O_EVENT, O_FILE }; typedef struct { int type, refs; int th; bool set, manual; FILE *f; char name[300]; bool wrote, gone; } Obj; static Obj ob[4096];
enum { W_RUN, W_DELAY, W_OBJ, W_CS, W_DEAD }; typedef struct { uc_context *c; int w; u32 obj; double until; u32 cs; u32 stack, stack_n, pcr, tls[64]; int o; long slices; } Th; static Th th[64]; static int n_th, cur_th = -1; static bool tls_used[64];
static bool ended; static u32 n_spring; static int exit_kind; static u32 blocked_result, jump;
static int obj_new(int type) { for (int i = 1; i < 4096; i++) if (!ob[i].type) { memset(&ob[i], 0, sizeof ob[i]); ob[i].type = type; ob[i].refs = 1; return i; } printf("out of handles\n"); exit(3); }
static u32 handle(int o) { return 0xF8000000 + (u32)o * 4; } static int unhandle(u32 h) { if (h == 0xFFFFFFFE) return th[cur_th].o; if (h < 0xF8000000 || h >= 0xF8000000 + 4096 * 4) return 0; int o = (int)(h - 0xF8000000) / 4; return ob[o].type ? o : 0; }
static void drop(int o) { if (--ob[o].refs) return; if (ob[o].f) fclose(ob[o].f); if (ob[o].gone) { char q[600]; bool find(const char *, char *, bool); if (find(ob[o].name + 6, q, false)) remove(q); } ob[o].type = O_NONE; }
static void block(int w, double until) { th[cur_th].w = w; th[cur_th].until = until; uc_emu_stop(uc); }
static int thread_new(u32 stack, u32 pc, u32 r3, u32 r4)
{
	int i = n_th++; Th *t = &th[i]; memset(t, 0, sizeof *t); stack = (stack + 0xFFF) & ~0xFFFu; if (!stack) stack = 1 << 20; if (stack < 0x4000) stack = 0x4000; t->stack_n = stack; t->stack = STACKS + (u32)i * 0x200000 + 0x10000; map(t->stack, stack, UC_PROT_READ | UC_PROT_WRITE); phys_free -= stack;
	t->pcr = PCR + (u32)i * 0x1000; t->o = obj_new(O_THREAD); ob[t->o].th = i; ob[t->o].manual = true; wr(t->pcr + 0x70, t->stack + stack); wr(t->pcr + 0x74, t->stack); wr(t->pcr + 0x100, OBJECTS + (u32)t->o * 16); mem[t->pcr + 0x10C] = (u8)(i % 6);
	uc_context *back; uc_context_alloc(uc, &back); uc_context_save(uc, back); uc_context_alloc(uc, &t->c); for (int r = 0; r < 32; r++) set(r, r >= 14 ? 0xBAD0BAD0 : 0); set(1, t->stack + stack - 0x80); wr(t->stack + stack - 0x80, 0); set(3, r3); set(4, r4); set(13, t->pcr); sspr(UC_PPC_REG_LR, RETURN); sspr(UC_PPC_REG_PC, pc); uc_context_save(uc, t->c); uc_context_restore(uc, back); uc_context_free(back); return i;
}
// ---- the graphics chip: runs the command ring and looks at every command
static u32 R[0x8000], ring_phys, ring_n, rptr, wptr, rptr_back; static long draws, resolves, packets, dwords, swaps, frames_draws; static double gpu_free_at; static u32 vs_at, vs_n, ps_at, ps_n; static u32 op_seen[128];
static u32 g(u32 phys) { return rd(PHYS + phys); }
#include "xenos.c"
static bool ucode(u32 at, u32 n, int stage)      // vertex and texture fetches of a shader against the constants set now
{
	if (!gpu_owns(at, n * 4) || !n) { problem("draw with a %s shader at %08X, %u words, that isn't in memory", stage ? "pixel" : "vertex", at, n); return false; }
	u32 cf_end = n / 3; bool ok = true;
	for (u32 k = 0; k < cf_end; k++) for (int h = 0; h < 2; h++) {
		u32 a = g(at + k * 12), b = g(at + k * 12 + 4), c = g(at + k * 12 + 8); u64 w = h ? (u64)(c) << 16 | b >> 16 : (u64)(b & 0xFFFF) << 32 | a; u32 op = (u32)(w >> 44) & 15; if (op < 1 || op > 6) continue; if (op == 0) continue; u32 addr = (u32)w & 0xFFF, cnt = (u32)(w >> 12) & 7, seq = (u32)(w >> 16) & 0xFFF; if (addr < cf_end) cf_end = addr;
		for (u32 i = 0; i < cnt; i++) {
			if (!(seq >> (i * 2) & 1)) continue; if ((addr + i) * 3 + 3 > n) { problem("shader reads its code past its end"); return false; } u32 d0 = g(at + (addr + i) * 12), o = d0 & 31;
			if (o == 0) { u32 ci = d0 >> 20 & 31, sel = d0 >> 25 & 3, f0 = R[0x4800 + ci * 6 + sel * 2], f1 = R[0x4801 + ci * 6 + sel * 2]; if ((f0 & 3) != 3) { problem("vertex shader reads vertices from slot %u.%u, which holds %08X %08X, no vertices", ci, sel, f0, f1); ok = false; } else if (!gpu_owns(f0 & ~3u, (f1 >> 2 & 0xFFFFFF) * 4)) { problem("vertices at %08X, %u bytes, aren't in the game's memory", f0 & ~3u, (f1 >> 2 & 0xFFFFFF) * 4); ok = false; } }
			else if (o == 1) { u32 ci = d0 >> 20 & 31, *f = &R[0x4800 + ci * 6]; if ((f[0] & 3) != 2) { problem("%s shader reads a texture from slot %u, which holds %08X, no texture", stage ? "pixel" : "vertex", ci, f[0]); ok = false; } else if (!gpu_owns(f[1] & 0x1FFFF000, 4096)) { problem("texture in slot %u at %08X isn't in the game's memory", ci, f[1] & 0x1FFFF000); ok = false; } }
		}
	}
	return ok;
}
static u32 n_draw = 1;
static void draw_check(u32 init, u32 base, u32 size, bool dma)
{
	draws++; frames_draws++; u32 mode = R[0x2208] & 7, n = init >> 16, split = R[0x0D00], pg = R[0x2180]; u32 vr = (pg & 0xFF) + 1, pr = (pg >> 8 & 0xFF) + 1;
	if (dma) { u32 a = base & 0x1FFFFFFF, by = n * (init >> 11 & 1 ? 4 : 2); if (!gpu_owns(a & ~3u, by)) problem("indices at %08X, %u bytes, aren't in the game's memory", a, by); (void)size; }
	if (vr > (split >> 12 & 0xFF) && !(pg & 0x80)) problem("vertex shader with %u registers, share %u", vr, split >> 12 & 0xFF); if (pr > (split >> 4 & 0xFF) && !(pg & 0x8000)) problem("pixel shader with %u registers, share %u", pr, split >> 4 & 0xFF);
	if (vs_n) ucode(vs_at, vs_n, 0); chip(init, base, dma); n_draw++;
	if (mode == 6) { resolves++; u32 d = R[0x2319] & 0x1FFFFFFF, p = R[0x231A], pitch = p & 0x3FFF, hgt = p >> 16 & 0x3FFF, fmt = R[0x231B] >> 7 & 0x3F; u32 bpp = fmt == 26 || fmt == 32 ? 8 : 4; u32 c = R[0x2318]; if ((c >> 20 & 3) != 3) { if (!pitch || !gpu_owns(d & ~0xFFFu, pitch * (hgt ? hgt : 1) * bpp)) problem("a picture is copied to %08X, %ux%u, outside the game's memory (copy control %08X)", d, pitch, hgt, c); } return; }
	if (ps_n && mode == 4) ucode(ps_at, ps_n, 1);
}
static void run(u32 phys, u32 n, int deep);
// Constants and the places of vertices and textures: a console's draw may still see what stood there before the last of two different writes, so there must be only one between draws
static u32 put_in[0x8C0]; static bool two_writes(u32 r, u32 v) { u32 i = r - 0x4000; bool two = put_in[i] == n_draw && R[r] != v; put_in[i] = n_draw; return two; }
static void put(u32 r, u32 v) { if (r >= 0x8000) { problem("command writes register %X", r); return; } if (r >= 0x4000 && r < 0x48C0 && two_writes(r, v)) problem("register %X is written twice, %08X and then %08X, before draw %u", r, R[r], v, n_draw); R[r] = v; note(r, v, 0); if (r == 0x0A31) R[r] = 0; }
static u32 one(u32 (*at)(u32), u32 left, int deep)
{
	u32 h = at(0), t = h >> 30; packets++; if (t == 2) return 1; u32 n = (h >> 16 & 0x3FFF) + 1; if (n + 1 > left) { problem("command %08X goes past the end of its buffer (%u left)", h, left); return left; }
	if (t == 0) { u32 r = h & 0x7FFF; bool same = h >> 15 & 1; if (!same && r >= 0x4000 && r < 0x4800 && (r % 16 || n % 16)) problem("shader constants from %u, %u words: not whole groups of four", (r - 0x4000) / 4, n); for (u32 i = 0; i < n; i++) put(same ? r : r + i, at(1 + i)); return n + 1; }
	if (t == 1) { put(h & 0x7FF, at(1)); put(h >> 11 & 0x7FF, at(2)); return 3; }
	u32 op = h >> 8 & 0x7F; op_seen[op]++;
	switch (op) {
	case 0x10: case 0x48: case 0x3B: case 0x46: case 0x50: case 0x51: case 0x23: case 0x5B: case 0x5A: break;
	case 0x21: { u32 r = at(1) & 0x1FFF; put(r, (R[r] & at(2)) | at(3)); break; }
	case 0x22: { u32 i = at(2); draw_check(i, n > 2 ? at(3) : 0, n > 3 ? at(4) : 0, (i >> 6 & 3) == 0); break; }
	case 0x36: draw_check(at(1), 0, 0, false); break;
	case 0x27: { u32 a = at(1), s = at(2); if (a & 1) ps_at = a & ~3u, ps_n = s & 0xFFFF; else vs_at = a & ~3u, vs_n = s & 0xFFFF; note(LOG_VS + (a & 1), a & ~3u, s & 0xFFFF); if (!gpu_owns(a & ~3u, (s & 0xFFFF) * 4)) problem("shader load from %08X", a); break; }
	case 0x2B: { if (at(1)) ps_n = 0; else vs_n = 0; note(LOG_VS + (at(1) != 0), 0, 0); break; }
	case 0x2F: { u32 a = at(1) & 0x3FFFFFFF, r = 0x4000 + (at(2) & 0x7FF), c = at(3) & 0xFFF; if (!gpu_owns(a, c * 4)) { problem("constants from %08X", a); break; } if (r % 16 || c % 16) problem("loaded constants not whole groups: %X %u", r, c); for (u32 i = 0; i < c; i++) put(r + i, g(a + i * 4)); break; }
	case 0x2D: { u32 ix = at(1), r = (ix & 0x7FF) + ((ix >> 16 & 0xFF) == 0 ? 0x4000 : (ix >> 16 & 0xFF) == 1 ? 0x4800 : (ix >> 16 & 0xFF) == 2 ? 0x4900 : (ix >> 16 & 0xFF) == 3 ? 0x4908 : 0x2000); for (u32 i = 1; i < n; i++) put(r + i - 1, at(1 + i)); break; }
	case 0x3C: { u32 m = at(1), a = at(2), v = m & 0x10 ? (gpu_owns(a & ~3u, 4) ? g(a & ~3u) : (problem("chip waits on %08X", a), at(3))) : (a < 0x8000 ? R[a] : 0); if ((m & 7) == 3 && (v & at(4)) != at(3)) problem("chip waits for ever: %08X is %08X, wanted %08X", a, v, at(3)); break; }
	case 0x3E: { u32 r = at(1), a = at(2); u64 c = (u64)(now() * 498.75e6); if (!gpu_owns(a & ~3u, 4)) { problem("register written to %08X", a); break; } wr(PHYS + (a & ~3u), r == 0x39A ? (u32)(c >> 32) : r == 0x399 ? (u32)c : R[r & 0x7FFF]); break; }
	case 0x3F: case 0x37: { if (deep > 1) problem("buffer inside a buffer inside a buffer"); u32 a = at(1), c = at(2) & 0xFFFFF; if (!gpu_owns(a, c * 4)) { problem("commands at %08X, %u words, aren't in the game's memory", a, c); break; } void run(u32, u32, int); extern u32 at_buf(u32); u32 keep_at, keep_n; extern u32 buf_at, buf_n; keep_at = buf_at; keep_n = buf_n; run(a, c, deep + 1); buf_at = keep_at; buf_n = keep_n; break; }
	case 0x58: { u32 a = at(2); if (!gpu_owns(a & ~3u, 4)) problem("fence at %08X", a); else wr(PHYS + (a & ~3u), at(3)); break; }
	default: problem("command %02X, which this test doesn't know", op);
	}
	return n + 1;
}
u32 buf_at, buf_n; u32 at_buf(u32 i) { return g(buf_at + i * 4); } static u32 at_ring(u32 i) { return g(ring_phys + ((rptr + i) % ring_n) * 4); }
static void run(u32 phys, u32 n, int deep) { while (n) { buf_at = phys; buf_n = n; u32 k = one(at_buf, n, deep); phys += k * 4; n -= k; dwords += k; } }
static void gpu(void)
{
	if (!ring_n || rptr == wptr || now() < gpu_free_at || (o_hang && draws >= o_hang)) return; long d0 = draws, s0 = swaps;
	while (rptr != wptr) { u32 left = (wptr - rptr + ring_n) % ring_n; u32 k = one(at_ring, left, 0); rptr = (rptr + k) % ring_n; } (void)s0;
	if (rptr_back) wr(PHYS + rptr_back, rptr); gpu_free_at = now() + (draws > d0 ? o_gpu_ms * 1e-3 * 0.25 : 0);
}
static bool in_vblank; static double last_vblank; static long vblanks;
static u64 mmio_read(uc_engine *u, u64 off, unsigned size, void *d)
{
	(void)u; (void)size; (void)d; u32 r = (u32)off / 4; double t = now(); switch (r) { case 0x1951: return in_vblank; case 0x194C: { double f = (t - last_vblank) * 60; f -= (double)(long)f; u32 total = o_h * 25 / 24; return ((u32)(f * total) + o_h) % total; } case 0x399: return (u32)(u64)(t * 498.75e6); case 0x39A: return (u32)((u64)(t * 498.75e6) >> 32); case 0x1928: return R[r] | 2; case 0x183B: return 0; } return r < 0x8000 ? R[r] : 0;
}
static void mmio_write(uc_engine *u, u64 off, unsigned size, u64 v, void *d) { (void)u; (void)d; u32 r = (u32)off / 4; if (size != 4) problem("%u-byte write to chip register %X", size, r); if (r == 0x1C5) { wptr = (u32)v; return; } if (r < 0x8000) R[r] = (u32)v; }
// ---- calls into the game: the display's and the sound's interrupts
static long menu_at; static u32 cb_gpu, cb_gpu_ctx, cb_snd, cb_snd_ctx; static double next_snd; static long snd_frames; static double snd_loud;
static uc_context *idle_c;
static void call(u32 fn, u32 r3, u32 r4)
{
	static uc_context *save; if (!save) uc_context_alloc(uc, &save); uc_context_save(uc, save); int was = cur_th; cur_th = 63; uc_context_restore(uc, idle_c); set(1, KDATA + 0x80000 - 0x100); wr(KDATA + 0x80000 - 0x100, 0); set(13, th[63].pcr); set(3, r3); set(4, r4); sspr(UC_PPC_REG_LR, RETURN); uc_err e; u32 pc = fn; do { called = false; e = uc_emu_start(uc, pc, RETURN, 0, 0); pc = spr(UC_PPC_REG_PC); } while (!e && !ended && pc != RETURN);
	if (e || spr(UC_PPC_REG_PC) != RETURN) { problem("interrupt routine %s stopped: %s", where(fn), uc_strerror(e)); backtrace(); ended = true; } cur_th = was; uc_context_restore(uc, save);
}
// ---- controller: "frame:buttons[:rt[:lt[:lx[:ly]]]],..." holds from that picture on, counted from the first one of the place itself
static void pad(u32 out) { memset(mem + out, 0, 16); static u32 n; wr(out, ++n); u32 b = menu_at ? 0 : o_held; int rt = 0, lt = 0, lx = 0, ly = 0; for (const char *p = o_pad; *p;) { u32 f = 0, bb = 0; int a = 0, c = 0, x = 0, y = 0; sscanf(p, "%u:%x:%d:%d:%d:%d", &f, &bb, &a, &c, &x, &y); if (menu_at && (long)f <= swaps - menu_at) b = bb, rt = a, lt = c, lx = x, ly = y; p = strchr(p, ','); if (!p) break; p++; } wr16(out + 4, (u16)b); mem[out + 6] = (u8)lt; mem[out + 7] = (u8)rt; wr16(out + 8, (u16)lx); wr16(out + 10, (u16)ly); }
// ---- files: names as the console's disk takes them, any case
bool find(const char *in, char *out, bool make)
{
	snprintf(out, 600, "%s", folder); char part[256]; while (*in) { size_t n = strcspn(in, "\\/"); if (n > 255) return false; memcpy(part, in, n); part[n] = 0; in += n; while (*in == '\\' || *in == '/') in++; if (!n) continue; if (n > 42) problem("file name over 42 letters: %s", part); if (strpbrk(part, "<>|\"*?:;+=,")) problem("file name with a sign the disk refuses: %s", part); DIR *d = opendir(out); if (!d) return false; struct dirent *e; bool got = false; while ((e = readdir(d))) if (!strcasecmp(e->d_name, part)) { got = true; break; } size_t l = strlen(out); snprintf(out + l, 600 - l, "/%s", got ? e->d_name : part); closedir(d); if (!got) return make && !*in; } return true;
}
static u32 stat_of(const char *p, u32 out) { struct stat s; if (stat(p, &s)) return 0xC0000034; memset(mem + out, 0, 56); for (int i = 0; i < 4; i++) wr64(out + (u32)i * 8, 133000000000000000ull); wr64(out + 32, ((u64)s.st_size + 0x3FFF) & ~0x3FFFull); wr64(out + 40, S_ISDIR(s.st_mode) ? 0 : (u64)s.st_size); wr(out + 48, S_ISDIR(s.st_mode) ? 0x10 : 0x80); return 0; }
static u32 path_of(u32 attr, char *p) { u32 root = rd(attr), nm = rd(attr + 4); u32 n = rd16(nm), s = rd(nm + 4); if (n > 255) n = 255; memcpy(p, mem + s, n); p[n] = 0; if (strncasecmp(p, "game:\\", 6)) return 0; if (root != 0xFFFFFFFD) problem("path %s without its root", p); return 1; }
static u32 heap_at = HEAP; static struct { u32 a, n; } region[4096]; static int n_region;
static void cs_check(u32 a, const char *w) { if (rd(a) != 0x01C5C5C5) { problem("%s on a lock at %08X that was never set up", w, a); backtrace(); wr(a, 0x01C5C5C5); wr(a + 4, 0); wr(a + 8, 0); } }
static u32 arg9(int i) { return rd(reg(1) + 0x54 + (u32)i * 8); }
static void finish(const char *w) { printf("END: %s at %.2f s, %ld frames shown\n", w, now() - 100, swaps); ended = true; if (cur_th >= 0) th[cur_th].w = W_DEAD; uc_emu_stop(uc); }
#define IS(n) (!strcmp(name, n))
static void kernel(int k)
{
	const char *name = imp[k].name; imp[k].calls++; u32 a3 = reg(3), a4 = reg(4), a5 = reg(5), a6 = reg(6), a7 = reg(7), a8 = reg(8), a9 = reg(9), a10 = reg(10); u64 r = 0; Th *t = &th[cur_th]; if (o_trace) printf("  [%d] %s(%X, %X, %X, %X)\n", cur_th, name, a3, a4, a5, a6);
	if (reg(1) & 15) { problem("stack not on 16 bytes at a call of %s", name); backtrace(); }
	if (IS("RtlEnterCriticalSection") || IS("RtlTryEnterCriticalSection")) { cs_check(a3, name); u32 me = (u32)cur_th + 1; if (!rd(a3 + 8) || rd(a3 + 8) == me) { wr(a3 + 8, me); wr(a3 + 4, rd(a3 + 4) + 1); r = 1; } else if (IS("RtlEnterCriticalSection")) { t->cs = a3; block(W_CS, 0); return; } }
	else if (IS("RtlLeaveCriticalSection")) { cs_check(a3, name); if (rd(a3 + 8) != (u32)cur_th + 1) { problem("a lock given back by a thread that doesn't hold it"); backtrace(); } else if (wr(a3 + 4, rd(a3 + 4) - 1), !rd(a3 + 4)) wr(a3 + 8, 0); }
	else if (IS("RtlInitializeCriticalSection")) { memset(mem + a3, 0, 28); wr(a3, 0x01C5C5C5); }
	else if (IS("KeTlsAlloc")) { r = 0xFFFFFFFF; for (u32 i = 0; i < 64; i++) if (!tls_used[i]) { tls_used[i] = true; r = i; break; } } else if (IS("KeTlsFree")) { tls_used[a3 & 63] = false; r = 1; }
	else if (IS("KeTlsGetValue")) { r = a3 < 64 ? t->tls[a3] : 0; } else if (IS("KeTlsSetValue")) { if (a3 < 64) t->tls[a3] = a4, r = 1; }
	else if (IS("KeQuerySystemTime")) wr64(a3, 133000000000000000ull + (u64)(now() * 1e7));
	else if (IS("KeDelayExecutionThread")) { i64 i = (i64)rd64(a5); blocked_result = 0; block(W_DELAY, now() + (i < 0 ? (double)-i * 1e-7 : 0)); return; } else if (IS("NtYieldExecution")) { tick = true; }
	else if (IS("KeSetAffinityThread")) { if (a5) wr(a5, 63); u32 o = (a3 - OBJECTS) / 16; if (o >= 4096 || ob[o].type != O_THREAD) problem("KeSetAffinityThread on %08X, no thread", a3); if (!a4 || a4 > 63) problem("thread put on hardware threads %X", a4); int h = 0; while (h < 5 && !(a4 >> h & 1)) h++; if (o < 4096 && ob[o].type == O_THREAD) mem[th[ob[o].th].pcr + 0x10C] = (u8)h; }
	else if (IS("KeSetBasePriorityThread") || IS("KeQueryBasePriorityThread")) r = 0;
	else if (IS("ExCreateThread")) { if (a4 && (a4 < 0x4000 || a4 > 0x1000000)) problem("thread with a stack of %u bytes", a4); if (n_th >= 62) { r = 0xC0000017; } else { int i = thread_new(a4, a6 ? a6 : a7, a6 ? a7 : a8, a8); ob[th[i].o].refs++; wr(a3, handle(th[i].o)); if (a5) wr(a5, (u32)i + 1); } }
	else if (IS("ExTerminateThread")) { ob[t->o].set = true; t->w = W_DEAD; uc_emu_stop(uc); return; }
	else if (IS("ExRegisterTitleTerminateNotification")) { }
	else if (IS("NtCreateEvent")) { int o = obj_new(O_EVENT); ob[o].manual = a5 == 0; ob[o].set = a6 != 0; wr(a3, handle(o)); }
	else if (IS("NtSetEvent")) { int o = unhandle(a3); if (!o || ob[o].type != O_EVENT) { problem("NtSetEvent on %08X", a3); r = 0xC0000008; } else { if (a4) wr(a4, ob[o].set); ob[o].set = true; } } else if (IS("KeSetEvent")) { u32 o = (a3 - OBJECTS) / 16; if (o >= 4096 || ob[o].type != O_EVENT) problem("KeSetEvent on %08X", a3); else ob[o].set = true; }
	else if (IS("ObReferenceObjectByHandle")) { int o = unhandle(a3); if (!o) { problem("%s on %08X", name, a3); r = 0xC0000008; } else { ob[o].refs++; wr(a5, OBJECTS + (u32)o * 16); } } else if (IS("ObDereferenceObject")) { u32 o = (a3 - OBJECTS) / 16; if (o < 4096 && ob[o].type) drop((int)o); else problem("%s on %08X", name, a3); }
	else if (IS("NtDuplicateObject")) { int o = unhandle(a3); if (!o) { problem("%s on %08X", name, a3); r = 0xC0000008; } else { ob[o].refs++; wr(a4, handle(o)); } } else if (IS("NtClose")) { int o = unhandle(a3); if (!o) { problem("NtClose on %08X", a3); backtrace(); r = 0xC0000008; } else drop(o); }
	else if (IS("NtWaitForSingleObjectEx")) { int o = unhandle(a3); if (!o || ob[o].type == O_FILE) { problem("wait on %08X", a3); r = 0xC0000008; } else { t->obj = (u32)o; i64 i = a6 ? (i64)rd64(a6) : 0; block(W_OBJ, a6 ? now() + (i < 0 ? (double)-i * 1e-7 : 0) : 1e30); return; } }
	else if (IS("NtAllocateVirtualMemory")) {
		u32 at = rd(a3), n = rd(a4); n = (n + 0xFFFF) & ~0xFFFFu; bool res = a5 & 0x2000, com = a5 & 0x1000;
		if (res) { if (at) problem("reserve at a place"); at = heap_at; heap_at += n + 0x10000; if (heap_at > STACKS) { r = 0xC0000017; heap_at -= n + 0x10000; } else { region[n_region].a = at; region[n_region++].n = n; if (n_region == 4096) { printf("regions\n"); exit(3); } } }
		if (!r && com) { if (n > phys_free) { r = 0xC0000017; printf("  memory: %u KB refused, %u KB free\n", n >> 10, phys_free >> 10); } else { phys_free -= n; if (phys_free < low_free) low_free = phys_free; map(at, n, UC_PROT_READ | UC_PROT_WRITE); memset(mem + at, 0, n); } } if (!r) { wr(a3, at); wr(a4, n); }
	}
	else if (IS("NtFreeVirtualMemory")) { u32 at = rd(a3), n = rd(a4); if (a5 & 0x8000) { for (int i = 0; i < n_region; i++) if (region[i].a == at) { uc_mem_unmap(uc, at, region[i].n); phys_free += region[i].n; madvise(mem + at, region[i].n, MADV_DONTNEED); region[i] = region[--n_region]; n = 0; break; } } else { n = (n + 0xFFFF) & ~0xFFFFu; if (n && uc_mem_unmap(uc, at, n)) problem("decommit %08X %X", at, n); phys_free += n; } }
	else if (IS("MmAllocatePhysicalMemoryEx")) {
		u32 n = (a4 + 0xFFFF) & ~0xFFFFu, pages = n >> 12, al = a8 > 0x10000 ? a8 >> 12 : 16, at = 0; if (n <= phys_free) for (u32 p = 0x20000 - pages; p > 0x1000; p -= al) { p -= p % al; bool fr = true; for (u32 i = 0; i < pages; i += 16) if (kind[p + i]) { fr = false; break; } if (fr) { at = p; break; } }
		if (!at) { printf("  memory: %u KB for the chip refused, %u KB free\n", n >> 10, phys_free >> 10); r = 0; } else { u8 kk = a5 & 0x400 ? P_WC : a5 & 0x200 ? P_NOCACHE : P_CACHED; memset(kind + at, kk, pages); phys_free -= n; if (phys_free < low_free) low_free = phys_free; r = PHYS + (at << 12); map((u32)r, n, UC_PROT_READ | UC_PROT_WRITE); memset(mem + r, 0xCD, n); static u32 sz[0x20000]; (void)sz; region[n_region].a = (u32)r; region[n_region++].n = n; if (n_region == 4096) { printf("regions\n"); exit(3); } }
	}
	else if (IS("MmFreePhysicalMemory")) { int f = 0; for (int i = 0; i < n_region; i++) if (region[i].a == a4) { uc_mem_unmap(uc, a4, region[i].n); memset(kind + ((a4 - PHYS) >> 12), 0, region[i].n >> 12); phys_free += region[i].n; madvise(mem + a4, region[i].n, MADV_DONTNEED); region[i] = region[--n_region]; f = 1; break; } if (!f) problem("%s of %08X", name, a4); }
	else if (IS("MmGetPhysicalAddress")) { if (a3 < PHYS || a3 >= PHYS + 0x20000000 || !kind[(a3 - PHYS) >> 12]) { problem("%s of %08X, no memory for the chip", name, a3); backtrace(); } r = a3 & 0x1FFFFFFF; }
	else if (IS("MmQueryStatistics")) { memset(mem + a3 + 4, 0, 100); wr(a3 + 4, 0x20000); wr(a3 + 12, phys_free >> 12); wr(a3 + 0x64, 0x1FFFF); }
	else if (IS("NtCreateFile")) {
		char p[300], q[600]; u32 disp = a10; if (!path_of(a5, p)) { r = 0xC000003A; } else { bool wantw = a4 & 0x40000000 || disp != 1; bool make = disp == 2 || disp == 3 || disp == 5; if (!find(p + 6, q, make)) r = 0xC0000034; else { struct stat s; bool there = !stat(q, &s); if (there && S_ISDIR(s.st_mode)) { int o = obj_new(O_FILE); snprintf(ob[o].name, 300, "%s", p); wr(a3, handle(o)); } else if (!there && !make) r = 0xC0000034; else { FILE *f = fopen(q, !there || disp == 5 || disp == 4 ? "wb+" : wantw ? "rb+" : "rb"); if (!f) r = 0xC0000022; else { int o = obj_new(O_FILE); ob[o].f = f; snprintf(ob[o].name, 300, "%s", p); ob[o].wrote = strstr(p, ".log") != NULL; wr(a3, handle(o)); } } } }
		if (a6) { wr(a6, (u32)r); wr(a6 + 4, r ? 0 : 1); } (void)arg9;
	}
	else if (IS("NtReadFile")) { int o = unhandle(a3); u32 got = 0; if (!o || !ob[o].f) r = 0xC0000008; else { u32 n = a9; if (a10 && rd64(a10) != ~0ull) fseeko(ob[o].f, (off_t)rd64(a10), SEEK_SET); static u8 *tmp; static u32 tn; if (n > tn) tmp = realloc(tmp, tn = n); got = (u32)fread(tmp, 1, n, ob[o].f); uc_err e = uc_mem_write(uc, a8, tmp, got); if (e) { problem("a file is read to %08X, %u bytes: %s", a8, got, uc_strerror(e)); backtrace(); } if (!got && n) r = 0xC0000011; } wr(a7, (u32)r); wr(a7 + 4, got); }
	else if (IS("NtWriteFile")) { int o = unhandle(a3); if (!o || !ob[o].f) r = 0xC0000008; else { if (a10 && rd64(a10) != ~0ull) fseeko(ob[o].f, (off_t)rd64(a10), SEEK_SET); fwrite(mem + a8, 1, a9, ob[o].f); if (ob[o].wrote) { fflush(ob[o].f); if (!quiet) printf("  log %7.2f: %.*s", now() - 100, (int)a9, mem + a8); if (*o_first && a9 > 7 && a9 < 90) { char t[100]; snprintf(t, sizeof t, "%.*s", (int)a9, mem + a8); char *c = strstr(t, "chip: "); if (c && (t[strcspn(t, "\r\n")] = 0, !strcmp(c + 6, o_first))) o_shot = pics + 1 + o_later, *o_first = 0; } } wr(a7, 0); wr(a7 + 4, a9); } }
	else if (IS("NtQueryFullAttributesFile")) { char p[300], q[600]; if (!path_of(a3, p)) r = 0xC000003A; else if (!find(p + 6, q, false)) r = 0xC0000034; else r = stat_of(q, a4); }
	else if (IS("NtQueryInformationFile")) { int o = unhandle(a3); if (!o) r = 0xC0000008; else if (a7 != 34) { problem("%s class %u", name, a7); r = 0xC0000003; } else { char q[600]; if (ob[o].f) fflush(ob[o].f); if (find(ob[o].name + 6, q, false)) r = stat_of(q, a5); wr(a4, (u32)r); wr(a4 + 4, 56); } }
	else if (IS("NtSetInformationFile")) { int o = unhandle(a3); if (a7 == 20 && o && ob[o].f) { fflush(ob[o].f); if (ftruncate(fileno(ob[o].f), (off_t)rd64(a5))) r = 0xC0000001; } else if (a7 == 13 && o) ob[o].gone = mem[a5]; else if (a7 == 10 && o) { char a[600], b[600], q[300]; u32 n = rd16(a5 + 8); if (n > 255) n = 255; memcpy(q, mem + rd(a5 + 12), n); q[n] = 0; struct stat st; if (strncasecmp(q, "game:\\", 6) || !find(ob[o].name + 6, a, false)) r = 0xC0000034; else { find(q + 6, b, true); if (!stat(b, &st) && !rd(a5)) r = 0xC0000035; else if (rename(a, b)) r = 0xC0000001; } } else if (a7 != 4) problem("%s class %u", name, a7); wr(a4, (u32)r); }
	else if (IS("NtFlushBuffersFile")) { }
	else if (IS("VdInitializeEngines")) r = 1; else if (IS("VdInitializeRingBuffer")) { ring_phys = a3; ring_n = (8u << a4) / 4; rptr = wptr = 0; if (!gpu_owns(a3, ring_n * 4)) problem("command ring at %08X", a3); } else if (IS("VdEnableRingBufferRPtrWriteBack")) { rptr_back = a3; } else if (IS("VdShutdownEngines")) ring_n = 0;
	else if (IS("VdQueryVideoMode")) { memset(mem + a3, 0, 48); wr(a3, o_w); wr(a3 + 4, o_h); wr(a3 + 8, o_inter); wr(a3 + 12, o_wide); wr(a3 + 16, o_w >= 1280); wr(a3 + 20, 0x42700000); wr(a3 + 24, 1); }
	else if (IS("VdSetGraphicsInterruptCallback")) { cb_gpu = a3; cb_gpu_ctx = a4; } else if (IS("VdCallGraphicsNotificationRoutines") || IS("VdSetSystemCommandBufferGpuIdentifierAddress")) { }
	else if (IS("VdGetSystemCommandBuffer")) { static u32 v; memset(mem + a3, 0, 0x94); v += 2; wr(a4, v); if (o_guide && swaps >= o_guide && swaps < o_guide + 30) { wr(a3, 1); wr(a3 + 4, 1); } }
	else if (IS("VdSwap")) { wr(a3, 0xC03E1000); for (u32 i = 1; i < 64; i++) wr(a3 + i * 4, 0); swaps++; if (!menu_at && frames_draws > 200) menu_at = swaps; if (swaps == 1) printf("FIRST PICTURE at %.2f s\n", now() - 100); if (swaps % 50 == 0 && !quiet) printf("  picture %ld at %.2f s, %ld draws in it, %u MB free\n", swaps, now() - 100, frames_draws, phys_free >> 20); frames_draws = 0; fflush(stdout); if (swaps >= (long)o_frames) finish("enough pictures"); if (o_crash && swaps == (long)o_crash) jump = 0x10; }
	else if (IS("XAudioRegisterRenderDriverClient")) { cb_snd = rd(a3); cb_snd_ctx = KDATA + 0x900; wr(cb_snd_ctx, rd(a3 + 4)); wr(a4, 0x41550000); next_snd = now(); } else if (IS("XAudioUnregisterRenderDriverClient")) cb_snd = 0;
	else if (IS("XAudioSubmitRenderDriverFrame")) { snd_frames++; for (u32 i = 0; i < 1536; i++) { u32 v = rd(a4 + i * 4); float f; memcpy(&f, &v, 4); if (!(f >= -1.01f && f <= 1.01f)) { problem("sound sample %g", (double)f); break; } if (f > snd_loud) snd_loud = f; } } else if (IS("XAudioGetSpeakerConfig")) wr(a3, 1);
	else if (IS("XamInputGetState")) { if (a3 == 0) pad(a5); else r = 0x48F; } else if (IS("XamInputSetState")) r = a3 ? 0x48F : 0; else if (IS("XamIsUIActive")) r = 0; else if (IS("XamGetLocaleEx")) r = 0;
	else if (IS("XamLoaderTerminateTitle")) { finish("back to the dashboard"); exit_kind = 1; return; } else if (IS("XamLoaderLaunchTitle")) { finish("another title"); return; }
	else if (IS("GetTimeZoneInformation")) memset(mem + a3, 0, 172); else if (IS("DbgPrint")) { } else if (IS("XexGetModuleHandle")) wr(a4, 0x80040000); else if (IS("XexGetProcedureAddress")) { if (a4 != 0x36D) problem("asks for ordinal %X", a4); wr(a5, SPRINGS + 0xFF0); }
	else if (!strncmp(name, "NetDll_", 7)) r = 0xFFFFFFFF; else if (IS("XGetLanguage")) r = 1;
	else { problem("%s, which this test doesn't have", name); backtrace(); finish("missing call"); return; }
	set(3, r);
}
static void *ticker(void *a) { (void)a; for (;;) { usleep(2000); tick = true; } return NULL; }
static u32 fault_fn, bad_at, bad_write;
static void on_code(uc_engine *u, u64 at, u32 n, void *d)
{
	(void)u; (void)n; (void)d; static u32 lo; if (at == SPRINGS + 0xFF0) { if (reg(3) != reg(4)) problem("fault handler not passed as both"); fault_fn = reg(3); set(3, 0); sspr(UC_PPC_REG_PC, spr(UC_PPC_REG_LR)); called = true; return; } for (int i = 0; i < n_imp; i++) { int k = (int)((lo + (u32)i) % (u32)n_imp); if (imp[k].thunk == (u32)at) { lo = (u32)k; u32 back = spr(UC_PPC_REG_LR); kernel(k); sspr(UC_PPC_REG_PC, jump ? jump : back & ~3u); jump = 0; called = true; return; } } printf("jump into %s\n", where((u32)at));
}
static void on_time(uc_engine *u, u64 at, u32 n, void *d) { (void)u; (void)n; u32 w = (u32)(uintptr_t)d; (void)at; u64 t = (u64)(now() * 49.875e6); u32 which = (w >> 16 & 31) | (w >> 6 & 0x3E0); set((int)(w >> 21 & 31), which == 269 ? t >> 32 : (u32)t); if (tick && cur_th != 63) uc_emu_stop(uc); }
static long odd;
static void on_wc(uc_engine *u, uc_mem_type ty, u64 at, int n, i64 v, void *d) { (void)u; (void)v; (void)d; if (ty == UC_MEM_READ && rptr != wptr && kind[(at - PHYS) >> 12] == P_NOCACHE) gpu(); if (n > 1 && at % (u64)n && kind[(at - PHYS) >> 12] > P_CACHED) { if (odd++ < 5) { problem("%d-byte %s at %08X, not on %d bytes, in memory without a cache: faults on a console", n, ty == UC_MEM_WRITE ? "store" : "load", (u32)at, n); backtrace(); } } }
// A float at an address that isn't its size's multiple: the console's processor faults, this one doesn't. Looks at every access, so it is slow (odd=1).
static void on_odd(uc_engine *u, uc_mem_type ty, u64 at, int n, i64 v, void *d)
{
	(void)u; (void)v; (void)d; if (n < 4 || !(at & 3)) return; u32 pc = spr(UC_PPC_REG_PC), w = rd(pc), op = w >> 26, x = w >> 1 & 1023; if ((op >= 48 && op <= 55) || (op == 31 && ((x & 0x31F) == 0x217 || x == 983))) { if (odd++ < 5) { problem("float %s at %08X: faults on a console", ty == UC_MEM_WRITE ? "store" : "load", (u32)at); backtrace(); } }
}
static bool on_bad(uc_engine *u, uc_mem_type ty, u64 at, int n, i64 v, void *d) { (void)u; (void)d; bad_at = (u32)at; bad_write = ty == UC_MEM_WRITE_UNMAPPED || ty == UC_MEM_WRITE_PROT; if (o_crash) return false; problem("%s of %d bytes at %08X (value %llX) in thread %d", ty == UC_MEM_READ_UNMAPPED ? "load" : ty == UC_MEM_WRITE_UNMAPPED ? "store" : ty == UC_MEM_FETCH_UNMAPPED ? "jump" : ty == UC_MEM_WRITE_PROT ? "store to read-only memory" : "bad access", n, (u32)at, (unsigned long long)v, cur_th); backtrace(); return false; }
static void on_intr(uc_engine *u, u32 no, void *d) { (void)u; (void)d; problem("processor exception %u", no); backtrace(); finish("exception"); }
// 32-bit addresses in 64-bit registers, floats and vectors on, addresses used as they are. Unicorn has no call for the last (the hypervisor's bit), so it goes in through a saved state.
static void processor(void) { u64 want = 1ull << 25 | 1 << 13, m = 0; sspr(UC_PPC_REG_MSR, want); uc_context *c; uc_context_alloc(uc, &c); uc_context_save(uc, c); u64 *p = (u64 *)c; for (size_t i = 0, n = malloc_usable_size(c) / 8; i < n; i++) if (p[i] == want) p[i] |= 1ull << 60; uc_context_restore(uc, c); uc_context_free(c); sspr(UC_PPC_REG_MSR, want); uc_reg_read(uc, UC_PPC_REG_MSR, &m); if (m != (want | 1ull << 60)) { printf("the processor doesn't start in the right state: %llx\n", (unsigned long long)m); exit(3); } }
static bool fault(void)
{
	if (!fault_fn) return false; u32 sp = reg(1), c = (sp - 0x400) & ~15u, r = c - 0x60, two = r - 0x20; for (int i = 0; i < 32; i++) { u64 v = 0; uc_reg_read(uc, UC_PPC_REG_0 + i, &v); wr64(c + 0x18 + (u32)i * 8, v); } wr(c + 8, spr(UC_PPC_REG_PC)); wr(c + 12, spr(UC_PPC_REG_LR)); wr(r, 0xC0000005); wr(r + 4, 0); wr(r + 8, 0); wr(r + 12, spr(UC_PPC_REG_PC)); wr(r + 16, 2); wr(r + 20, bad_write); wr(r + 24, bad_at); wr(two, r); wr(two + 4, c);
	set(1, two - 0x80); wr(two - 0x80, 0); set(3, two); sspr(UC_PPC_REG_LR, RETURN); u32 pc = fault_fn; uc_err e; do { called = false; e = uc_emu_start(uc, pc, RETURN, 0, 0); pc = spr(UC_PPC_REG_PC); if (th[cur_th].w != W_RUN) th[cur_th].w = W_RUN; } while (!e && !ended && pc != RETURN);
	if (e) { problem("the fault handler itself: %s", uc_strerror(e)); backtrace(); return false; } if (ended) return true; if (reg(3) != 0xFFFFFFFF) { problem("fault handler gave %X", reg(3)); return false; } for (int i = 0; i < 32; i++) set(i, rd64(c + 0x18 + (u32)i * 8)); sspr(UC_PPC_REG_PC, rd(c + 8)); sspr(UC_PPC_REG_LR, rd(c + 12)); return true;
}
int main(int argc, char **argv)
{
	setvbuf(stdout, NULL, _IOLBF, 0); if (argc < 5) { printf("xex_run IMAGE IMPORTS SYMBOLS FOLDER [name=value ...]\n"); return 2; } folder = argv[4];
	for (int i = 5; i < argc; i++) { char *e = strchr(argv[i], '='); if (!e) continue; *e++ = 0; const char *n = argv[i]; double v = atof(e); if (!strcmp(n, "pad")) o_pad = e; else if (!strcmp(n, "held")) o_held = (u32)strtoul(e, 0, 16);      /* buttons held while the game loads */ else if (!strcmp(n, "scale")) o_scale = v; else if (!strcmp(n, "seconds")) o_seconds = v; else if (!strcmp(n, "real")) o_real = v; else if (!strcmp(n, "frames")) o_frames = (u32)v; else if (!strcmp(n, "w")) o_w = (u32)v; else if (!strcmp(n, "h")) o_h = (u32)v; else if (!strcmp(n, "interlaced")) o_inter = (u32)v; else if (!strcmp(n, "wide")) o_wide = (u32)v; else if (!strcmp(n, "hang")) o_hang = (u32)v; else if (!strcmp(n, "guide")) o_guide = (u32)v; else if (!strcmp(n, "trace")) o_trace = (u32)v; else if (!strcmp(n, "gpu")) o_gpu_ms = v; else if (!strcmp(n, "less")) phys_free -= (u32)v << 20; else if (!strcmp(n, "crash")) o_crash = (u32)v; else if (!strcmp(n, "odd")) o_odd = (u32)v; else if (!strcmp(n, "quiet")) quiet = 1; else if (!strcmp(n, "first")) { char *k = strchr(e, '+'); if (k) *k = 0, o_later = (u32)atoi(k + 1); snprintf(o_first, sizeof o_first, "%s", e); o_shot = 1u << 30; } else if (!strcmp(n, "shot")) o_shot = (u32)v; else if (!strcmp(n, "file")) snprintf(o_shot_file, sizeof o_shot_file, "%s", e); else { printf("no setting %s\n", n); return 2; } }
	mem = mmap(NULL, 1ull << 32, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0); uc_err e = uc_open(UC_ARCH_PPC, UC_MODE_PPC64 | UC_MODE_BIG_ENDIAN, &uc); if (e) { printf("unicorn: %s\n", uc_strerror(e)); return 3; } 
	FILE *f = fopen(argv[1], "rb"); if (!f) return 3; u32 base, size, entry; { u8 h[12]; if (fread(h, 1, 12, f) != 12) return 3; base = (u32)h[0] << 24 | h[1] << 16 | h[2] << 8 | h[3]; size = (u32)h[4] << 24 | h[5] << 16 | h[6] << 8 | h[7]; entry = (u32)h[8] << 24 | h[9] << 16 | h[10] << 8 | h[11]; } if (fread(mem + base, 1, size, f) != size) return 3; fclose(f);
	FILE *s = fopen(argv[3], "r"); sym = calloc(40000, sizeof *sym); char ln[400]; while (s && fgets(ln, sizeof ln, s) && n_sym < 40000) { char ty; if (sscanf(ln, "%x %c %63s", &sym[n_sym].addr, &ty, sym[n_sym].name) == 3) n_sym++; } if (s) fclose(s);
	FILE *q = fopen(argv[2], "r"); u32 text0 = 0, text1 = 0, data0 = 0; if (!q) return 3; if (!fgets(ln, sizeof ln, q) || sscanf(ln, "%x %x %x", &text0, &text1, &data0) != 3) return 3; while (fgets(ln, sizeof ln, q)) { if (sscanf(ln, "%x %x %x %63s", &imp[n_imp].slot, &imp[n_imp].thunk, &imp[n_imp].ordinal, imp[n_imp].name) == 4) n_imp++; } fclose(q);
	map(base, text0 - base, UC_PROT_READ); map(text0, text1 - text0, UC_PROT_READ | UC_PROT_EXEC); map(data0, base + size - data0, UC_PROT_READ | UC_PROT_WRITE); map(PCR, 0x40000, 3); map(KDATA, 0x80000, 3); map(RETURN, 0x1000, 5); wr(RETURN, 0x60000000); map(OBJECTS, 0x10000, 3); map(SPRINGS, 0x1000, 5); uc_mmio_map(uc, REGS, 0x20000, mmio_read, NULL, mmio_write, NULL);
	strcpy((char *)mem + KDATA + 0x100, "\\Device\\Harddisk0\\Partition1\\Games\\Ride\\default.xex"); strcpy((char *)mem + KDATA + 0x300, "\"default.xex\""); wr(KDATA + 0x500, 0x02000000); wr(KDATA + 0x504, 0x44970000); u32 tlo = ~0u, thi = 0;
	for (int i = 0; i < n_imp; i++) { if (!imp[i].thunk) { u32 v = KDATA + 0x700 + (u32)i * 4; if (!strcmp(imp[i].name, "ExLoadedImageName")) v = KDATA + 0x100; if (!strcmp(imp[i].name, "ExLoadedCommandLine")) v = KDATA + 0x300; if (!strcmp(imp[i].name, "XboxKrnlVersion")) v = KDATA + 0x500; wr(imp[i].slot, v); continue; } wr(imp[i].thunk, 0x4E800020); wr(imp[i].thunk + 4, 0x7FE00008); if (imp[i].thunk < tlo) tlo = imp[i].thunk; if (imp[i].thunk > thi) thi = imp[i].thunk; }
	uc_hook h; uc_hook_add(uc, &h, UC_HOOK_CODE, (void *)on_code, NULL, tlo, thi + 3); wr(SPRINGS + 0xFF0, 0x4E800020); uc_hook_add(uc, &h, UC_HOOK_CODE, (void *)on_code, NULL, SPRINGS + 0xFF0, SPRINGS + 0xFF3); if (o_odd) uc_hook_add(uc, &h, UC_HOOK_MEM_WRITE | UC_HOOK_MEM_READ, (void *)on_odd, NULL, 1, 0); uc_hook_add(uc, &h, UC_HOOK_MEM_INVALID, (void *)on_bad, NULL, 1, 0); uc_hook_add(uc, &h, UC_HOOK_INTR, (void *)on_intr, NULL, 1, 0); uc_hook_add(uc, &h, UC_HOOK_MEM_WRITE | UC_HOOK_MEM_READ, (void *)on_wc, NULL, PHYS, PHYS + 0x1FFFFFFFull);
	for (u32 a = text0; a < text1; a += 4) { u32 w = rd(a); u32 no = (w >> 16 & 31) | (w >> 6 & 0x3E0); if ((w & 0xFC0007FF) == 0x7C0002E6 || ((w & 0xFC0007FF) == 0x7C0002A6 && (no == 268 || no == 269))) {      // mftb, in both of its forms
		 u32 j = SPRINGS + n_spring++ * 8; wr(a, 0x48000000 | ((j - a) & 0x3FFFFFC)); wr(j, 0x60000000); wr(j + 4, 0x48000000 | ((a + 4 - (j + 4)) & 0x3FFFFFC)); uc_hook_add(uc, &h, UC_HOOK_CODE, (void *)on_time, (void *)(uintptr_t)w, j, j); } }
	R[0x1961] = o_sd_view ? 640u << 16 | 480 : o_w << 16 | o_h; R[0x0D00] = 0x40400; R[0x1844] = 0x1F000000; R[0x1848] = 640; R[0x2307] = 0xFF000; R[0x2308] = 0xFF100;
	processor(); set(1, 0); uc_context_alloc(uc, &idle_c); th[63].pcr = PCR + 63 * 0x1000; wr(th[63].pcr + 0x100, OBJECTS); wr(th[63].pcr + 0x70, KDATA + 0x80000); uc_context_save(uc, idle_c); t0 = host(); (void)seen_guard; (void)o_mem;
	pthread_t pt; pthread_create(&pt, NULL, ticker, NULL); thread_new(1 << 20, entry, 0, 0); phys_free -= size; printf("start at %s, %u imports, %u MB free\n", where(entry), n_imp, phys_free >> 20); last_vblank = next_snd = now(); int last = -1; double next_v = now() + 1 / 60.0;
	while (!ended) {
		if (o_shot && pics >= o_shot) { finish("picture drawn"); break; }
		if (host() - t0 > o_real && menu_at && swaps > menu_at + 60) { finish("enough time"); break; }
		if (now() - 100 > o_seconds || host() - t0 > o_real + 20) { printf("END: time is up, %ld frames shown\n", swaps); for (int i = 0; i < n_th; i++) if (th[i].w != W_DEAD) { uc_context_restore(uc, th[i].c); printf("  thread %d, state %d:\n", i, th[i].w); backtrace(); } exit_kind = 2; break; }
		gpu(); double t = now(); if (t >= next_v) { last_vblank = t; next_v += 1 / 60.0; if (next_v < t) next_v = t + 1 / 60.0; vblanks++; if (cb_gpu) { in_vblank = true; call(cb_gpu, 0, cb_gpu_ctx); in_vblank = false; } } while (cb_snd && now() >= next_snd && !ended) { next_snd += 256.0 / 48000; if (now() - next_snd > 0.1) next_snd = now(); call(cb_snd, cb_snd_ctx, 0); } if (ended) break;
		int pick = -1; double soon = next_v; if (cb_snd && next_snd < soon) soon = next_snd; if (rptr != wptr && gpu_free_at < soon) soon = gpu_free_at;
		for (int k = 1; k <= n_th && pick < 0; k++) { int i = (last + k) % n_th; Th *q2 = &th[i]; bool ok = false; u32 res = 0; t = now();
			switch (q2->w) { case W_RUN: ok = true; break; case W_DELAY: if (t >= q2->until) ok = true; else if (q2->until < soon) soon = q2->until; break; case W_CS: if (!rd(q2->cs + 8)) { ok = true; wr(q2->cs + 8, (u32)i + 1); wr(q2->cs + 4, 1); } break; case W_OBJ: if (ob[q2->obj].set) { ok = true; if (!ob[q2->obj].manual) ob[q2->obj].set = false; } else if (t >= q2->until) { ok = true; res = 0x102; } else if (q2->until < soon) soon = q2->until; break; default: break; }
			if (!ok) continue; pick = i; if (q2->w != W_RUN) { uc_context_restore(uc, q2->c); u64 r = res; set(3, r); uc_context_save(uc, q2->c); q2->w = W_RUN; } }
		if (pick < 0) { t = now(); if (soon > t) skew += soon - t; continue; }
		last = cur_th = pick; Th *t2 = &th[pick]; t2->slices++; uc_context_restore(uc, t2->c); tick = false; do { called = false; e = uc_emu_start(uc, spr(UC_PPC_REG_PC), RETURN, 0, 0); } while (!e && called && !tick && !ended && t2->w == W_RUN); if (e && fault()) { e = 0; if (ended) break; } uc_context_save(uc, t2->c); if (e) { problem("thread %d stopped: %s", pick, uc_strerror(e)); backtrace(); printf("END: fault, %ld frames shown\n", swaps); exit_kind = 3; break; } cur_th = -1;
	}
	printf("%d problems; %ld pictures, %ld draws, %ld copies out of the chip, %ld commands; sound %ld pieces, loudest %.2f; least memory free %u MB; %d threads; %.1f s here\n", problems, swaps, draws, resolves, packets, snd_frames, snd_loud, low_free >> 20, n_th, host() - t0); return problems || exit_kind > 1 ? 1 : 0;
}
