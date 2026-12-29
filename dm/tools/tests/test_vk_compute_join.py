"""Check the replay of held compute jobs when their optional joined form fails."""
from pathlib import Path
import subprocess
import tempfile
import unittest

VK = Path(__file__).resolve().parents[2] / 'gfx/vk_android'

STUBS = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
enum { VKA_MEMU_MANY_MAX = 32, VK_NULL_HANDLE = 0, VK_PIPELINE_BIND_POINT_COMPUTE, VKS_BIND, CR_DISPATCH };
typedef int VkPipeline, VkCommandBuffer, VkDescriptorSet, VkDescriptorImageInfo, VkBufferView;
typedef struct { int buffer; } VkDescriptorBufferInfo;
typedef struct {
    uint32_t dstBinding, descriptorCount;
    int dstSet;
    const VkDescriptorBufferInfo *pBufferInfo;
} VkWriteDescriptorSet;
typedef struct { int push, layout, set0; } vka_layout;
typedef struct { uint64_t key; } vka_shader;
static struct { int cs_join, dev; } V;
static struct { int n; } g_pd[2];
static int g_cb = 1, vka_gp_active, vka_join_jobs, vka_join_disp, skipped;
static int available, refused_set, lose_device, hung, unbounded, called, bound, buffer, recorded[4], fails;
#define vka_hung() hung
#define COUNT_SKIP(reason) do { assert(skip_dispatch && reason == VKS_BIND); skipped++; } while (0)
#define vka_crumb(...) ((void)0)
#define vka_gp_note(...) ((void)0)
#define join_make(...) 0
static VkPipeline pipeline(void) { called++; if (lose_device) hung = 1; return available ? 2 : 0; }
#define vka_cs_pipeline_spare(...) pipeline()
#define vka_cs_pipeline_frame(...) pipeline()
#define vka_cs_pipeline(...) (unbounded++, pipeline())
static VkDescriptorSet vka_set_alloc(int layout) { return layout == refused_set ? 0 : layout; }
static void check_write(int layout, uint32_t n, const VkWriteDescriptorSet *w) {
    assert(n == 1 && w->descriptorCount == (layout == 2 ? VKA_MEMU_MANY_MAX : 1));
    buffer = w->pBufferInfo->buffer;
}
static void dispatch(int cb, int x, int y, int z) {
    assert(cb == 1 && x == 7 && y == 9 && recorded[0] < 3);
    assert((bound == 1 && z == 1) || (bound == 2 && z == 3));
    recorded[++recorded[0]] = bound == 1 ? buffer : 100;
}
static void push(int cb, int bp, int layout, int set, uint32_t n, const VkWriteDescriptorSet *w) { check_write(layout, n, w); }
static void update(int dev, uint32_t n, const VkWriteDescriptorSet *w, int nc, void *c) { check_write(w->dstSet, n, w); }
static void bind_set(int cb, int bp, int layout, int set, int n, const int *sets, int nd, void *d) {}
static void bind_pipeline(int cb, int bp, int p) { bound = p; }
static struct {
    __typeof__(&push) vkCmdPushDescriptorSetKHR;
    __typeof__(&update) vkUpdateDescriptorSets;
    __typeof__(&bind_set) vkCmdBindDescriptorSets;
    __typeof__(&bind_pipeline) vkCmdBindPipeline;
    __typeof__(&dispatch) vkCmdDispatch;
} vk = {push, update, bind_set, bind_pipeline, dispatch};

'''

# Use only the recording and binding code. The fixture provides the device calls.
MAIN = r'''
static void run(int mode, int ready, int reject, int loss, int expected) {
    vka_shader sh = {7}, joined = {8};
    join_prog prog = {.cs = &joined, .lay = {.layout = 2, .set0 = 2}};
    join_row row = {.n = 3, .g = &prog, .sh = &sh, .p = 1, .lay = {.layout = 1, .push = 1}, .x = 7, .y = 9, .nw = 1};
    row.w[0] = (VkWriteDescriptorSet){.descriptorCount = 1, .pBufferInfo = row.bi[0]};
    for (int i = 0; i < 3; i++) row.bi[0][i].buffer = 10 + i;
    available = ready; refused_set = reject; lose_device = loss; V.cs_join = mode;
    hung = unbounded = skipped = called = vka_join_jobs = vka_join_disp = recorded[0] = 0;
    join_record(&row);
    if (unbounded || skipped || called != 1 || recorded[0] != expected ||
        vka_join_jobs != (expected == 1 ? 3 : 0) || vka_join_disp != (expected == 1)) {
        fprintf(stderr, "mode %d ready %d reject %d loss %d: synchronous %d, skipped %d, recorded %d, expected %d\n",
                mode, ready, reject, loss, unbounded, skipped, recorded[0], expected);
        fails++;
    }
    if (recorded[0] == 3) for (int i = 1; i <= 3; i++) assert(recorded[i] == 9 + i);
    if (recorded[0] == 1) assert(recorded[1] == 100);
}
int main(void) {
    run(1, 1, 0, 0, 1);   // ready
    run(1, 0, 0, 0, 3);   // refused or pending
    run(1, 1, 2, 0, 3);   // no set for the joined layout, originals still work
    run(2, 1, 0, 0, 1);
    run(2, 0, 0, 0, 3);   // immediate trial, subject to the frame's usual wait limit
    run(1, 1, 0, 1, 0);   // lost device during a cache probe
    run(1, 0, 0, 1, 0);
    run(1, 0, 0, 0, 3);
    return !!fails;
}
'''


class JoinedDispatch(unittest.TestCase):
    def test_recording(self):
        text = (VK / 'vka_join.inc').read_text()
        types = text[text.index('enum { JOIN_BINDS'):text.index('static join_row g_jr')]
        code = text[text.index('static int join_bind('):text.index('void vka_join_flush(')]
        with tempfile.TemporaryDirectory() as d:
            c, exe = Path(d) / 't.c', Path(d) / 't'
            c.write_text(STUBS + types + code + MAIN)
            subprocess.run(['cc', '-std=gnu11', '-fsanitize=address,undefined', '-Werror', '-o', exe, c], check=True)
            subprocess.run([exe], check=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
