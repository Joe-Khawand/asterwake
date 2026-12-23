// The game's pace follows the panel (DM_PRESENT_LINK, live, on; 0 = a clock of the host's own, as before). As with the display link on the Mac (nvn_mtl.m mtl_link_wait_tick),
// AcquireTexture waits for the next vsync, and goes on at once when one has already passed. On a clock of its own the game ran at 60.00 Hz while a panel that calls itself 60 Hz
// showed 59.75 (AYN Thor): every four seconds one more frame waited in the swapchain, until all of its images did, and each frame of a game that holds 60 fps reached the screen
// 75 to 111 ms after its last submission (five to seven refreshes; games below 60 fps: 26 ms). The player felt it as late controls. One frame a vsync does not add to the line;
// what a loading screen or a slow GPU frame left in it goes one frame at a time: the game sits out one vsync while the screen shows the next in line (vka_tick_skip)
#if defined(__ANDROID__)
#include "vka.h"
#include "vka_tick.h"
#include "../nvn/nvn_mtl.h"
#include <android/choreographer.h>
#include <android/looper.h>
#include <pthread.h>

static pthread_mutex_t g_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_cv, g_wake;   // a vsync came; the ticks are wanted again. CLOCK_MONOTONIC (tick_start)
static vka_tick g_t; static uint64_t g_want; static int g_up, g_skip;   // g_want: when somebody last asked; g_up: 1 = the thread runs, -1 = no ticks on this system
void vka_perf_thread(int nice); uint64_t now_ns(void);   // vka_perf.c, the host
int vka_present_generates(void);  // vka_present.c: frame generation is on

static void on_vsync(int64_t ns, void *posted) {
    *(int *)posted = 0;
    pthread_mutex_lock(&g_mu); if (vka_tick_add(&g_t, ns)) pthread_cond_broadcast(&g_cv); pthread_mutex_unlock(&g_mu);
}
static void *tick_main(void *arg) {
    (void)arg; pthread_setname_np(pthread_self(), "vk-tick"); vka_fp_host("vk-tick"); vka_perf_thread(-8);
    ALooper_prepare(0); AChoreographer *ch = AChoreographer_getInstance();
    if (!ch) { VLOG("present link: no display callbacks here, the game keeps the host's clock"); pthread_mutex_lock(&g_mu); g_up = -1; pthread_mutex_unlock(&g_mu); return NULL; }
    for (int posted = 0;;) {
        pthread_mutex_lock(&g_mu); while (now_ns() - g_want > 1000000000ull) pthread_cond_wait(&g_wake, &g_mu); pthread_mutex_unlock(&g_mu);   // a paused game: no wake-ups
        if (!posted) { posted = 1; AChoreographer_postFrameCallback64(ch, on_vsync, &posted); }
        ALooper_pollOnce(200, NULL, NULL, NULL);
    }
    return NULL;
}
static void tick_start(void) {   // g_mu held
    pthread_condattr_t a; pthread_condattr_init(&a); pthread_condattr_setclock(&a, CLOCK_MONOTONIC); pthread_cond_init(&g_cv, &a); pthread_cond_init(&g_wake, &a);
    pthread_t th; g_up = pthread_create(&th, NULL, tick_main, NULL) ? -1 : 1; if (g_up > 0) pthread_detach(th);
}
int mtl_link_active(void) {
    if (VKA_ENV("DM_PRESENT_LINK", 1) <= 0 || vka_present_generates()) return 0;   // (generated frames have a pace of their own, vka_framegen.c)
    static _Atomic int told; uint64_t now = now_ns();
    pthread_mutex_lock(&g_mu);
    if (!g_up) tick_start();
    if (g_up > 0 && now - g_want > 1000000000ull) pthread_cond_signal(&g_wake);
    g_want = now; int on = g_up > 0 && vka_tick_60(&g_t, (int64_t)now); double ms = g_t.ms;
    pthread_mutex_unlock(&g_mu);
    if (on && !atomic_exchange(&told, 1)) VLOG("present link: the game's frames follow the panel's vsyncs, %.2f Hz (DM_PRESENT_LINK=0: the host's own 60 Hz)", 1000 / ms);
    return on;
}
// g_mu held: until the count reaches n; 0 = the timeout passed first
static int tick_until(uint64_t n, uint64_t timeout_ns) {
    uint64_t dl = now_ns() + timeout_ns; struct timespec ts = {(time_t)(dl / 1000000000ull), (long)(dl % 1000000000ull)};
    while (g_t.n < n) if (pthread_cond_timedwait(&g_cv, &g_mu, &ts)) return g_t.n >= n;
    return 1;
}
void vka_tick_skip(void) { pthread_mutex_lock(&g_mu); g_skip = 1; pthread_mutex_unlock(&g_mu); }
int mtl_link_wait_tick(int vsyncs, uint64_t timeout_ns) {
    if (!mtl_link_active()) return 0;
    static uint64_t started;   // the vsync the frame before started on
    pthread_mutex_lock(&g_mu); int ok = tick_until(started + (uint64_t)(vsyncs < 1 ? 1 : vsyncs) + (uint64_t)g_skip, timeout_ns); g_skip = 0; if (ok) started = g_t.n; pthread_mutex_unlock(&g_mu);
    return ok;
}
// vi::GetDisplayVsyncEvent (hle_sdk16.c): the next vsync after *seen
int mtl_link_wait_vsync(uint64_t *seen, uint64_t timeout_ns) {
    if (!mtl_link_active()) return 0;
    pthread_mutex_lock(&g_mu);
    if (*seen > g_t.n || g_t.n > *seen + 4) *seen = g_t.n;   // the first call, or far behind: from now on, no burst
    int ok = tick_until(*seen + 1, timeout_ns); if (ok) ++*seen;
    pthread_mutex_unlock(&g_mu); return ok;
}
#endif
