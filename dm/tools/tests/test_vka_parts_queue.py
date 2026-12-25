"""The drawing parts step (vka_parts.inc pt_take): every pair once, and each pair being made is named by the crash record on disk while it is made"""
import pathlib, re, subprocess, tempfile, unittest

SRC = pathlib.Path(__file__).resolve().parents[2] / 'gfx/vk_android/vka_parts.inc'
HARNESS = r'''
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
enum { VKPB_MAX = 256, VKPG_CAP_MAX = 8 };
%s
typedef struct { uint64_t vs, fs; } ptpair;
typedef struct { ptpair p; uint32_t bytes; } ptjob;
%s
static pthread_mutex_t rec_mu = PTHREAD_MUTEX_INITIALIZER; static uint64_t rec[VKPB_MAX]; static int rec_n, writes, bad; static _Atomic int times[5000];
static void vka_pso_prep_begin(const uint64_t *k, int n) {
    usleep(300);   // the storage
    pthread_mutex_lock(&rec_mu); if (n > VKPB_MAX) { bad++; n = VKPB_MAX; } memcpy(rec, k, n * sizeof *k); rec_n = n; writes++; pthread_mutex_unlock(&rec_mu);
}
static int named(uint64_t k) { int r = 0; pthread_mutex_lock(&rec_mu); for (int i = 0; i < rec_n; i++) r |= rec[i] == k; pthread_mutex_unlock(&rec_mu); return r; }
%s
static int stop_at;
static void *work(void *a) {
    pt_group *g = a; int w = atomic_fetch_add(&g->id, 1); unsigned seed = w + 1;
    for (int i; (i = pt_take(g, w)) >= 0;) {
        for (int r = 0; r < 3; r++) { if (!named(g->p[i].p.vs) || !named(g->p[i].p.fs)) __atomic_fetch_add(&bad, 1, __ATOMIC_RELAXED); usleep(rand_r(&seed) %% (i %% 97 ? 30 : 9000)); }   // some take long
        times[(g->p[i].p.vs - 1) / 2]++;
        if (i == stop_at) { pthread_mutex_lock(&g->mu); g->stop = 1; pthread_mutex_unlock(&g->mu); }
    }
    return NULL;
}
int main(int c, char **v) {
    int n = atoi(v[1]), workers = atoi(v[2]); stop_at = atoi(v[3]); ptjob *p = calloc(n, sizeof *p); pthread_t t[8];
    for (int i = 0; i < n; i++) { p[i].p = (ptpair){2 * i + 1, 2 * i + 2}; p[i].bytes = i * 7919u %% 1000; }
    pt_group g = {.p = p, .n = n, .mu = PTHREAD_MUTEX_INITIALIZER, .cv = PTHREAD_COND_INITIALIZER}; for (int i = 0; i < VKPG_CAP_MAX; i++) g.at[i] = -1;
    for (int i = 0; i < workers; i++) pthread_create(&t[i], NULL, work, &g);
    for (int i = 0; i < workers; i++) pthread_join(t[i], NULL);
    int once = 0; for (int i = 0; i < n; i++) if (times[(p[i].p.vs - 1) / 2] == (i < g.next)) once++;   // all up to next once, none after it
    printf("%%d %%d %%d %%d\n", once, g.next, bad, writes);
}
'''


class PartsQueue(unittest.TestCase):
    def test_each_pair_once_and_named_by_the_record(self):
        src = SRC.read_text()
        size = re.search(r'PT_OPEN = .*?, PT_AHEAD = [^,}]*', src).group(0)
        group = re.search(r'^typedef struct \{ ptjob \*p;.*$', src, re.M).group(0)
        larger = re.search(r'^static int pt_larger.*$', src, re.M).group(0)
        take = re.search(r'^static int pt_take\(.*?^}\n', src, re.M | re.S).group(0)
        with tempfile.TemporaryDirectory() as d:
            c, x = pathlib.Path(d, 't.c'), pathlib.Path(d, 't')
            c.write_text(HARNESS % (f'enum {{ {size} }};', larger + '\n' + group, take))
            subprocess.run(['clang', '-std=gnu11', '-O1', '-fsanitize=thread', '-pthread', str(c), '-o', str(x)], check=True)
            for n, workers, stop in ((1, 1, -1), (3, 8, -1), (2000, 1, -1), (2000, 7, -1), (2000, 8, 700)):
                with self.subTest(n=n, workers=workers, stop=stop):
                    once, reached, bad, writes = map(int, subprocess.run([str(x), str(n), str(workers), str(stop)], check=True, capture_output=True, text=True, timeout=120).stdout.split())
                    self.assertEqual((once, bad), (n, 0))
                    self.assertTrue(reached == n if stop < 0 else stop < reached < n)
                    self.assertLessEqual(writes, n // 50 + 1)


if __name__ == '__main__':
    unittest.main()
