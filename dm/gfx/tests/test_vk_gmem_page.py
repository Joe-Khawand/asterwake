"""The Android renderer's vka_spv_rawpage (dm/gfx/vk_android/vka_spv_rawpage.inc, DM_VK_RAWPAGE): one-word raw global memory loads through a page table, not a search.

The fixture is test_vk_gmem_cache's main (a run of four words, a run of two) with more single words, after vka_spv_rawload and vka_spv_rawgroup, as csm_rl runs them. The table is the one the C code builds (vka_gmem_pages). The interpreter runs each before and after for addresses at a pool's start,
end and middle, from pool to pool, in no pool, past 2^40: every word written is the same, and nothing is read but a pool's bytes, the sink's or the page of zeros."""
from pathlib import Path
import array
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
VKA = HERE.parents[0] / 'vk_android'
sys.path.insert(0, str(HERE.parents[0] / 'tools'))
sys.path.insert(0, str(HERE))
import vk_android_spv as spv  # noqa: E402
import test_vk_gmem_cache as cache  # noqa: E402
from test_vk_gmem_helpers import pool_table, word_at  # noqa: E402

M = 0xffffffff
ZERO = 0x6_0000_0000
TOOL = '''#include <stdio.h>
#include <stdlib.h>
#include "vka_spvpatch.h"
#include "vka_gmem.h"
int main(int c, char **v) {   // <in.spv> <out.spv>: calls; or <pools> <pages> <zero>: the words behind the entries
    static uint64_t r[3][8192]; static uint32_t w[1 << 21]; FILE *f = fopen(v[1], "rb"); size_t n = 0;
    if (c == 4) {
        uint64_t p[3], left; int k = 0; while (fread(p, 8, 3, f) == 3) { for (int j = 0; j < 3; j++) r[j][k] = p[j]; k++; }
        uint32_t *t = calloc(VKA_GMEM_DIR + (n = vka_gmem_pages(NULL, NULL, r[0], r[1], r[2], k, 0, &left)) * VKA_GMEM_NODE, 4);
        if (vka_gmem_pages(t, t + VKA_GMEM_DIR, r[0], r[1], r[2], k, strtoull(v[3], 0, 0), &left) != n || left) return puts("pages"), 1;
        fclose(f); f = fopen(v[2], "wb"); fwrite(t, 4, VKA_GMEM_DIR + n * VKA_GMEM_NODE, f); fclose(f); free(t); return 0;
    }
    n = fread(w, 4, 1 << 21, f); fclose(f); char e[200] = ""; int k = 0, g = 0; size_t on = 0, gn = 0, pn = 0;
    uint32_t *o = vka_spv_rawload(w, n, 1, &on, &k, e, sizeof e); if (o) n = on;
    uint32_t *z = vka_spv_rawgroup(o ? o : w, n, 1, &gn, &g, &k); if (z) n = gn;
    uint32_t *p = vka_spv_rawpage(z ? z : o ? o : w, n, &pn, &k); if (!p) return puts("nothing rewritten"), 1;
    f = fopen(v[2], "wb"); fwrite(p, 4, pn, f); fclose(f); free(o); free(z); free(p); printf("%d", k); return 0;
}
'''
SINGLE = cache.SHADER.replace('io.w[15] = gload(lo, hi)', 'uint c0 = gload(blo + 64u, bhi); io.w[16] = c0; uint c1 = gload(c0 & 1u, 0u); io.w[17] = c1; io.w[15] = gload(lo, hi)')


def do(*a):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


@unittest.skipUnless(shutil.which('glslangValidator') and shutil.which('spirv-val') and shutil.which('cc'), 'needs glslang, SPIRV-Tools and a C compiler')
class GmemPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); (d / 't.c').write_text(TOOL)
            do('cc', '-g', '-w', '-fsanitize=address,undefined', f'-I{VKA}', f'-I{VKA.parent}', f'-I{VKA.parent}/nvn', '-o', d / 't', d / 't.c', *(VKA / f for f in ('vka_spvpatch.c', 'vka_spv_bcast.c')))
            (d / 's.comp').write_text(SINGLE); do('glslangValidator', '-V', '--target-env', 'vulkan1.2', d / 's.comp', '-o', d / 's.spv')
            m = spv.Module((d / 's.spv').read_bytes()); spv.promote_locals(m); spv.loop_pool_search(m)
            spv.cache_raw_loads(m, {next(v['id'] for v in m.resources() if v['binding'] == 0)})
            cls.before = spv.Module(m.data()); (d / 'b.spv').write_bytes(m.data())
            cls.calls = int(do(d / 't', d / 'b.spv', d / 'a.spv')); do('spirv-val', '--target-env', 'vulkan1.3', d / 'a.spv')
            cls.after = spv.Module((d / 'a.spv').read_bytes())
            cls.table, cls.pools, cls.sink = pool_table(300)
            s151, _, d151 = cls.pools[150]; e2 = cls.pools[151][0]   # two pools that touch
            cls.table[151 * 8 + 2:151 * 8 + 4] = [e2 & M, e2 >> 32]; cls.pools[150] = (s151, e2, d151)
            (d / 'p').write_bytes(array.array('Q', [x for s, e, dl in cls.pools for x in (s, e, s + dl)]).tobytes())
            do(d / 't', d / 'p', d / 'q', hex(ZERO)); cls.paged = cls.table + array.array('I', (d / 'q').read_bytes()).tolist()

    def test_same_words(self):
        self.assertGreaterEqual(self.calls, 4)
        cases = []
        for p in (1, 64, 151, 152, 300):
            s, e, _ = self.pools[p - 1]; mid = (s + e) // 2 & ~3; far = self.pools[(p * 7) % 300][0] + 64
            cases += [(s, mid), (mid, far), (far, mid), (mid + 4096 - 16, mid), (e - 16, far), (e - 20, e - 64), (e - 4, e - 68), (s - 16, s - 64), (e, s), (mid, mid)]
        mid = cases[0][1]
        cases += [(0, mid), (mid, 0), (self.sink, mid), (mid, 1 << 40), ((1 << 40) + mid, mid), (0xf_ffff_fff0, mid), (M << 32 | 0xffffff00, mid)]
        old = cache.word_at; cache.word_at = lambda a: 0 if ZERO <= a < ZERO + 4096 else word_at(a)
        try:
            for a, b in cases:
                io = {0: a & M, 1: a >> 32, 2: b & M, 3: b >> 32, 4: self.pools[4][0] & M, 5: self.pools[4][0] >> 32}; reads = []
                want, got = cache.run(self.before, self.table, io), cache.run(self.after, self.paged, io, reads=reads)
                self.assertEqual(got, want, f'A {a:#x}, B {b:#x}')
                for x, n in reads:
                    self.assertTrue(ZERO <= x < ZERO + 4096 or self.sink <= x < self.sink + 8192 or any(s + dl <= x and x + n <= e + dl for s, e, dl in self.pools), f'{x:#x}')
        finally: cache.word_at = old


if __name__ == '__main__':
    unittest.main()
