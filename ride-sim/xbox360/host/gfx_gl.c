// The PC test build's drawing: OpenGL 4.5 without a window, on the software renderer. It exists to look at pictures the console version would make.
#define SHADER_TABLE
#define GL_GLEXT_PROTOTYPES
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GL/gl.h>
#include <GL/glcorearb.h>
#include <stdio.h>
#include "../src/gfx.h"
gfx_stats gfx_st;
typedef struct { GLuint id; int fmt, w, h, levels, flags; } T; static T tx[600]; static int n_tx = 1;
static GLuint arena, prog[S_COUNT], vao[S_COUNT], fbo, fbc[16], fbd[16]; static int fbw[16], fbh[16], n_fb, cur_fb, cur = -1; static u8 *base; static u32 used = 256; enum { ARENA = 512 << 20, RING = 8 << 20 };
static u32 ring0, ring_at, frame = 1; static tex bound[32]; static float VC[VS_ALL][4], PC[PS_ALL][4]; static bool dirtyv = true, dirtyp = true; static u32 st_addr[2]; static const layout *lay;
static void GLAPIENTRY dbg(GLenum s, GLenum t, GLuint id, GLenum sev, GLsizei n, const GLchar *m, const void *u) { (void)s; (void)id; (void)n; (void)u; if (t == GL_DEBUG_TYPE_ERROR || sev == GL_DEBUG_SEVERITY_HIGH) die("GL: %s", m); }
static char *slurp(const char *p) { FILE *f = fopen(p, "rb"); if (!f) die("no %s", p); fseek(f, 0, SEEK_END); long n = ftell(f); rewind(f); char *b = calloc(1, (size_t)n + 1); if (fread(b, 1, (size_t)n, f) != (size_t)n) die("read"); fclose(f); return b; }
static GLuint stage(GLenum k, const char *n, const char *e) { char p[512]; snprintf(p, sizeof p, "%s/gl/%s.%s", getenv("SHADER_DIR"), n, e); char *s = slurp(p); GLuint o = glCreateShader(k); const char *c = s; glShaderSource(o, 1, &c, 0); glCompileShader(o); int ok; glGetShaderiv(o, GL_COMPILE_STATUS, &ok); if (!ok) { char l[4000]; glGetShaderInfoLog(o, 4000, 0, l); die("%s\n%s", p, l); } free(s); return o; }
void gfx_open(void)
{
	PFNEGLGETPLATFORMDISPLAYEXTPROC gd = (void *)eglGetProcAddress("eglGetPlatformDisplayEXT"); EGLDisplay d = gd(EGL_PLATFORM_SURFACELESS_MESA, EGL_DEFAULT_DISPLAY, 0); if (!eglInitialize(d, 0, 0)) die("no EGL"); eglBindAPI(EGL_OPENGL_API);
	const EGLint a[] = { EGL_CONTEXT_MAJOR_VERSION, 4, EGL_CONTEXT_MINOR_VERSION, 5, EGL_CONTEXT_OPENGL_PROFILE_MASK, EGL_CONTEXT_OPENGL_CORE_PROFILE_BIT, EGL_NONE }; EGLConfig cf; EGLint nc; const EGLint ca[] = { EGL_SURFACE_TYPE, 0, EGL_RENDERABLE_TYPE, EGL_OPENGL_BIT, EGL_NONE }; eglChooseConfig(d, ca, &cf, 1, &nc);
	EGLContext c = eglCreateContext(d, cf, 0, a); if (!c || !eglMakeCurrent(d, 0, 0, c)) die("no GL context"); log_line("GL %s", glGetString(GL_RENDERER)); glEnable(GL_DEBUG_OUTPUT); glEnable(GL_DEBUG_OUTPUT_SYNCHRONOUS); glDebugMessageCallback(dbg, 0);
	const GLbitfield fl = GL_MAP_WRITE_BIT | GL_MAP_READ_BIT | GL_MAP_PERSISTENT_BIT | GL_MAP_COHERENT_BIT; glCreateBuffers(1, &arena); glNamedBufferStorage(arena, ARENA, 0, fl); base = glMapNamedBufferRange(arena, 0, ARENA, fl);
	glClipControl(GL_UPPER_LEFT, GL_ZERO_TO_ONE); glFrontFace(GL_CW); glCreateFramebuffers(1, &fbo); glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, 0); ring0 = gpu_addr(gpu_alloc(RING * 4)); 
	static const struct { GLenum t; int n; bool norm; } F[] = { { GL_FLOAT, 1, 0 }, { GL_FLOAT, 2, 0 }, { GL_FLOAT, 3, 0 }, { GL_FLOAT, 4, 0 }, { GL_UNSIGNED_BYTE, 4, 1 }, { GL_BYTE, 4, 1 }, { GL_UNSIGNED_BYTE, 4, 0 }, { GL_UNSIGNED_SHORT, 2, 1 }, { GL_SHORT, 2, 1 }, { GL_SHORT, 2, 0 }, { GL_UNSIGNED_SHORT, 4, 1 }, { GL_SHORT, 4, 1 } };
	for (int i = 0; i < S_COUNT; i++) {
		prog[i] = glCreateProgram(); glAttachShader(prog[i], stage(GL_VERTEX_SHADER, shader_rows[i].vs, "vert")); glAttachShader(prog[i], stage(GL_FRAGMENT_SHADER, shader_rows[i].ps, "frag")); glLinkProgram(prog[i]); int ok; glGetProgramiv(prog[i], GL_LINK_STATUS, &ok); if (!ok) { char l[4000]; glGetProgramInfoLog(prog[i], 4000, 0, l); die("%s: %s", shader_rows[i].name, l); }
		const layout *l = layout_of(shader_rows[i].vs, i); glCreateVertexArrays(1, &vao[i]); glVertexArrayElementBuffer(vao[i], arena);
		for (int k = 0; k < l->n; k++) { vin v = l->v[k]; glEnableVertexArrayAttrib(vao[i], v.loc); glVertexArrayAttribFormat(vao[i], v.loc, F[v.fmt].n, F[v.fmt].t, F[v.fmt].norm, v.off); glVertexArrayAttribBinding(vao[i], v.loc, v.stream); if (per_instance(l, k)) glVertexArrayBindingDivisor(vao[i], v.stream, 1); }
	}
}
int tex_bytes(int f, int w, int h) { int b = ((w + 3) / 4) * ((h + 3) / 4); return f == FMT_DXT1 || f == FMT_DXT5A ? b * 8 : f == FMT_DXT5 ? b * 16 : f == FMT_R8 ? w * h : f == FMT_R16 ? w * h * 2 : w * h * 4; }
static const GLenum IF[] = { GL_COMPRESSED_RGB_S3TC_DXT1_EXT, GL_COMPRESSED_RGBA_S3TC_DXT5_EXT, GL_R8, GL_RGBA8, GL_COMPRESSED_RED_RGTC1, GL_R16, GL_RGBA8, GL_DEPTH_COMPONENT24 };
tex tex_new(int f, int w, int h, int lv, int fl, float bias)
{
	T *t = &tx[n_tx]; *t = (T){ 0, f, w, h, lv, fl }; glCreateTextures(GL_TEXTURE_2D, 1, &t->id); glTextureStorage2D(t->id, lv, IF[f], w, h); GLenum wr = fl & TX_CLAMP ? GL_CLAMP_TO_EDGE : GL_REPEAT; glTextureParameteri(t->id, GL_TEXTURE_WRAP_S, wr); glTextureParameteri(t->id, GL_TEXTURE_WRAP_T, wr);
	glTextureParameteri(t->id, GL_TEXTURE_MAG_FILTER, fl & TX_POINT ? GL_NEAREST : GL_LINEAR); glTextureParameteri(t->id, GL_TEXTURE_MIN_FILTER, fl & TX_POINT ? GL_NEAREST : lv > 1 ? fl & TX_POINTMIP ? GL_LINEAR_MIPMAP_NEAREST : GL_LINEAR_MIPMAP_LINEAR : GL_LINEAR); glTextureParameterf(t->id, GL_TEXTURE_LOD_BIAS, bias);
	if (fl & TX_ANISO) glTextureParameterf(t->id, 0x84FE, 2); return n_tx++;
}
tex tex_share(tex m, int w, int h) { return tex_new(tx[m].fmt, w, h, 1, tx[m].flags, 0); }
void tex_put(tex i, int lv, int row, int rows, const void *d)
{
	T *t = &tx[i]; int w = maxi(1, t->w >> lv); glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
	if (t->fmt == FMT_R8) glTextureSubImage2D(t->id, lv, 0, row, w, rows, GL_RED, GL_UNSIGNED_BYTE, d); else if (t->fmt == FMT_R16) glTextureSubImage2D(t->id, lv, 0, row, w, rows, GL_RED, GL_UNSIGNED_SHORT, d); else if (t->fmt == FMT_RGBA8 || t->fmt == FMT_COLOR) glTextureSubImage2D(t->id, lv, 0, row, w, rows, GL_RGBA, GL_UNSIGNED_BYTE, d); else glCompressedTextureSubImage2D(t->id, lv, 0, row, w, rows, IF[t->fmt], tex_bytes(t->fmt, w, rows), d);
}
void tex_wrote(tex t) { (void)t; }
void *gpu_alloc(u32 n) { used = (used + 255) & ~255u; if (used + n > ARENA) die("out of graphics memory"); void *p = base + used; used += n; return p; }
u32 gpu_addr(const void *p) { return (u32)((const u8 *)p - base); }
void gpu_copy(void *to, const void *from, u32 n) { memcpy(to, from, n); }
void gpu_wrote(const void *p, u32 n) { (void)p; (void)n; }
u32 dyn_put(const void *d, u32 n) { u32 m = (n + 255) & ~255u; if (ring_at + m > RING) return 0; u32 a = ring0 + (frame & 3) * RING + ring_at; memcpy(base + a, d, n); ring_at += m; return a; }
u32 gfx_frame(void) { return frame; } u32 gfx_done(void) { return frame - 1; }
void gfx_use(int s) { cur = s; lay = layout_of(shader_rows[s].vs, s); glUseProgram(prog[s]); glBindVertexArray(vao[s]); }
void gfx_bind(int b, tex t) { bound[b] = t; }
void gfx_vs(int f, const void *v, int n) { if (f + n > VS_ALL) die("vs constants"); memcpy(VC[f], v, (size_t)n * 16); dirtyv = true; }
void gfx_ps(int f, const void *v, int n) { if (f + n > PS_ALL) die("ps constants"); memcpy(PC[f], v, (size_t)n * 16); dirtyp = true; }
void gfx_stream(int s, u32 a, u32 n) { (void)n; st_addr[s] = a; }
void gfx_state(int b)
{
	(b & ST_ZTEST ? glEnable : glDisable)(GL_DEPTH_TEST); if (b & ST_ZWRITE && !(b & ST_ZTEST)) { glEnable(GL_DEPTH_TEST); glDepthFunc(GL_ALWAYS); } else glDepthFunc(GL_LEQUAL); glDepthMask(!!(b & ST_ZWRITE)); (b & (ST_CULL | ST_CULLFRONT) ? glEnable : glDisable)(GL_CULL_FACE); glCullFace(b & ST_CULLFRONT ? GL_FRONT : GL_BACK);
	bool bl = b & (ST_ALPHA | ST_ADD); (bl ? glEnable : glDisable)(GL_BLEND); if (b & ST_ADD) glBlendFunc(GL_ONE, GL_ONE); else glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA); bool c = !(b & ST_NOCOLOR); glColorMask(c, c, c, c && !bl); (b & ST_BIAS ? glEnable : glDisable)(GL_POLYGON_OFFSET_FILL); glPolygonOffset(2.0f, 64.0f);
}
static void ready(void)
{
	const ShaderRow *r = &shader_rows[cur]; for (int i = 0; i < r->vn; i++) { if (!bound[r->vb[i]]) die("%s has no texture %d", r->name, r->vb[i]); glBindTextureUnit(r->vb[i], tx[bound[r->vb[i]]].id); }
	for (int i = 0; i < r->pn; i++) { if (!bound[r->pb[i]]) die("%s has no texture %d", r->name, r->pb[i]); glBindTextureUnit(r->pb[i], tx[bound[r->pb[i]]].id); }
	static u32 va, pa; if (dirtyv) { va = dyn_put(VC, sizeof VC); dirtyv = false; if (!va) die("ring"); } if (dirtyp) { pa = dyn_put(PC, sizeof PC); dirtyp = false; if (!pa) die("ring"); }
	glBindBufferRange(GL_UNIFORM_BUFFER, 20, arena, va, sizeof VC); glBindBufferRange(GL_UNIFORM_BUFFER, 21, arena, pa, sizeof PC); for (int i = 0; i < 2; i++) if (lay->stride[i]) glBindVertexBuffer((GLuint)i, arena, st_addr[i], lay->stride[i]); gfx_st.draws++;
}
// COST=1: how many pixels each shader really fills, for tools/cost.py
static GLuint qs[6000]; static short qsh[6000]; static int nq, costing = -1; static u32 q_tris[S_COUNT], q_draws[S_COUNT], q_t;
static void q_on(void) { if (costing < 0) costing = getenv("COST") != NULL; if (!costing || nq >= 6000) return; if (!qs[0]) glCreateQueries(GL_SAMPLES_PASSED, 6000, qs); q_t = gfx_st.tris; glBeginQuery(GL_SAMPLES_PASSED, qs[nq]); }
static void q_off(void) { if (!costing || nq >= 6000) return; glEndQuery(GL_SAMPLES_PASSED); q_tris[cur] += gfx_st.tris - q_t; q_draws[cur]++; qsh[nq++] = (short)cur; }
void host_cost(const char *file) { if (costing != 1) return; double px[S_COUNT] = { 0 }; for (int i = 0; i < nq; i++) { GLuint64 v; glGetQueryObjectui64v(qs[i], GL_QUERY_RESULT, &v); px[qsh[i]] += (double)v; } FILE *f = fopen(file, "w"); for (int i = 0; i < S_COUNT; i++) if (q_draws[i]) fprintf(f, "%s %s %s %u %u %.0f\n", shader_rows[i].name, shader_rows[i].vs, shader_rows[i].ps, q_draws[i], q_tris[i], px[i]); fclose(f); }
static bool q_keep; static void q_new(void) { nq = 0; memset(q_tris, 0, sizeof q_tris); memset(q_draws, 0, sizeof q_draws); }
void gfx_draw(int n) { ready(); q_on(); glDrawArrays(GL_TRIANGLES, 0, n); gfx_st.tris += (u32)n / 3; q_off(); }
void gfx_draw_idx(u32 a, int n) { ready(); q_on(); glDrawElements(GL_TRIANGLES, n, GL_UNSIGNED_SHORT, (void *)(uintptr_t)a); gfx_st.tris += (u32)n / 3; q_off(); }
void gfx_draw_inst(int v, int f, int n) { ready(); q_on(); glDrawArraysInstancedBaseInstance(GL_TRIANGLES, 0, v, n, (GLuint)f); gfx_st.tris += (u32)(v / 3 * n); q_off(); }
void gfx_repeat(rep *r, const u16 *i, int n, int c) { void *p = gpu_alloc((u32)n * 2 + 2); memcpy(p, i, (size_t)n * 2); *r = (rep){ gpu_addr(p), n, 0, c, false }; }
void gfx_draw_rep(const rep *r, int f, int n) { ready(); q_on(); glDrawElementsInstancedBaseInstance(GL_TRIANGLES, r->n, GL_UNSIGNED_SHORT, (void *)(uintptr_t)r->addr, n, (GLuint)f); gfx_st.tris += (u32)(r->n / 3 * n); q_off(); }
static bool scissor_;
void gfx_scissor(int x, int y, int w, int h) { glEnable(GL_SCISSOR_TEST); glScissor(x, y, w, h); scissor_ = true; }
void gfx_begin(int w, int h, tex scratch)
{
	if (scissor_) { glDisable(GL_SCISSOR_TEST); scissor_ = false; } if (q_keep) { q_keep = false; q_new(); }
	(void)scratch; int i = 0; while (i < n_fb && (fbw[i] != w || fbh[i] != h)) i++; if (i == n_fb) { if (n_fb == 16) die("targets"); n_fb++; fbw[i] = w; fbh[i] = h; glCreateTextures(GL_TEXTURE_2D, 1, &fbc[i]); glTextureStorage2D(fbc[i], 1, GL_RGBA8, w, h); glCreateTextures(GL_TEXTURE_2D, 1, &fbd[i]); glTextureStorage2D(fbd[i], 1, GL_DEPTH_COMPONENT24, w, h); }
	cur_fb = i; glNamedFramebufferTexture(fbo, GL_COLOR_ATTACHMENT0, fbc[i], 0); glNamedFramebufferTexture(fbo, GL_DEPTH_ATTACHMENT, fbd[i], 0); glBindFramebuffer(GL_FRAMEBUFFER, fbo); glViewport(0, 0, w, h); glColorMask(1, 1, 1, 1); glDepthMask(1); float z = 1, c[4] = { 0, 0, 0, 1 }; glClearBufferfv(GL_COLOR, 0, c); glClearBufferfv(GL_DEPTH, 0, &z);
}
void gfx_resolve(tex c, tex d) { int w = fbw[cur_fb], h = fbh[cur_fb]; if (c) glCopyImageSubData(fbc[cur_fb], GL_TEXTURE_2D, 0, 0, 0, 0, tx[c].id, GL_TEXTURE_2D, 0, 0, 0, 0, w, h, 1); if (d) glCopyImageSubData(fbd[cur_fb], GL_TEXTURE_2D, 0, 0, 0, 0, tx[d].id, GL_TEXTURE_2D, 0, 0, 0, 0, w, h, 1); }
void gfx_present(int iv) { (void)iv; glFinish(); q_keep = true; frame++; ring_at = 0; dirtyv = dirtyp = true; }
float gfx_gpu_ms(void) { static float v = -1; if (v < 0) v = getenv("GPU_MS") ? (float)atof(getenv("GPU_MS")) : 0; return v; }      // GPU_MS=40 plays a chip that is too slow
bool gfx_shot(const char *file) { static u8 px[SCREEN_W * SCREEN_H * 4]; glPixelStorei(GL_PACK_ALIGNMENT, 1); glGetTextureImage(fbc[cur_fb], 0, GL_RGBA, GL_UNSIGNED_BYTE, sizeof px, px); FILE *f = fopen(file, "wb"); if (!f) return false; fprintf(f, "P6 %d %d 255\n", fbw[cur_fb], fbh[cur_fb]); for (int i = 0; i < fbw[cur_fb] * fbh[cur_fb]; i++) fwrite(px + i * 4, 1, 3, f); fclose(f); return true; }
