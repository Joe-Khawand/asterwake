// Large texture uploads deswizzled on several threads: vka_tex.c's parts and helper threads (included there once, and by dm/gfx/tests/t_upmt.c)
typedef struct { const nvn_texdesc *d; const uint8_t *src; uint8_t *dst; size_t pitch; uint32_t lv, ly, y0, y1; _Atomic int *bad; } up_part;   // bad: its piece's flag
// Publish, claim and retire under mu so a late helper always takes its part and completion count from the same batch.
static struct { pthread_mutex_t mu; pthread_cond_t cv, done_cv; up_part *p; uint32_t n, next; _Atomic uint32_t done; _Atomic int fail; uint64_t gen; int nth; } UP = {PTHREAD_MUTEX_INITIALIZER, PTHREAD_COND_INITIALIZER, PTHREAD_COND_INITIALIZER};
static pthread_mutex_t g_up_one = PTHREAD_MUTEX_INITIALIZER;   // one parallel upload at a time (another thread's upload runs on its own thread)
static _Atomic uint64_t g_upmt_wait_ns;   // the caller's wait for the helpers' last parts (up_parallel)
// A helper that claimed a part and then lost its core holds the caller up for as long as it stays off (Mario Kart: up to 62 ms for under 2 MB, no page faults), and the caller
// cannot redo the part: the late helper could write into staging that was given out again. After a wait above DM_VK_UPLOAD_MT_LATE_US, uploads under UPMT_SMALL bytes
// (a few ms on one thread at most) stay on the calling thread for UPMT_BACKOFF_NS; larger ones, a load's, are still spread
#define UPMT_BACKOFF_NS 250000000ull
#define UPMT_SMALL (4u << 20)
static _Atomic uint64_t g_upmt_off_until, g_upmt_backed;   // now_ns until which small uploads stay here; uploads kept here
static struct { uint64_t wait, part, cpu; int helper; } g_upmt_worst;   // this frame's longest wait and longest part with its CPU time (under UP.mu)
static uint64_t up_cpu_ns(void) { struct timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static void up_run(int helper) {   // take parts until none is left
    struct rusage a;
    int timed = 0;
    for (;;) {
        pthread_mutex_lock(&UP.mu);
        uint32_t n = UP.n;
        if (UP.next >= n) { pthread_mutex_unlock(&UP.mu); break; }
        up_part *q = &UP.p[UP.next++];
        pthread_mutex_unlock(&UP.mu);
        // A claimed part keeps the caller in up_parallel and g_touch fixed until done. Count a helper
        // only if it takes work, once per run of parts. Replay already counts its own faults.
        if (helper && !timed && touch_active()) timed = !getrusage(RUSAGE_THREAD, &a);
        uint64_t t0 = now_ns(), c0 = up_cpu_ns();
        if (nvn_deswizzle_rows(q->d, q->lv, q->ly, q->src, q->dst, q->pitch, q->y0, q->y1)) { atomic_store(&UP.fail, 1); atomic_store(q->bad, 1); }
        uint64_t c1 = up_cpu_ns(), t1 = now_ns();
        if (t1 - t0 > 1000000) {   // (before the count: the caller may retire the batch right after it)
            pthread_mutex_lock(&UP.mu);
            if (t1 - t0 > g_upmt_worst.part) { g_upmt_worst.part = t1 - t0; g_upmt_worst.cpu = c1 - c0; g_upmt_worst.helper = helper; }
            pthread_mutex_unlock(&UP.mu);
        }
        if (atomic_fetch_add(&UP.done, 1) + 1 == n) { pthread_mutex_lock(&UP.mu); pthread_cond_broadcast(&UP.done_cv); pthread_mutex_unlock(&UP.mu); }
    }
    struct rusage b;
    if (timed && !getrusage(RUSAGE_THREAD, &b)) {
        atomic_fetch_add_explicit(&g_ra_helper_maj, b.ru_majflt - a.ru_majflt, memory_order_relaxed);
        atomic_fetch_add_explicit(&g_ra_helper_min, b.ru_minflt - a.ru_minflt, memory_order_relaxed);
    }
}
static void *up_main(void *a) {
    (void)a; pthread_setname_np(pthread_self(), "vk-upload"); vka_fp_host("vk-upload");
    uint64_t seen = 0;
    for (;;) {
        pthread_mutex_lock(&UP.mu); while (UP.gen == seen) pthread_cond_wait(&UP.cv, &UP.mu); seen = UP.gen; pthread_mutex_unlock(&UP.mu);
        up_run(1);
    }
    return NULL;
}
// 1 = done in parallel (fail: a piece could not be deswizzled); 0 = not here (the caller does it piece by piece)
static int up_parallel(up_part *p, uint32_t n, uint64_t bytes, int *fail) {
    int want = VKA_ENV("DM_VK_UPLOAD_MT", 3); if (want <= 0 || n < 2) return 0;
    if (want > 6) want = 6;
    int late_us = VKA_ENV("DM_VK_UPLOAD_MT_LATE_US", 2000);
    if (late_us > 0 && bytes < UPMT_SMALL && now_ns() < atomic_load_explicit(&g_upmt_off_until, memory_order_relaxed)) { atomic_fetch_add_explicit(&g_upmt_backed, 1, memory_order_relaxed); return 0; }
    if (pthread_mutex_trylock(&g_up_one)) return 0;
    while (UP.nth < want) { pthread_t th; if (pthread_create(&th, NULL, up_main, NULL)) break; pthread_detach(th); UP.nth++; }
    if (!UP.nth) { pthread_mutex_unlock(&g_up_one); return 0; }
    pthread_mutex_lock(&UP.mu);
    atomic_store(&UP.fail, 0); atomic_store(&UP.done, 0); UP.p = p; UP.next = 0; UP.n = n; UP.gen++;
    pthread_cond_broadcast(&UP.cv);
    pthread_mutex_unlock(&UP.mu);
    up_run(0);   // this thread takes parts too
    uint64_t w0 = now_ns();
    pthread_mutex_lock(&UP.mu); while (atomic_load(&UP.done) < n) pthread_cond_wait(&UP.done_cv, &UP.mu); UP.n = 0;
    uint64_t w1 = now_ns(), w = w1 - w0; if (w > g_upmt_worst.wait) g_upmt_worst.wait = w;
    pthread_mutex_unlock(&UP.mu);
    if (late_us > 0 && w > (uint64_t)late_us * 1000) atomic_store_explicit(&g_upmt_off_until, w1 + UPMT_BACKOFF_NS, memory_order_relaxed);
    atomic_fetch_add_explicit(&g_upmt_wait_ns, w, memory_order_relaxed);   // (the long-frame line: the caller waiting for the helpers' last parts)
    *fail = atomic_load(&UP.fail);
    pthread_mutex_unlock(&g_up_one);
    return 1;
}
// The long-frame line's detail, read (and cleared) every frame: a longest part with little CPU time is a thread that had no core, not a slow copy
void vka_tex_mt_frame(char *out, size_t n) {
    static uint64_t backed0;
    pthread_mutex_lock(&UP.mu); uint64_t w = g_upmt_worst.wait, p = g_upmt_worst.part, c = g_upmt_worst.cpu; int h = g_upmt_worst.helper; g_upmt_worst.wait = g_upmt_worst.part = 0; pthread_mutex_unlock(&UP.mu);
    uint64_t b = atomic_load_explicit(&g_upmt_backed, memory_order_relaxed), k = b - backed0; backed0 = b;
    if (n) snprintf(out, n, "; parallel deswizzle: longest wait %.1f, longest part over 1 ms %.1f (%s, %.1f on a core), kept on one thread %llu", w / 1e6, p / 1e6, p ? h ? "helper" : "caller" : "none", p ? c / 1e6 : 0.0, (unsigned long long)k);
}
