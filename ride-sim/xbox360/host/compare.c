// Draws a picture xex_run.c saved (shot=, .frame) twice: with the compiled shaders on the software chip, and with the same shaders' source in OpenGL. Whatever differs is
// a fault of the shader compiler, of the tables between the two, or of xenos.c. The picture's own data feeds both: constants, vertices, textures, order.
//   compare FRAME NAMES SHADER_DIR OUT       NAMES from frame_names.py; prints the shaders that differ, worst first
#define REPLAY
#define COMPARE
#include "xenos.c"
#define GL_GLEXT_PROTOTYPES
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GL/gl.h>
#include <GL/glcorearb.h>
enum { VF_F1, VF_F2, VF_F3, VF_F4, VF_UB4N, VF_B4N, VF_UB4, VF_US2N, VF_S2N, VF_S2, VF_US4N, VF_S4N };
typedef struct { u8 loc, fmt, stream, off; } vin; typedef struct { const char *vs; u8 stride[2]; bool inst; int n; vin v[8]; } layout;
#include LAYOUTS
static void stop(const char *f, ...) { va_list a; va_start(a, f); vprintf(f, a); putchar('\n'); va_end(a); exit(2); }
static void GLAPIENTRY dbg(GLenum s, GLenum t, GLuint id, GLenum sev, GLsizei n, const GLchar *m, const void *u) { (void)s; (void)id; (void)n; (void)u; if (t == GL_DEBUG_TYPE_ERROR || sev == GL_DEBUG_SEVERITY_HIGH) stop("GL: %s", m); }
typedef struct { u32 at; char name[40]; GLuint id; int bind[28], n; } Stage; static Stage st[2][200]; static int nst[2]; static struct { u32 vs, ps; GLuint p, vao; const layout *l; Stage *a, *b; int each; } pr[400]; static int npr;
static const char *dir; static GLuint fbo, ctex, dtex, vb[3], ubo[2]; static struct { u32 key[6]; GLuint id; bool made; } gt[1000]; static int ngt; static char used[4000][40];
static Stage *find(int k, u32 at)
{
	for (int i = 0; i < nst[k]; i++) if (st[k][i].at == at) { Stage *s = &st[k][i]; if (s->id) return s; char p[600]; snprintf(p, sizeof p, "%s/gl/%s.%s", dir, s->name, k ? "frag" : "vert"); FILE *f = fopen(p, "rb"); if (!f) stop("no %s", p); static char t[200000], o[200000]; t[fread(t, 1, sizeof t - 1, f)] = 0; fclose(f);
		char *v = strstr(t, "#define gl_VertexIndex gl_VertexID"); if (v) { *v = 0; snprintf(o, sizeof o, "%s%s#define gl_VertexIndex int(a_vi)%s", t, k ? "" : "layout(location = 15) in float a_vi;\n", v + 34); } else strcpy(o, t);
		s->id = glCreateShader(k ? GL_FRAGMENT_SHADER : GL_VERTEX_SHADER); const char *c = o; glShaderSource(s->id, 1, &c, 0); glCompileShader(s->id); int ok; glGetShaderiv(s->id, GL_COMPILE_STATUS, &ok); if (!ok) { char l[4000]; glGetShaderInfoLog(s->id, 4000, 0, l); stop("%s\n%s", p, l); }
		bool has[32] = { 0 }; for (char *q = o; (q = strstr(q, "layout(binding = ")); q++) { int b; char w[40]; if (sscanf(q, "layout(binding = %d) uniform %30s", &b, w) == 2 && !strcmp(w, "sampler2D")) has[b] = true; } for (int b = 0; b < 32; b++) if (has[b]) s->bind[s->n++] = b; return s; }
	stop("no name for the shader at %08X", at); return NULL;
}
static int pair(u32 vs, u32 ps)
{
	for (int i = 0; i < npr; i++) if (pr[i].vs == vs && pr[i].ps == ps) return i; int i = npr++; pr[i].vs = vs; pr[i].ps = ps; pr[i].a = find(0, vs); pr[i].b = find(1, ps); GLuint p = pr[i].p = glCreateProgram(); glAttachShader(p, pr[i].a->id); glAttachShader(p, pr[i].b->id); glLinkProgram(p); int ok; glGetProgramiv(p, GL_LINK_STATUS, &ok); if (!ok) { char l[4000]; glGetProgramInfoLog(p, 4000, 0, l); stop("%s", l); }
	static const struct { GLenum t; int n; bool norm; } F[] = { { GL_FLOAT, 1, 0 }, { GL_FLOAT, 2, 0 }, { GL_FLOAT, 3, 0 }, { GL_FLOAT, 4, 0 }, { GL_UNSIGNED_BYTE, 4, 1 }, { GL_BYTE, 4, 1 }, { GL_UNSIGNED_BYTE, 4, 0 }, { GL_UNSIGNED_SHORT, 2, 1 }, { GL_SHORT, 2, 1 }, { GL_SHORT, 2, 0 }, { GL_UNSIGNED_SHORT, 4, 1 }, { GL_SHORT, 4, 1 } };
	const layout *l = NULL; for (int k = 0; k < (int)(sizeof layouts / sizeof *layouts) && !l; k++) if (!strncmp(pr[i].a->name, layouts[k].vs, strlen(layouts[k].vs))) l = &layouts[k]; if (!l) stop("no layout for %s", pr[i].a->name); pr[i].l = l; pr[i].each = l->inst && !l->stride[1] ? !strcmp(l->vs, "wire") ? 84 : 6 : 0;
	GLuint a; glCreateVertexArrays(1, &a); pr[i].vao = a; for (int k = 0; k < l->n; k++) { vin v = l->v[k]; glEnableVertexArrayAttrib(a, v.loc); glVertexArrayAttribFormat(a, v.loc, F[v.fmt].n, F[v.fmt].t, F[v.fmt].norm, v.off); glVertexArrayAttribBinding(a, v.loc, v.stream); }
	glEnableVertexArrayAttrib(a, 15); glVertexArrayAttribFormat(a, 15, 1, GL_FLOAT, 0, 0); glVertexArrayAttribBinding(a, 15, 2); return i;
}
static GLuint gtex(int slot)
{
	const u32 *f = &R[0x4800 + slot * 6]; if ((f[0] & 3) != 2) stop("slot %d of %s has no texture", slot, used[owner_now]); u32 base = f[1] & 0x1FFFF000; int i; for (i = ngt - 1; i >= 0; i--) if (gt[i].key[1] == base && (gt[i].made || (gt[i].key[2] == f[2] && gt[i].key[0] == (f[1] & 63)))) break;
	Tx *t = texture(f); if (i < 0) {
		i = ngt++; gt[i].key[0] = f[1] & 63; gt[i].key[1] = base; gt[i].key[2] = f[2]; glCreateTextures(GL_TEXTURE_2D, 1, &gt[i].id); int lv = (int)(f[4] >> 6 & 15) + 1; bool one = t->fmt == 24 || t->fmt == 22; glTextureStorage2D(gt[i].id, lv, one ? GL_R32F : GL_RGBA8, t->w, t->h);
		for (int l = 0; l < lv; l++) { level(t, l); int w = t->w >> l, h = t->h >> l; if (w < 1) w = 1; if (h < 1) h = 1; if (one) { glTextureSubImage2D(gt[i].id, l, 0, 0, w, h, GL_RED, GL_FLOAT, t->one[l]); continue; } u32 *p = malloc((size_t)w * (size_t)h * 4), sw = f[3] >> 1 & 0xFFF; for (int k = 0; k < w * h; k++) { u32 v = t->px[l][k], o = 0; for (int c = 0; c < 4; c++) { u32 z = sw >> (3 * c) & 7; o |= (z < 4 ? v >> (8 * z) & 255 : z == 5 ? 255 : 0) << (8 * c); } p[k] = o; } glTextureSubImage2D(gt[i].id, l, 0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, p); free(p); } }
	GLuint id = gt[i].id; static const GLenum W[8] = { GL_REPEAT, GL_MIRRORED_REPEAT, GL_CLAMP_TO_EDGE, GL_CLAMP_TO_EDGE, GL_CLAMP_TO_EDGE, GL_CLAMP_TO_EDGE, GL_CLAMP_TO_EDGE, GL_CLAMP_TO_EDGE }; bool ml = f[3] >> 21 & 1; u32 mp = f[3] >> 23 & 3, hi = f[4] >> 6 & 15; glTextureParameteri(id, GL_TEXTURE_WRAP_S, W[f[0] >> 10 & 7]); glTextureParameteri(id, GL_TEXTURE_WRAP_T, W[f[0] >> 13 & 7]); glTextureParameteri(id, GL_TEXTURE_MAG_FILTER, f[3] >> 19 & 1 ? GL_LINEAR : GL_NEAREST);
	glTextureParameteri(id, GL_TEXTURE_MIN_FILTER, mp == 2 || !hi ? ml ? GL_LINEAR : GL_NEAREST : mp ? ml ? GL_LINEAR_MIPMAP_LINEAR : GL_NEAREST_MIPMAP_LINEAR : ml ? GL_LINEAR_MIPMAP_NEAREST : GL_NEAREST_MIPMAP_NEAREST); glTextureParameterf(id, GL_TEXTURE_LOD_BIAS, (float)sb_(f[4], 12, 10) / 32); u32 an = f[3] >> 25 & 7; glTextureParameterf(id, 0x84FE, an ? (float)(1 << (an - 1)) : 1); return id;
}
static void both(u32 n, const u32 *ix, const int *slot, const int (*at)[2])
{
	int p = pair(vs_at, ps_at); strcpy(used[owner_now], pr[p].b->name); const layout *l = pr[p].l; u32 dc = R[0x2200], bc = R[0x2201], mask = R[0x2104] & 15, sc = R[0x2205], a = R[0x2081], b = R[0x2082]; glUseProgram(pr[p].p); glBindVertexArray(pr[p].vao);
	for (int s = 0; s < 2; s++) { int sd = l->stride[s]; if (!sd) continue; u8 *o = calloc(n, (size_t)sd); u32 base = R[0x4800 + (s ? 92 : 95) * 2] & 0x1FFFFFFC; for (u32 i = 0; i < n; i++) { int k = at[slot[ix[i]]][s]; if (k < 0) continue; for (int w = 0; w < sd; w += 4) { u32 v = g(base + (u32)k * (u32)sd + (u32)w); memcpy(o + i * (u32)sd + w, &v, 4); } } glNamedBufferData(vb[s], (GLsizeiptr)n * sd, o, GL_STREAM_DRAW); glVertexArrayVertexBuffer(pr[p].vao, (GLuint)s, vb[s], 0, sd); free(o); }
	float *f = malloc(n * 4); for (u32 i = 0; i < n; i++) f[i] = (float)(pr[p].each ? ix[i] % (u32)pr[p].each : ix[i]); glNamedBufferData(vb[2], (GLsizeiptr)n * 4, f, GL_STREAM_DRAW); glVertexArrayVertexBuffer(pr[p].vao, 2, vb[2], 0, 4); free(f);
	glNamedBufferData(ubo[0], 88 * 16, &R[0x4000], GL_STREAM_DRAW); glNamedBufferData(ubo[1], 40 * 16, &R[0x4400], GL_STREAM_DRAW); glBindBufferBase(GL_UNIFORM_BUFFER, 20, ubo[0]); glBindBufferBase(GL_UNIFORM_BUFFER, 21, ubo[1]); for (int i = 0; i < pr[p].b->n; i++) glBindTextureUnit((GLuint)pr[p].b->bind[i], gtex(i)); for (int i = 0; i < pr[p].a->n; i++) glBindTextureUnit((GLuint)pr[p].a->bind[i], gtex(23 + i));
	static const GLenum Z[8] = { GL_NEVER, GL_LESS, GL_EQUAL, GL_LEQUAL, GL_GREATER, GL_NOTEQUAL, GL_GEQUAL, GL_ALWAYS }, B[16] = { GL_ZERO, GL_ONE, 0, 0, GL_SRC_COLOR, GL_ONE_MINUS_SRC_COLOR, GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_DST_COLOR, GL_ONE_MINUS_DST_COLOR, GL_DST_ALPHA, GL_ONE_MINUS_DST_ALPHA };
	(dc & 2 ? glEnable : glDisable)(GL_DEPTH_TEST); glDepthFunc(Z[dc >> 4 & 7]); glDepthMask(dc >> 2 & 1); glColorMask(mask & 1, mask >> 1 & 1, mask >> 2 & 1, mask >> 3 & 1); glEnable(GL_BLEND); glBlendFuncSeparate(B[bc & 15], B[bc >> 8 & 15], B[bc >> 16 & 15], B[bc >> 24 & 15]); (sc & 3 ? glEnable : glDisable)(GL_CULL_FACE); glCullFace(sc & 1 ? GL_FRONT : GL_BACK); glFrontFace(sc >> 2 & 1 ? GL_CW : GL_CCW);
	(sc >> 11 & 1 ? glEnable : glDisable)(GL_POLYGON_OFFSET_FILL); glPolygonOffset(fbits(R[0x2380]) / 16, fbits(R[0x2381]) * 16777216); float xs = fbits(R[0x210F]), xo = fbits(R[0x2110]), ys = fabsf(fbits(R[0x2111])), yo = fbits(R[0x2112]); glViewportIndexedf(0, xo - xs + .5f, yo - ys + .5f, 2 * xs, 2 * ys); glEnable(GL_SCISSOR_TEST); glScissor((int)(a & 0x7FFF), (int)(a >> 16 & 0x7FFF), (int)((b & 0x7FFF) - (a & 0x7FFF)), (int)((b >> 16 & 0x7FFF) - (a >> 16 & 0x7FFF))); glDrawArrays(GL_TRIANGLES, 0, (GLsizei)n);
}
static void ppm(const char *file, const u32 *p, int w, int h) { FILE *f = fopen(file, "wb"); if (!f) return; fprintf(f, "P6\n%d %d\n255\n", w, h); for (int i = 0; i < w * h; i++) fwrite(&p[i], 1, 3, f); fclose(f); }
int main(int c, char **v)
{
	if (c < 5) stop("compare FRAME NAMES SHADER_DIR OUT"); dir = v[3]; if (!rload(v[1])) stop("no %s", v[1]); FILE *f = fopen(v[2], "r"); if (!f) stop("no %s", v[2]); int k; u32 at; char nm[40]; while (fscanf(f, "%d %x %39s", &k, &at, nm) == 3) { Stage *s = &st[k][nst[k]++]; s->at = at; strcpy(s->name, nm); } fclose(f);
	PFNEGLGETPLATFORMDISPLAYEXTPROC gd = (void *)eglGetProcAddress("eglGetPlatformDisplayEXT"); EGLDisplay d = gd(EGL_PLATFORM_SURFACELESS_MESA, EGL_DEFAULT_DISPLAY, 0); if (!eglInitialize(d, 0, 0)) stop("no EGL"); eglBindAPI(EGL_OPENGL_API); const EGLint ca[] = { EGL_SURFACE_TYPE, 0, EGL_RENDERABLE_TYPE, EGL_OPENGL_BIT, EGL_NONE }, xa[] = { EGL_CONTEXT_MAJOR_VERSION, 4, EGL_CONTEXT_MINOR_VERSION, 5, EGL_CONTEXT_OPENGL_PROFILE_MASK, EGL_CONTEXT_OPENGL_CORE_PROFILE_BIT, EGL_NONE }; EGLConfig cf; EGLint nc; eglChooseConfig(d, ca, &cf, 1, &nc); EGLContext x = eglCreateContext(d, cf, 0, xa); if (!x || !eglMakeCurrent(d, 0, 0, x)) stop("no GL context");
	glEnable(GL_DEBUG_OUTPUT); glEnable(GL_DEBUG_OUTPUT_SYNCHRONOUS); glDebugMessageCallback(dbg, 0); glClipControl(GL_UPPER_LEFT, GL_ZERO_TO_ONE); glPixelStorei(GL_UNPACK_ALIGNMENT, 1); glPixelStorei(GL_PACK_ALIGNMENT, 1); glCreateFramebuffers(1, &fbo); glCreateTextures(GL_TEXTURE_2D, 1, &ctex); glTextureStorage2D(ctex, 1, GL_RGBA8, 1280, 1024); glCreateTextures(GL_TEXTURE_2D, 1, &dtex); glTextureStorage2D(dtex, 1, GL_DEPTH_COMPONENT24, 1280, 1024); glNamedFramebufferTexture(fbo, GL_COLOR_ATTACHMENT0, ctex, 0); glNamedFramebufferTexture(fbo, GL_DEPTH_ATTACHMENT, dtex, 0); glBindFramebuffer(GL_FRAMEBUFFER, fbo); glCreateBuffers(3, vb); glCreateBuffers(2, ubo);
	owner = calloc(1280 * 1024, 2); twin = both; int draws = 0, pics = 0; static struct { double sum; long n, big; } D[4000]; bool bad = false;
	for (u32 i = 0; i < rlog_n; i++) {
		u32 *e = rlog[i]; if (e[0] < 0x8000) { R[e[0]] = e[1]; continue; } if (e[0] == LOG_VS) { vs_at = e[1]; vs_n = e[2]; continue; } if (e[0] == LOG_PS) { ps_at = e[1]; ps_n = e[2]; continue; } owner_now = (u16)draws++; if ((R[0x2208] & 7) != 6) { xenos_draw(e[1], e[2], e[0] == LOG_DRAW_IDX); continue; }
		resolved_at = NULL; u32 cc = R[0x2318], tl = R[0x2081], br = R[0x2082]; int x0 = tl & 0x7FFF, y0 = tl >> 16 & 0x7FFF, w = (int)(br & 0x7FFF) - x0, h = (int)(br >> 16 & 0x7FFF) - y0; bool dep = (cc & 7) == 4; xenos_draw(e[1], e[2], false); glMemoryBarrier(GL_ALL_BARRIER_BITS);
		if (resolved_at) {
			int t; for (t = 0; t < ngt; t++) if (gt[t].key[1] == res_addr) break; if (t == ngt) ngt++; else glDeleteTextures(1, &gt[t].id); gt[t].made = true; gt[t].key[1] = res_addr; glCreateTextures(GL_TEXTURE_2D, 1, &gt[t].id); glTextureStorage2D(gt[t].id, 1, dep ? GL_DEPTH_COMPONENT24 : GL_RGBA8, w, h); glCopyTextureSubImage2D(gt[t].id, 0, 0, 0, x0, y0, w, h);
			bool seen = false; for (int y = 0; y < h && !seen; y++) for (int q = 0; q < w; q++) if (owner[y * 1280 + q]) seen = true;
			if (!dep && seen && w >= 200) {
				u32 *A = malloc((size_t)(w * h) * 4), *B = malloc((size_t)(w * h) * 4), *X = malloc((size_t)(w * h) * 4); glGetTextureImage(gt[t].id, 0, GL_RGBA, GL_UNSIGNED_BYTE, w * h * 4, B); for (int y = 0; y < h; y++) for (int q = 0; q < w; q++) { u32 z = swap_bytes(*(u32 *)(mem + res_addr + tiled((u32)q, (u32)y, res_w, 2)), res_info & 7); if (res_info >> 24 & 1) z = (z & 0xFF00FF00) | (z >> 16 & 255) | (z & 255) << 16; A[y * w + q] = z; }
				memset(D, 0, sizeof D); double sum = 0; for (int j = 0; j < w * h; j++) { int m = 0; u32 o = 0; for (int ch = 0; ch < 3; ch++) { int u = abs((int)(A[j] >> (8 * ch) & 255) - (int)(B[j] >> (8 * ch) & 255)); if (u > m) m = u; o |= (u32)(u * 4 > 255 ? 255 : u * 4) << (8 * ch); } X[j] = o; int id = owner[j / w * 1280 + j % w]; D[id].sum += m; D[id].n++; D[id].big += m > 24; sum += m; }
				printf("picture %d, %dx%d at %08X: middle difference %.2f of 255%s\n", pics, w, h, res_addr, sum / (w * h), sum / (w * h) > 2.5 ? "   <- DIFFERS" : ""); bad |= sum / (w * h) > 2.5; char o[600]; snprintf(o, sizeof o, "%s_%d_chip.ppm", v[4], pics); ppm(o, A, w, h); snprintf(o, sizeof o, "%s_%d_gl.ppm", v[4], pics); ppm(o, B, w, h); snprintf(o, sizeof o, "%s_%d_diff.ppm", v[4], pics); ppm(o, X, w, h); pics++;
				for (;;) { int b = -1; for (int j = 0; j < 4000; j++) if (D[j].n > 0 && (b < 0 || 0)) b = j; if (b < 0) break; double su = 0; long n = 0, big = 0; char nn[40]; strcpy(nn, used[b]); for (int j = 0; j < 4000; j++) if (D[j].n && !strcmp(used[j], nn)) su += D[j].sum, n += D[j].n, big += D[j].big, D[j].n = 0; bool off = n > 400 && (double)big / (double)n > .1; /* windows and leaves smaller than a pixel fall on either side of its middle */ bad |= off; printf("  %-18s %8ld pixels, middle difference %6.2f, far off %5.1f%%%s\n", nn, n, su / (double)n, 100.0 * (double)big / (double)n, off ? "   <- DIFFERS" : ""); }
				free(A); free(B); free(X); }
			memset(owner, 0, 1280 * 1024 * 2); }
		glEnable(GL_SCISSOR_TEST); glScissor(x0, y0, w, h); if (cc & 256) { u32 q = R[0x231E]; glColorMask(1, 1, 1, 1); glClearColor((float)(q & 255) / 255, (float)(q >> 8 & 255) / 255, (float)(q >> 16 & 255) / 255, (float)(q >> 24) / 255); glClear(GL_COLOR_BUFFER_BIT); } if (cc & 512) { glDepthMask(1); glClearDepthf((float)((double)(R[0x231D] >> 8) / 16777215)); glClear(GL_DEPTH_BUFFER_BIT); }
	}
	printf("%d draws, %d problems: %s\n", draws, problems, bad ? "SOMETHING DIFFERS" : "both the same"); return bad || problems;
}
