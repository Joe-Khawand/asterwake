// Shader parts loaded ahead: the newest stay, older ones are given back (dm/gfx/vk_android/vka_partslive.h; vka_pso.c la_one, la_sweep, DM_VK_PARTS_KEEP)
#include "../../gfx/vk_android/vka_partslive.h"
#include <stdio.h>

static int g_fail;
#define CHECK(c, ...) do { if (!(c)) { g_fail++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static vkpl_state S;
static void note(uintptr_t n, int fresh, uint64_t t) { vkpl_note(&S, (void *)(n << 8), fresh, 1, "key", 4, n, 100, t); }
static int take(uint64_t now, uint32_t keep, uint64_t age) {   // the part taken, 0 = none
    vkpl_part *q = vkpl_take(&S, now, keep, age); if (!q) return 0;
    int n = (int)q->h; CHECK((uintptr_t)q->lib >> 8 == q->h && !strcmp(q->key, "key") && q->raw == 100, "part %d comes back as it was noted", n);
    vkpl_free(q); return n;
}

int main(void) {
    int r;
    CHECK(!take(1000, 0, 0), "nothing noted, nothing taken");
    note(9, 0, 1); CHECK(!S.n, "a part made in play is never in here");
    for (int i = 1; i <= 5; i++) note(i, 1, 100 * i);
    note(1, 0, 600);   // a new program shares part 1
    CHECK(S.n == 5, "%u parts, expected 5", S.n);
    CHECK((r = take(1000, 3, 500)) == 2, "the oldest goes: 2, since 1 was named again (%d)", r);
    CHECK((r = take(700, 3, 500)) == 0, "a young one stays past the count (%d)", r);
    CHECK((r = take(1000, 3, 500)) == 3, "and goes once old enough (%d)", r);
    CHECK((r = take(9000, 3, 500)) == 0, "the newest three stay however old (%d)", r);
    note(2, 1, 9500); CHECK((r = take(9999, 3, 500)) == 4, "loaded again it is the newest (%d)", r);
    CHECK(take(9999, 0, 0) == 5 && take(9999, 0, 0) == 1 && take(9999, 0, 0) == 2 && !take(9999, 0, 0), "keep 0 empties it, oldest first");
    CHECK(!S.n && !S.oldest && !S.newest, "empty again");
    for (int i = 1; i <= 20000; i++) note(i, 1, i);
    for (int i = 1; i <= 20000; i += 2) note(i, 0, 30000 + i);
    int even = 0; while ((r = take(100000, 10000, 1000))) { CHECK(!(r & 1), "part %d was named again", r); even++; }
    CHECK(even == 10000 && S.n == 10000, "%d taken, %u left, expected 10000 of both", even, S.n);
    while (take(100000, 0, 0)) {}
    for (int i = 0; i < VKPL_BUCKETS; i++) CHECK(!S.b[i], "a chain left over");
    printf(g_fail ? "%d failed\n" : "ok\n", g_fail);
    return g_fail != 0;
}
