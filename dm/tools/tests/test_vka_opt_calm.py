"""The background optimizer waits while the recording thread makes pipelines, but never for long."""
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = (ROOT / 'dm/gfx/vk_android/vka_pso.c').read_text(encoding='utf-8')

STUB = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
static uint64_t t = 5000000000ull, stop; static int ms = 100;
static uint64_t now_ns(void) { return t; }
static void usleep(int us);
#define VKA_ENV(name, fallback) ms
@CODE@
static void usleep(int us) { t += us * 1000ull; if (t < stop) atomic_store(&g_opt_burst, t); }   // until stop the recording thread makes one all the time
static uint64_t waited(uint64_t last, uint64_t busy) { uint64_t t0 = t; atomic_store(&g_opt_burst, last ? t0 - last : 0); stop = t0 + busy; opt_calm(); return (t - t0) / 1000000; }
int main(void) {
    assert(waited(0, 0) == 0);                 // none made yet
    assert(waited(200000000, 0) == 0);         // the last one long ago
    assert(waited(1, 0) == 100);               // just now
    assert(waited(1, 300000000) == 390);       // a burst of 0.3 s, then calm
    assert(waited(1, 9000000000ull) == 1000);  // all the time: a second a job
    ms = 0; assert(waited(1, 300000000) == 0);
    return 0;
}
'''


class OptCalm(unittest.TestCase):
    def test_waits_for_a_burst_and_no_longer(self):
        a = SRC.index('static _Atomic uint64_t g_opt_burst;')
        code = SRC[a:SRC.index('\n}\n', a) + 3]
        with tempfile.TemporaryDirectory() as d:
            c, exe = Path(d, 't.c'), Path(d, 't')
            c.write_text(STUB.replace('@CODE@', code), encoding='utf-8')
            subprocess.run(['cc', '-std=c11', '-Wall', '-Werror', '-o', exe, c], check=True)
            subprocess.run([exe], check=True)


if __name__ == '__main__':
    unittest.main()
