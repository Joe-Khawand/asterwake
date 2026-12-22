"""Thread placement on Android (vka_worker.c aff_check): the replay thread on the fastest cores although they are parked at times, and the threads of Switch core 0 first."""
import pathlib, shutil, subprocess, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
STUBS = r'''
#include <assert.h>
#include <stdlib.h>
#include <sys/types.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define cpu_set_t set_t
#undef CPU_ZERO
#undef CPU_SET
#undef CPU_ISSET
typedef struct { unsigned m; } set_t; typedef struct { int dummy; } DIR; struct dirent { char d_name[32]; };
#define CPU_ZERO(s) ((s)->m = 0)
#define CPU_SET(c, s) ((s)->m |= 1u << (c))
#define CPU_ISSET(c, s) ((s)->m >> (c) & 1)
#include <stdatomic.h>
#define getpriority prio_get
#define setpriority prio_set
#define VLOG(...) ((void)0)
#define VRED(...) ((void)0)
#define VKA_ENV(n, d) env_of(n, d)
#define _SC_NPROCESSORS_CONF 0
#define PRIO_PROCESS 0



static int e_replay, e_lead, parked, nn[8] = {-8, -4, -4, -4, -4}, sets; static unsigned self = 255; static uint64_t now = 1000000000;
static long clocks[8] = {2016000, 2016000, 2016000, 2803200, 2803200, 2803200, 2803200, 3187200};
static int env_of(const char *n, int d) { return !strcmp(n, "DM_VK_AFF_REPLAY") ? e_replay : !strcmp(n, "DM_VK_LEAD_NICE") ? e_lead : d; }
static uint64_t wns(void) { return now; }
static long sysconf(int n) { (void)n; return 8; }
static int sched_setaffinity(int t, size_t n, const set_t *s) { (void)t; (void)n; sets++; if (parked && s->m == 128) { errno = 22; return -1; } self = s->m; return 0; }
static int sched_getaffinity(int t, size_t n, set_t *s) { (void)t; (void)n; s->m = self; return 0; }
static int getpriority(int w, unsigned t) { (void)w; return nn[t - 100]; }
static int setpriority(int w, unsigned t, int v) { (void)w; nn[t - 100] = v; return 0; }
static DIR *opendir(const char *p) { (void)p; return NULL; }
static struct dirent *readdir(DIR *d) { (void)d; return NULL; }
static int closedir(DIR *d) { (void)d; return 0; }
static FILE *clk(const char *p) { int c = 0; sscanf(p, "/sys/devices/system/cpu/cpu%d/", &c); static char b[8][16]; int n = snprintf(b[c], 16, "%ld", clocks[c]); return fmemopen(b[c], (size_t)n, "r"); }
#define fopen(p, m) clk(p)
/* main thread, first worker, second worker, a background thread of core 0, a worker of core 1 with a better priority */
static int dm_guest_pinned(int *tid, int *core, int *prio, int cap) {
    static const int c[5] = {0, 0, 1, 0, 1}, p[5] = {44, 44, 44, 48, 30}; assert(cap >= 128);
    for (int i = 0; i < 5; i++) { tid[i] = 100 + i; core[i] = c[i]; prio[i] = p[i]; }
    return 5;
}
'''
TEST = r'''
int main(void) {
    aff_check(); assert(self == 255 && !sets);
    /* the fastest core is parked: refused, tried again, and again after the phone put the thread back on all cores */
    e_replay = -1; parked = 1; aff_check(); assert(self == 255 && sets == 1);
    aff_check(); assert(sets == 1); now += 200000000; parked = 0; aff_check(); assert(self == 128);
    now += 200000000; aff_check(); assert(sets == 2); self = 255; now += 200000000; aff_check(); assert(self == 128);
    e_replay = 255; aff_check(); assert(self == 255);
    /* core 0's threads first, not its background thread and not the other cores' */
    e_lead = -14; aff_check(); assert(nn[0] == -14 && nn[1] == -14 && nn[2] == -4 && nn[3] == -4 && nn[4] == -4);
    nn[0] = -8; aff_check(); assert(nn[0] == -8); now += 1100000000; aff_check(); assert(nn[0] == -14);
    e_lead = 0; aff_check(); assert(nn[0] == -8 && nn[1] == -4);
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class Affinity(unittest.TestCase):
    def test_placement(self):
        s = (ROOT / 'dm/gfx/vk_android/vka_worker.c').read_text()
        a = s.index('#define AFF_THREADS'); b = s.index('// ---------- Queue dependencies', a)
        with tempfile.TemporaryDirectory() as d:
            c = pathlib.Path(d, 't.c'); c.write_text(STUBS + s[a:b] + TEST)
            subprocess.run(['cc', '-std=gnu11', '-fsanitize=address,undefined', '-Wall', '-Wno-unused-function', '-Wno-unused-but-set-variable', str(c), '-o', d + '/t'], check=True)
            subprocess.run([d + '/t'], check=True)


if __name__ == '__main__':
    unittest.main()
