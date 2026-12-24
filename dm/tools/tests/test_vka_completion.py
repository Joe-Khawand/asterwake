"""Android replay: a fence ends with its own commit, after that commit's effects, whatever other queues wait for."""
from pathlib import Path
import subprocess
import tempfile
import unittest


VK = Path(__file__).resolve().parents[2] / "gfx/vk_android"


class CompletionOrder(unittest.TestCase):
    def test_each_commit(self):
        dev = (VK / "vka_dev.c").read_text()

        def part(first, end):
            a = dev.index(first)
            return dev[a:dev.index(end, a)]

        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
enum { VKA_WAIT_ALL = 1, VKA_WAIT_SYNC, VKA_WAIT_ACQ };
static int last, hung;
static struct { uint64_t tl_queued; pthread_mutex_t qmu; } V = {.qmu = PTHREAD_MUTEX_INITIALIZER};
#define VKA_ENV(key, def) last
#define vka_late_check(v) ((void)0)
#define vka_hung() hung
static int vka_worker_cpu_wait(uint64_t f, int how) { return 0; }
static void vka_worker_cpu_wait_end(int was) {}
"""
        code += part("enum { POST_RING =", "uint64_t vka_fence_last(")
        code += part("void vka_tick_post(", "extern _Thread_local void *vka_cw_site;")
        code += part("void vka_after(", "// ---------- Gates")
        # Complete exactly the requested value, as on a successful timeline wait.
        code += "static void step(void) { pthread_mutex_lock(&g_fmu);\n    assert(g_post[(g_tick + 1) % POST_RING].tick == g_tick + 1);\n"
        code += part("uint64_t done = g_tick, sub = done + 1;", "uint64_t v = 0;")
        code += "uint64_t v = want;\n"
        code += part("if (vka_hung()) v = sub;", "\n    }\n    return NULL;")
        code += r"""
}
static int writes, seen;
static void effect(void *data, int n) { assert(!data); writes += n; }
static void observe(void *data) { seen = writes; }
int main(void) {
    for (int mode = 0; mode <= 1; mode++) for (int at = 0; at <= 1; at++) {
        uint64_t t = V.tl_queued = g_submitted = g_tick = at ? POST_RING - 2 : 0, f = g_done = g_sent = at ? POST_RING - 3 : 0;
        memset(g_ended, 0, sizeof g_ended); memset(g_handed, 0, sizeof g_handed); writes = seen = 0; last = mode;
        // Queue A's submission (fence 1) is cut at a wait; B's (fence 2) runs meanwhile; then A's rest, and fence 3
        vka_tick_post(t + 1, 0, NULL, 1, effect); vka_tick_post(t + 2, f + 2, NULL, 10, effect);
        vka_after(f + 1, observe, NULL);
        assert(vka_fence_queued() == f);
        if (!mode) { step(); assert(writes == 1 && vka_tick_done() == t + 1 && !vka_fence_ended(f + 1)); }   // the part's effects land before its fence ends
        step(); assert(writes == 11 && vka_tick_done() == t + 2);
        assert(vka_fence_ended(f + 2) && !vka_fence_ended(f + 1) && vka_done() == f && !seen);           // B is done, A is not, nothing A holds is let go
        assert(wait_done(f + 2, 1000, VKA_WAIT_SYNC) && !wait_done(f + 2, 1000, VKA_WAIT_ALL) && !wait_done(f + 1, 1000, VKA_WAIT_ACQ));
        vka_tick_post(t + 3, f + 1, NULL, 100, effect); assert(vka_fence_queued() == f + 2);
        step(); assert(vka_done() == f + 2 && seen == 111 && wait_done(f + 2, 0, VKA_WAIT_ALL));
        vka_fence_cpu(f + 3, NULL, 1000, effect); assert(vka_done() == f + 3 && writes == 1111);              // without the GPU
        // After a hang every post is drained in order
        V.tl_queued = t + 3; vka_tick_post(++V.tl_queued, f + 5, NULL, 1, effect); hung = 1;
        vka_fence_cpu(f + 4, NULL, 1, effect); assert(V.tl_queued == t + 5 && writes == 1111);
        step(); assert(vka_done() == f + 5 && writes == 1113 && vka_tick_done() == t + 5); hung = 0;
        for (int i = 0; i < POST_RING; i++) assert(!g_post[i].tick);
    }
}
"""
        self.run_fixture(code)

    def test_recover(self):
        dev = (VK / "vka_dev.c").read_text()
        start = dev.index("uint64_t vka_fence_recover(")
        code = r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define VK_NULL_HANDLE 0
typedef int VkResult;
static int lost, error, submits, posts, stops, effects;
static uint64_t next = 6, dependency;
static int vka_hung(void) { return lost; }
static uint64_t vka_done(void) { return 1; }
static uint64_t tick_lost(void) { assert(lost); return ++next; }
static VkResult vka_submit_gate(int cb, uint64_t *tick, uint64_t gate) {
    assert(!cb && !lost);
    submits++;
    dependency=gate;
    if (error == -4) lost=1;
    *tick = error ? 0 : ++next;
    return error;
}
static void hang_declare(uint64_t want, uint64_t at, double s, const char *why) {
    assert(want==3 && at==1 && error && !lost);
    stops++;
    lost=1;
}
static void effect(void *p, int n) { effects++; }
static void vka_tick_post(uint64_t tick, uint64_t fence, void *ops, int n, void (*run)(void *, int)) {
    assert(tick==next && ops==&effects && n==2 && run==effect);
    posts++;
}
"""
        code += dev[start:dev.index("\n}", start)+2]
        code += r"""
int main(void) {
    assert(vka_fence_recover(2,9,&effects,2,effect)==7 && submits==1 && posts==1 && dependency==9);
    assert(vka_fence_recover(0,0,&effects,2,effect)==8 && submits==2 && posts==2);   // the part before a wait: a tick, no fence
    error=-1;
    assert(vka_fence_recover(3,0,&effects,2,effect)==9 && submits==3 && posts==3 && lost && stops==1);
    assert(vka_fence_recover(4,0,&effects,2,effect)==10 && submits==3 && posts==4 && stops==1);
    lost=0; error=-4;
    assert(vka_fence_recover(5,0,&effects,2,effect)==11 && submits==4 && posts==5 && lost && stops==1 && !effects);
}
"""
        self.run_fixture(code)

    def run_fixture(self, code):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "completion"
            subprocess.run(["cc", "-std=gnu11", "-Werror", "-pthread",
                            "-fsanitize=address,undefined", "-I", VK, "-x", "c", "-", "-o", exe],
                           input=code, text=True, check=True)
            subprocess.run([exe], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
