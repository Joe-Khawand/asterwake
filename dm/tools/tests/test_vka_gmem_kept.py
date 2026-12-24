"""Raw global memory's table is kept across submissions, and never rewritten while a submission that read it still runs."""
from pathlib import Path
import subprocess
import tempfile
import unittest

VK = Path(__file__).resolve().parents[2] / "gfx/vk_android"
HEAD = r"""
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "dmsh_abi.h"
#include "vka_gmem.h"
typedef struct { int buf; size_t off; uint8_t *ptr; } vka_span;
typedef struct { int buf; size_t off, range; } VkDescriptorBufferInfo;
static struct { size_t sb_align; } V;
static struct { int valid, count; uint64_t gen; size_t size; vka_span s; } g_gm;
static int g_drv_memo = 1, buffers, scratches, builds; static uint64_t mem_gen, fence = 1, done;
static uint64_t vka_rp_fence(void) { return fence; }
static uint64_t vka_done(void) { return done; }
static uint64_t vka_mem_sink(void) { return 0; }
static uint64_t vka_mem_zero(void) { return 0x5000; }
static int pages; static int vka_rawpage(void) { return pages; }
#define VRED_ONCE(...) abort()
#define VLOGQ(...) (void)0
static int vka_static(size_t n, size_t a, vka_span *s) { *s = (vka_span){++buffers, 0, malloc(n)}; return 1; }
static int vka_scratch(size_t n, size_t a, vka_span *s) { static uint8_t *b; b = realloc(b, n); *s = (vka_span){1000 + ++scratches, 0, b}; return 1; }
static int vka_mem_chunks(uint64_t *lo, uint64_t *hi, uint64_t *bda, int max) { builds++; lo[0] = 4096 * (mem_gen + 1); hi[0] = lo[0] + 4096; bda[0] = lo[0]; return 1; }
"""
MAIN = r"""
uint64_t vka_mem_gen(void) { return mem_gen; }
uint64_t nvn_sparse_gen(void) { return 0; }
int main(void) {
    VkDescriptorBufferInfo b; uint64_t last[8] = {0}, holds[8] = {0};   // by buffer: the last fence that read it, the generation it holds
    for (int i = 0; i < 20; i++, fence++, done = fence - 1) { g_gm.valid = 0; assert(gmem_map(&b) && b.buf == 1); }
    assert(builds == 1 && buffers == 1);   // twenty submissions, one table
    srand(1);
    for (int i = 0; i < 20000; i++) {
        if (rand() % 3 == 0) mem_gen++;
        int before = builds; assert(gmem_map(&b));
        uint64_t row; memcpy(&row, g_gm.s.ptr + DMSH_GMEM_MAP_ENTRY, 8); assert(row == 4096 * (mem_gen + 1));
        if (b.buf < 1000) { if (builds != before) { assert(last[b.buf] <= done); holds[b.buf] = mem_gen; } assert(holds[b.buf] == mem_gen); last[b.buf] = fence; }
        if (rand() % 4 == 0) { fence++; g_gm.valid = 0; }
        if (done + 1 < fence && rand() % 6 == 0) done++;
        if (fence > done + 12) done = fence - 6;
    }
    assert(buffers == 4 && scratches);
    // With the page table (DM_VK_RAWPAGE): the guest page's number leads to the device's, an address in no pool to the zeros
    pages = 1; for (int i = 0; i < 40; i++) {
        mem_gen++; g_gm.valid = 0; done = fence++; assert(gmem_map(&b) && b.range == g_gm.size && b.range == (VKA_GMEM_PAGES_AT + 2 * VKA_GMEM_NODE) * 4);
        const uint32_t *t = (uint32_t *)g_gm.s.ptr; uint64_t a = 4096 * (mem_gen + 1);
        assert(t[VKA_GMEM_PAGES_AT + t[VKA_GMEM_DIR_AT + (a >> 21)] + (a >> 12 & 511)] == a >> 12 && t[VKA_GMEM_PAGES_AT + t[VKA_GMEM_DIR_AT + (a >> 21)] + (a - 4096 >> 12 & 511)] == 5 && !t[VKA_GMEM_DIR_AT + (a >> 21) + 1] && t[VKA_GMEM_PAGES_AT + 7] == 5);
    }
    assert(buffers <= 8);   // each kept one grew once
}
"""


class GmemKept(unittest.TestCase):
    def test_table_kept_and_never_written_while_read(self):
        src = (VK / "vka_draw.c").read_text()
        at = src.index("static int gmem_map(VkDescriptorBufferInfo *bi) {")
        body = src[at:src.index("\n}", at) + 2]
        with tempfile.TemporaryDirectory() as tmp:
            c, exe = Path(tmp) / "t.c", Path(tmp) / "t"
            c.write_text(HEAD + "uint64_t vka_mem_gen(void); uint64_t nvn_sparse_gen(void);\n" + body + MAIN)
            subprocess.run(["cc", "-O1", "-w", "-std=gnu11", "-I", str(VK.parent / "nvn"), "-I", str(VK), str(c), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    unittest.main()
