// The panel's refreshes counted as the Switch's 60 Hz vsyncs (vka_tick.c). Free of Android, so the Mac's unit test (dm/host/tests/t_android_tick.c) can check it
#ifndef VKA_TICK_H
#define VKA_TICK_H
#include <math.h>
#include <stdint.h>

#define VKT_MS (1000.0 / 60)
typedef struct { int64_t last; uint64_t n; double ms; } vka_tick;   // the last vsync's time (ns), how many so far, their mean distance (0 = not known yet)

// A refresh at ns; 1 = it is a new vsync. On a 120 Hz panel every other refresh is one. Refreshes nobody saw (a late thread) still count, a long silence counts once
static inline int vka_tick_add(vka_tick *t, int64_t ns) {
    double d = t->last ? (double)(ns - t->last) / 1e6 : 0;
    if (t->last && d < 0.8 * VKT_MS) return 0;
    if (t->last && d < 1.5 * VKT_MS) t->ms = t->ms > 0 ? t->ms + (d - t->ms) / 16 : d;
    t->n += d >= 1.5 * VKT_MS && d < 8 * VKT_MS ? (uint64_t)lround(d / VKT_MS) : 1; t->last = ns;
    return 1;
}
// Whether the vsyncs come at 60 Hz and are still coming. A 90, 144 or 50 Hz panel has none to give: the caller keeps its own clock
static inline int vka_tick_60(const vka_tick *t, int64_t now) { return t->ms > 0 && fabs(t->ms - VKT_MS) < 0.5 && now - t->last < 100000000; }

// Frames too many in line for the screen. ms: how long a finished frame waited for the compositor. When every one of 300 frames waited more than a whole vsync (and 3 ms to spare),
// one frame can go without the screen ever running dry: 1 = the game may sit out one vsync. A stutter that used the line up within those frames keeps it
#define VKT_LINE 300
typedef struct { double low; int n; } vka_line;
static inline int vka_line_add(vka_line *l, double ms) {
    if (!l->n || !(ms >= l->low)) l->low = ms;
    if (++l->n < VKT_LINE) return 0;
    l->n = 0; return l->low > VKT_MS + 3;
}
#endif
