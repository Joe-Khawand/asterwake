// Shader parts loaded ahead that no live program names any more (dm/gfx/vk_android/vka_partslive.h; vka_pso.c la_one, la_sweep, DM_VK_PARTS_KEEP_S)
#include "../../gfx/vk_android/vka_partslive.h"
#include <stdio.h>

static int g_fail;
#define CHECK(c, ...) do { if (!(c)) { g_fail++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)
static vkpl_state S;
static void *lib(uintptr_t n) { return (void *)(n << 8); }
static void load(uint64_t serial, const uint64_t k[5], int vs, int fresh_vs, int fs, int fresh_fs) {
    vkpl_prog *p = vkpl_add(&S, serial, k);
    vkpl_hold(&S, p, 0, lib(vs), fresh_vs, 1, "vs", 3, 7, 100); vkpl_hold(&S, p, 1, lib(fs), fresh_fs, 2, "fs", 3, 8, 50);
}
static int sweep(uint64_t now, uint64_t keep, uint64_t *mask) {   // how many parts came free, and which (bit n: lib(n))
    int n = 0; *mask = 0;
    for (vkpl_part *q = vkpl_sweep(&S, now, keep); q; n++) { vkpl_part *x = q->next; *mask |= 1ull << ((uintptr_t)q->lib >> 8); vkpl_free(q); q = x; }
    return n;
}

int main(void) {
    const uint64_t a[5] = {0xa, 0x1}, b[5] = {0xa, 0x2}, c[5] = {0xc, 0x3}; uint64_t m; int n;
    CHECK(!vkpl_again(&S, 1, a), "a new program has nothing held");
    load(1, a, 1, 1, 2, 1); load(2, b, 1, 0, 3, 1);   // b shares a's vertex part
    CHECK(S.npart == 3 && S.nprog == 2, "%u parts of %u programs, expected 3 of 2", S.npart, S.nprog);
    CHECK(vkpl_again(&S, 3, a), "the same stages again: held already");
    vkpl_gone(&S, 1, 1000); n = sweep(9000, 10, &m); CHECK(n == 0, "a program with another live user keeps its parts (%d freed)", n);
    vkpl_gone(&S, 3, 2000); n = sweep(2500, 1000, &m); CHECK(n == 0, "kept for the grace time (%d freed)", n);
    CHECK(vkpl_again(&S, 4, a), "created again within it: held"); n = sweep(9000, 1000, &m); CHECK(n == 0, "and alive again (%d freed)", n);
    vkpl_gone(&S, 4, 10000); n = sweep(12000, 1000, &m);
    CHECK(n == 1 && m == 1ull << 2, "only the part b does not share comes free (%d, %#llx)", n, (unsigned long long)m);
    CHECK(!vkpl_again(&S, 5, a), "after that it is loaded again");
    vkpl_gone(&S, 2, 13000); vkpl_gone(&S, 2, 13000); vkpl_gone(&S, 77, 13000);   // twice, and one never loaded
    n = sweep(20000, 1000, &m); CHECK(n == 2 && m == (1ull << 1 | 1ull << 3), "the shared part goes with its last program (%d, %#llx)", n, (unsigned long long)m);
    load(6, c, 4, 0, 5, 1); vkpl_gone(&S, 6, 1); n = sweep(5000, 1000, &m); CHECK(n == 1 && m == 1ull << 5, "a part made in play is never given back (%d, %#llx)", n, (unsigned long long)m);
    CHECK(!S.npart && !S.nprog && !S.ndead, "nothing left (%u parts, %u programs, %u dead)", S.npart, S.nprog, S.ndead);
    for (int i = 0; i < 20000; i++) { uint64_t k[5] = {(uint64_t)i + 1, 9}; load(100 + i, k, 10 + i, 1, 40000, i == 0); }
    CHECK(S.npart == 20001, "%u parts, expected 20001", S.npart);
    for (int i = 0; i < 20000; i++) vkpl_gone(&S, 100 + i, 50000);
    n = 0; for (vkpl_part *q = vkpl_sweep(&S, 60000, 1000); q; n++) { vkpl_part *x = q->next; vkpl_free(q); q = x; }
    CHECK(n == 20001 && !S.nprog, "%d parts freed, expected 20001", n);
    for (uint32_t i = 0; i < VKPL_BUCKETS; i++) CHECK(!S.ser[i], "a serial left over");
    printf(g_fail ? "%d failed\n" : "ok\n", g_fail);
    return g_fail != 0;
}
