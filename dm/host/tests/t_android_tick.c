// Unit test (vka_tick.h): the panel's refreshes as 60 Hz vsyncs, and which panels have none to give
#include "../../gfx/vk_android/vka_tick.h"
#include <stdio.h>
static int g_bad;
#define CHECK(c, ...) do { int ok_ = !!(c); g_bad += !ok_; printf("  %s ", ok_ ? "✓" : "✗"); printf(__VA_ARGS__); printf("\n"); } while (0)
// 10 s of a panel at hz: the vsyncs counted, and whether the game follows them
static uint64_t panel(double hz, int *on) {
    vka_tick t = {0}; int64_t ns = 0;
    for (int i = 0; i < (int)(10 * hz); i++) vka_tick_add(&t, ns = 1000000000 + (int64_t)(i * 1e9 / hz));
    *on = vka_tick_60(&t, ns + 1000000); return t.n;
}
int main(void) {
    int on; uint64_t n;
    n = panel(59.752, &on); CHECK(on && n == 597, "59.75 Hz (AYN Thor): %llu vsyncs in 10 s, followed %d", (unsigned long long)n, on);
    n = panel(60.24, &on); CHECK(on && n == 602, "60.24 Hz: %llu vsyncs, followed %d", (unsigned long long)n, on);
    n = panel(120, &on); CHECK(on && n == 600, "120 Hz: every other refresh, %llu vsyncs, followed %d", (unsigned long long)n, on);
    n = panel(240, &on); CHECK(on && n >= 599 && n <= 601, "240 Hz: every fourth, %llu vsyncs, followed %d", (unsigned long long)n, on);
    const double other[] = {48, 50, 72, 90, 144, 165};
    for (int i = 0; i < 6; i++) { panel(other[i], &on); CHECK(!on, "%.0f Hz: no 60 Hz vsyncs, the game keeps its clock", other[i]); }
    vka_tick t = {0}; CHECK(!vka_tick_60(&t, 0), "nothing before the first refresh");
    int64_t p = 16736000, ns = p; for (int i = 0; i < 100; i++, ns += p) vka_tick_add(&t, ns);
    CHECK(t.n == 100 && vka_tick_60(&t, ns), "100 refreshes, 100 vsyncs"); ns += 2 * p; vka_tick_add(&t, ns);
    CHECK(t.n == 103, "two refreshes nobody saw still count: %llu", (unsigned long long)t.n);
    CHECK(!vka_tick_60(&t, ns + 200000000), "no refresh for 0.2 s (screen off): not followed");
    vka_tick_add(&t, ns + 60000000000); CHECK(t.n == 104 && vka_tick_60(&t, ns + 60000000000), "after a minute's pause one vsync, followed again");
    printf("== %d failed ==\n", g_bad); return g_bad != 0;
}
