"""Pools with SHADER_CODE stay out of GPU memory until a command names data in one: a game that sets the flag on all its pools gets them all (hle_nvn.c, Shader-code pools)."""
import subprocess
import tempfile
import unittest
from pathlib import Path

NVN = Path(__file__).resolve().parents[2] / "gfx/nvn"
PROGRAM = r"""
#include <assert.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdlib.h>
#include "nvn_obj.h"
#define LOG(...)
#define LOGQ(...)
#define dm_guest_unmapped(a, n) 0
static struct { const void *p; uint64_t n; } placed[8]; static int nplaced;
static void mtl_pool_need(const void *p, uint64_t n, const char *why) { (void)why; placed[nplaced].p = p; placed[nplaced++].n = n; }
%s
int main(void) {
    static uint8_t m[4][65536]; pool_t p[4];
    g_shp_place = 0;
    for (int i = 0; i < 4; i++) p[i] = (pool_t){.mem = m[i], .size = sizeof m[i], .flags = NVN_MEMORY_POOL_FLAGS_SHADER_CODE};
    for (int i = 0; i < 3; i++) shp_add(&p[i], i + 1);
    uint64_t a = (uintptr_t)m[0], b = (uintptr_t)m[1];
    // programs only: neither the address nor a buffer object places a pool, and a texture in one does not change that
    assert(shp_skip(SHK_ADDR, a, sizeof m[0]) && shp_skip(SHK_BUFOBJ, b + 256, 256) && !shp_skip(SHK_TEX, b, 4096) && shp_skip(SHK_ADDR, a, sizeof m[0]) && !nplaced);
    // a command outside every such pool says nothing about them
    shp_bind_slow(SHK_SSBO, (uintptr_t)m[3], 16); assert(!nplaced && !g_shp_data);
    // the first command that names data in one: the pools whose address was taken, whole, then its range; the third pool's address never was
    shp_bind_slow(SHK_REPORT, b + 512, 16);
    assert(nplaced == 3 && placed[2].p == m[1] + 512 && placed[2].n == 16 && placed[0].n == sizeof m[0] && placed[1].n == sizeof m[1]);
    assert((placed[0].p == m[0] && placed[1].p == m[1]) || (placed[0].p == m[1] && placed[1].p == m[0]));
    // from now on every such pool goes in for its address, a new one too; the others are not placed again
    shp_add(&p[3], 4); assert(!shp_skip(SHK_ADDR, (uintptr_t)m[3], sizeof m[3]) && !shp_skip(SHK_BUFOBJ, (uintptr_t)m[2], 64));
    shp_bind_slow(SHK_UBO, a, 256); assert(nplaced == 4 && placed[3].n == 256);
    return 0;
}
"""


class ShaderPools(unittest.TestCase):
    def test_pools_of_a_game_that_keeps_data_in_them(self):
        source = (NVN / "hle_nvn.c").read_text()
        part = source[source.index("enum { SHP_MAX ="):source.index("#ifdef __ANDROID__\n// Cheap rejection")]
        with tempfile.TemporaryDirectory() as d:
            c, exe = Path(d) / "pools.c", Path(d) / "pools"
            c.write_text(PROGRAM.replace("%s", part))
            subprocess.run(["cc", "-std=gnu11", "-Werror", "-fsanitize=address,undefined", "-pthread", "-I", NVN, "-I", NVN / "include", c, "-o", exe], check=True)
            subprocess.run([exe], check=True)


if __name__ == "__main__":
    unittest.main()
