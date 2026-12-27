// What both builds share: files, workers, memory.
#include "base.h"
#include <stdio.h>
struct file { FILE *f; u32 n; pthread_mutex_t m; };
const char *media_dir(void); const char *save_dir(void);
file *f_open(const char *name)
{
	char p[256]; snprintf(p, sizeof p, "%s%s", media_dir(), name); FILE *f = fopen(p, "rb"); if (!f) die("The file Media/%s is missing", name);
	file *r = calloc(1, sizeof *r); r->f = f; setvbuf(f, NULL, _IONBF, 0); fseek(f, 0, SEEK_END); r->n = (u32)ftell(f); pthread_mutex_init(&r->m, NULL); return r;
}
u32 f_size(file *f) { return f->n; }
void f_read(file *f, u32 at, void *to, u32 n)
{
	pthread_mutex_lock(&f->m); bool ok = false;
	for (int k = 0; k < 3 && !ok; k++) { ok = !fseek(f->f, (long)at, SEEK_SET) && fread(to, 1, n, f->f) == n; if (!ok) { clearerr(f->f); sleep_ms(50); } }
	pthread_mutex_unlock(&f->m); if (!ok) die("Reading the game's files failed (%u bytes at %u)", (unsigned)n, (unsigned)at);
}
u8 *load_all(const char *name, u32 *size) { file *f = f_open(name); u8 *d = big_alloc(f->n + 16); f_read(f, 0, d, f->n); if (size) *size = f->n; fclose(f->f); free(f); return d; }
bool save_put(const char *name, const void *d, u32 n)
{
	char p[256], q[256]; snprintf(p, sizeof p, "%s%s.new", save_dir(), name); snprintf(q, sizeof q, "%s%s", save_dir(), name); FILE *f = fopen(p, "wb"); if (!f) return false;
	bool ok = fwrite(d, 1, n, f) == n; ok = !fclose(f) && ok; if (!ok) { remove(p); return false; } remove(q); return !rename(p, q);      // a power cut never leaves half a file
}
u32 save_get(const char *name, void *d, u32 max) { char q[256]; snprintf(q, sizeof q, "%s%s", save_dir(), name); FILE *f = fopen(q, "rb"); if (!f) return 0; u32 n = (u32)fread(d, 1, max, f); fclose(f); return n; }
void *big_alloc(size_t n) { void *p = malloc(n); if (!p) die("Out of memory (%u KB)", (unsigned)(n >> 10)); return p; }
// ---- workers
static pthread_mutex_t jm = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t jc = PTHREAD_COND_INITIALIZER, jd = PTHREAD_COND_INITIALIZER; static job *head, *tail; static int busy;
static void *worker(void *a)
{
	place_thread((int)(intptr_t)a); pthread_mutex_lock(&jm);
	for (;;) {
		while (!head) pthread_cond_wait(&jc, &jm);
		job *j = head; head = j->next; if (!head) tail = NULL; __atomic_store_n(&j->state, J_RUNNING, __ATOMIC_RELAXED); busy++; pthread_mutex_unlock(&jm);
		j->run(j); pthread_mutex_lock(&jm); busy--; __atomic_store_n(&j->state, J_DONE, __ATOMIC_RELEASE); pthread_cond_broadcast(&jd);
	}
	return NULL;
}
static int crew; void jobs_start(int n)
{
#ifdef NO_CREW
	n = 0;      // every job at once, for tests that must come out the same each time
#endif
	crew = n; for (int i = 0; i < n; i++) { pthread_t t; pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setstacksize(&a, 256 << 10); if (pthread_create(&t, &a, worker, (void *)(intptr_t)i)) die("No thread"); pthread_attr_destroy(&a); }
}
void job_put(job *j) { if (!crew) { j->run(j); j->state = J_DONE; return; } pthread_mutex_lock(&jm); j->next = NULL; __atomic_store_n(&j->state, J_WAITING, __ATOMIC_RELAXED); if (tail) tail->next = j; else head = j; tail = j; pthread_cond_signal(&jc); pthread_mutex_unlock(&jm); }
void job_wait(job *j) { pthread_mutex_lock(&jm); while (job_state(j) == J_WAITING || job_state(j) == J_RUNNING) { pthread_cond_wait(&jd, &jm); stand_by(); } pthread_mutex_unlock(&jm); }
void job_now(job *j)      // needed at once: done here if no worker has begun it
{
	pthread_mutex_lock(&jm); if (job_state(j) != J_WAITING) { pthread_mutex_unlock(&jm); job_wait(j); return; }
	job **p = &head, *b = NULL; while (*p != j) { b = *p; p = &b->next; } *p = j->next; if (tail == j) tail = b; __atomic_store_n(&j->state, J_RUNNING, __ATOMIC_RELAXED); busy++; pthread_mutex_unlock(&jm);
	j->run(j); pthread_mutex_lock(&jm); busy--; __atomic_store_n(&j->state, J_DONE, __ATOMIC_RELEASE); pthread_cond_broadcast(&jd); pthread_mutex_unlock(&jm);
}
void job_wait_all(void) { pthread_mutex_lock(&jm); while (head || busy) { pthread_cond_wait(&jd, &jm); stand_by(); } pthread_mutex_unlock(&jm); }
void jobs_wake(void) { pthread_cond_broadcast(&jd); }      // so that whoever waits for a job looks whether one has failed
