"""Android replay must publish a fence only after its covering signal's effects."""
from pathlib import Path
import subprocess
import tempfile
import unittest


VK = Path(__file__).resolve().parents[2] / "gfx/vk_android"


class CompletionOrder(unittest.TestCase):
    def test_covering_signal(self):
        dev = (VK / "vka_dev.c").read_text()

        def part(first, end):
            a = dev.index(first)
            return dev[a:dev.index(end, a)]

        code = r"""
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include "vka_qsched.h"
static int last;
#define VKA_ENV(key, def) last
#define vka_late_check(v) ((void)0)
#define VRED(...) abort()
"""
        code += part("enum { POST_RING =", "uint64_t vka_fence_last(")
        code += part("void vka_fence_post(", "void vka_fence_cpu(")
        code += part("void vka_after(", "// ---------- Gates")
        # Complete exactly the requested value, as on a successful timeline wait.
        code += "static void step(void) { pthread_mutex_lock(&g_fmu);\n"
        code += part("uint64_t sub = g_submitted,", "uint64_t v = 0;")
        code += "uint64_t v = want;\n"
        code += part("if (v > sub) v = sub;", "\n    }\n    return NULL;")
        code += r"""
}
static int writes, seen, copied;
static void check_copy(void *data) {
    assert(*(uint64_t *)data == g_done);
    copied++;
}
static void effect(void *data, int n) {
    assert(!data);
    writes += n;
}
static void observe(void *data) {
    assert(g_done == *(uint64_t *)data);
    seen = writes;
}
static void check(uint64_t base, int gap, int done_last) {
    qs sc = {.lo=base, .sig=base};
    uint64_t a=base+1, b=base+2, c=base+3, expected=done_last ? c : (gap ? b : a);
    last=done_last;
    g_done=g_submitted=base;
    writes=seen=0;
    vka_after(a, observe, &expected);
    copied=0;
    uint64_t value=base;
    assert(!vka_after_copy(a, check_copy, &value, SIZE_MAX));
    assert(vka_after_copy(base, check_copy, &value, sizeof value));
    assert(copied == 1);
    value=expected;
    assert(vka_after_copy(a, check_copy, &value, sizeof value));
    value=0;
    assert(copied == 1);
    if (gap) {
        // Queue A parked. B finishes first. The signal after A resumes carries both writes.
        assert(qs_commit(&sc,b,1)==0);
        assert(qs_commit(&sc,a,1)==b);
        vka_fence_post(b,NULL,2,effect);
    } else {
        assert(qs_commit(&sc,a,1)==a);
        assert(qs_commit(&sc,b,1)==b);
        vka_fence_post(a,NULL,1,effect);
        vka_fence_post(b,NULL,1,effect);
    }
    assert(qs_commit(&sc,c,1)==c);
    vka_fence_post(c,NULL,1,effect);
    step();
    assert(seen == expected-base && copied == 2);
    if (g_done == a) step();
    if (g_done == b) step();
    assert(g_done == c && writes == 3 && !g_after);
    assert(!g_post[c % POST_RING].fence);
    assert(!g_post[a % POST_RING].fence && !g_post[b % POST_RING].fence);
}
int main(void) {
    for (int mode=0;mode<=1;mode++) for (int gap=0;gap<=1;gap++) {
        check(0,gap,mode);
        check(POST_RING-2,gap,mode);
    }
}
"""
        self.run_fixture(code)

    def test_recover_signal(self):
        dev = (VK / "vka_dev.c").read_text()
        start = dev.index("void vka_fence_recover(")
        code = r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define VK_NULL_HANDLE 0
typedef int VkResult;
static int lost, error, submits, posts, stops, effects;
static uint64_t value, dependency;
static int vka_hung(void) { return lost; }
static uint64_t vka_done(void) { return 1; }
static VkResult vka_submit_fence(int cb, uint64_t signal, int fence, uint64_t gate) {
    assert(!cb && !fence && !lost);
    submits++;
    value=signal;
    dependency=gate;
    if (error == -4) lost=1;
    return error;
}
static void hang_declare(uint64_t want, uint64_t at, double s, const char *why) {
    assert(want==value && at==1 && error && !lost);
    stops++;
    lost=1;
}
static void effect(void *p, int n) { effects++; }
static void vka_fence_post(uint64_t signal, void *ops, int n, void (*run)(void *, int)) {
    assert(signal && ops==&effects && n==2 && run==effect);
    assert(lost || signal==value);
    posts++;
}
"""
        code += dev[start:dev.index("\n}", start)+2]
        code += r"""
int main(void) {
    vka_fence_recover(2,9,&effects,2,effect);
    assert(submits==1 && posts==1 && value==2 && dependency==9);
    vka_fence_recover(0,0,NULL,0,effect);
    assert(submits==1 && posts==1);
    vka_fence_recover(0,11,NULL,0,effect);
    assert(submits==2 && posts==1 && value==0 && dependency==11);
    error=-1;
    vka_fence_recover(3,0,&effects,2,effect);
    assert(submits==3 && posts==2 && lost && stops==1);
    vka_fence_recover(4,0,&effects,2,effect);
    assert(submits==3 && posts==3 && stops==1);
    lost=0; error=-4;
    vka_fence_recover(5,0,&effects,2,effect);
    assert(submits==4 && posts==4 && lost && stops==1 && !effects);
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
