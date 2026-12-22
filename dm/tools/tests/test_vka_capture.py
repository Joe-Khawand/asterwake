"""Exercise Android frame capture and replay address callbacks with synthetic regions."""
import subprocess
import tempfile
import unittest
from pathlib import Path

GFX = Path(__file__).resolve().parents[2] / 'gfx'


def section(src, start, stop):
    pos = src.index(start)
    return src[pos:src.index(stop, pos)]


class Capture(unittest.TestCase):
    def test_region_bounds_and_incomplete_frames(self):
        enc = (GFX / 'vk_android/vka_capture.c').read_text()
        dec = (GFX / 'vk_android/vka_replay.c').read_text()
        mem = (GFX / 'vk_android/vka_mem.c').read_text()
        code = r"""
#include "nvn_capture.h"
#include <assert.h>
#include <pthread.h>
static pthread_rwlock_t g_rw = PTHREAD_RWLOCK_INITIALIZER;
static struct { uintptr_t lo, hi; } g_sg[] = {{8,16},{16,24},{40,48}};
static int g_nsg = 3;
#define CRED(...) ((void)0)
static int g_cap_failed, g_cap_unmapped;
static cap_writer g_cap_w;
static int nvn_host_readable(uint64_t a, uint64_t n) { abort(); }
static int cap_reg_add(uint64_t a, uint64_t n, uint32_t kind) { abort(); }
"""
        code += section(enc, 'typedef struct { uint64_t lo, size; uint32_t kind, pending;', 'static uint32_t g_cap_nrid;')
        code += section(enc, 'static void cap_fail(', 'static void cap_reg_hash(')
        code += section(enc, 'static int cap_enc_addr(', '// ---------- Objects')
        code += section(dec, 'typedef struct { uint64_t old_lo, size;', 'static pool_t *rp_po;')
        code += section(dec, 'static uint64_t rp_bad;', 'static int dec_obj(')
        code += section(dec, 'static int pool_range(', 'static void add_pools(')
        code += section(mem, 'static int sg_find(', 'static void sg_insert(')
        code += section(mem, 'uint64_t vka_capture_run(', '// The live memory pools')
        code += "static int finish(void) {\n"
        code += section(enc, 'uint64_t raw = g_cap_w.raw;', 'char hex[65];')
        code += r"""
    return ok;
}
static void round_trip(int failed, int write_error) {
    const char *file = "fixture.cap";
    assert(cap_open(&g_cap_w, file));
    uint32_t sample = 9;
    cap_put(&g_cap_w, CAP_STAT, 0, &sample, 4, 0);
    g_cap_failed = failed;
    g_cap_w.err = write_error;
    int good = !failed && !write_error;
    assert(finish() == good && !g_cap_w.f);
    cap_reader reader; cap_chunk chunk; uint8_t *data;
    assert(cap_load(&reader, file) == 1);
    assert(cap_next(&reader, &chunk, &data) == 1 && chunk.tag == CAP_STAT);
    free(data);
    assert(cap_next(&reader, &chunk, &data) == (good ? 0 : -1));
    cap_unload(&reader);
}
int main(void) {
    uint8_t pool[64], host[16];
    const uint64_t addr = 0x10000;
    cap_region src[] = {{addr,64,0,0,NULL},{addr+64,16,1,0,NULL}};
    uint32_t ids[] = {1,0};
    region dst[] = {{addr+64,16,1,host,NULL},{addr,64,0,pool,NULL}};
    g_cap_reg = src; g_cap_rid = ids; g_cap_nreg = 2;
    rp_rg = dst; rp_nrg = 2;
    // Clip to the pool, never join adjacent segments, and skip holes.
    for (uint64_t a = 0; a < 51; a++) for (uint64_t b = a; b < 52; b++) {
        uint64_t at = a, n = vka_capture_run(&at, b);
        uint64_t i = a;
        while (i < b && (i < 8 || (i >= 24 && i < 40) || i >= 48)) ++i;
        if (i == b) { assert(!n); continue; }
        uint64_t end = i < 16 ? 16 : (i < 24 ? 24 : 48);
        assert(at == i && n == (end < b ? end : b) - i);
    }
    cap_padd good = {cap_addr(1,60),4};
    assert(pool_range(&good) && good.mem == (uintptr_t)(pool+60));
    cap_padd bad[] = {{addr,4},{cap_addr(0,0),8},{cap_addr(2,0),1},
                      {cap_addr(1,0),0},{cap_addr(1,1),UINT64_MAX},
                      {cap_addr(1,61),4},{cap_addr(1,64),1}};
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++) assert(!pool_range(&bad[i]));
    const cap_ops enc = {cap_enc_addr,NULL}, dec = {dec_addr,NULL};
    uint32_t op = OP_COPY_B2B;
    uint64_t empty[] = {addr+64,addr+80,0};
    assert(cap_rec_fields(op,(uint8_t *)empty,32,&enc,&op));
    assert(empty[0] == cap_addr(0,0) && empty[1] == cap_addr(0,16));
    assert(cap_rec_fields(op,(uint8_t *)empty,32,&dec,NULL));
    assert(empty[0] == (uintptr_t)host && empty[1] == (uintptr_t)(host+16));
    assert(!g_cap_unmapped && !g_cap_failed && !rp_bad);
    for (int r = 0; r < 2; ++r) {
        uint64_t end = dst[r].size;
        uint64_t p = cap_addr(r,end);
        assert(dec_addr(NULL,&p,0,0) && p == (uintptr_t)(dst[r].mem + end));
        p = cap_addr(r,end);
        assert(!dec_addr(NULL,&p,1,0) && !p);
        p = cap_addr(r,end-4);
        assert(dec_addr(NULL,&p,4,1));
    }
    uint64_t p = cap_addr(0,1);
    assert(!dec_addr(NULL,&p,UINT64_MAX,1) && !p);
    // A zero length on an index address means unknown extent, not an empty copy.
    op = OP_DRAW_IDX; p = addr + 80;
    assert(cap_enc_addr(&op,&p,0,0) && p == addr+80 && g_cap_unmapped == 1);
    g_cap_nreg = 1; src[0].size = (1ULL << CAP_OFF_BITS) + 1;
    p = addr + src[0].size - 2; ids[0] = (1u << CAP_REGION_BITS) - 1;
    assert(cap_enc_addr(NULL,&p,1,0) && p == cap_addr(ids[0],src[0].size-2));
    p = addr + src[0].size - 1;
    assert(!cap_enc_addr(NULL,&p,1,0) && !p && g_cap_failed);
    g_cap_failed = 0; ids[0]++; p = addr;
    assert(!cap_enc_addr(NULL,&p,1,0) && !p && g_cap_failed);
    round_trip(0,0); round_trip(1,0); round_trip(0,1);
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp) / 'capture.c'
            src.write_text(code)
            nvn = GFX / 'nvn'
            subprocess.run(['cc', '-std=gnu11', '-U__APPLE__', '-D__ANDROID__',
                            '-I', nvn, '-I', nvn / 'include', src, nvn / 'nvn_capture.c',
                            '-pthread', '-o', 'capture'], cwd=temp, check=True)
            subprocess.run(['./capture'], cwd=temp, check=True, stdout=subprocess.PIPE)


    def test_replay_leaves_zero_pages_untouched_and_takes_the_texture_order(self):
        dec = (GFX / 'vk_android/vka_replay.c').read_text()
        self.assertRegex(dec, r'vka_set_nvn2\(atoi\(v\)\);[^\n]*\n\s*nvn_gob_switch2 = nvn_timestamp_ns = vka_nvn2\(\);')
        code = r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#define MAP_FIXED_NOREPLACE 0
#define posix_fadvise(...) 0
#define POSIX_FADV_DONTNEED 0
#define RFAIL(...) abort()
static int copies; static void *count(void *d, const void *s, size_t n) { copies += n > 1; return memmove(d, s, n); }
typedef struct { uint32_t index, kind; uint64_t old_lo, size; } cap_regn;
"""
        code += section(dec, 'typedef struct { uint64_t old_lo, size;', 'static pool_t *rp_po;')
        code += '#define memcpy count\n' + section(dec, 'static uint64_t rp_moved;', 'static int rp_pools_added;') + '#undef memcpy\n'
        code += r"""
int main(void) {
    enum { N = 5 * 4096 + 100 }; static uint8_t d[N];
    d[4096] = 1; d[3 * 4096 - 1] = 2; d[N - 1] = 3;   // blocks 1, 2 and the short last one
    cap_regn h = {3, 0, 0, N}; map_region(3, &h, d);
    assert(rp_nrg == 4 && rp_rg[3].orig == d && !memcmp(rp_rg[3].mem, d, N) && copies == 3);
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp) / 'region.c'
            src.write_text(code)
            subprocess.run(['cc', '-std=gnu11', '-Werror=implicit-function-declaration', src, '-o', 'region'], cwd=temp, check=True)
            subprocess.run(['./region'], cwd=temp, check=True, stdout=subprocess.PIPE)


if __name__ == '__main__':
    unittest.main()
