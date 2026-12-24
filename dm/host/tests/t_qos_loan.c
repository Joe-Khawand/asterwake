// Android's priority lending (plat_android.c, the part between "qos loans begin" and "end", built here against a table of nice values): a lock's owner runs at least at its
// waiters' value until the last of them has the lock, in whatever order they end, and then has its own value again
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include "../plat/plat.h"
static int nice_of[4], gone[4];
static int fake_get(int which, id_t id) { (void)which; if (gone[id]) { errno = ESRCH; return -1; } return nice_of[id]; }
static int fake_set(int which, id_t id, int n) { (void)which; if (gone[id]) { errno = ESRCH; return -1; } nice_of[id] = n; return 0; }
#define getpriority fake_get
#define setpriority fake_set
#define pthread_gettid_np(t) ((id_t)(uintptr_t)(t))
#define plat_qos_override_start t_start
#define plat_qos_override_end t_end
static int qos_nice(plat_qos_t q) { return q == PLAT_QOS_USER_INTERACTIVE ? -4 : q == PLAT_QOS_UTILITY ? 10 : 0; }
#include "qos_loan.inc"

int main(void) {
    const plat_qos_t ACT = PLAT_QOS_USER_INTERACTIVE, INI = PLAT_QOS_USER_INITIATED; pthread_t o = (pthread_t)(uintptr_t)1, p = (pthread_t)(uintptr_t)2;
    nice_of[1] = 10; nice_of[2] = -8;
    void *a = t_start(o, ACT); assert(a && nice_of[1] == -4); t_end(a); assert(nice_of[1] == 10);
    assert(!t_start(p, ACT) && nice_of[2] == -8);   // already ahead: nothing to lend
    nice_of[2] = 0; assert(!t_start(p, ACT) && nice_of[2] == 0);   // not behind the others
    a = t_start(o, INI); void *b = t_start(o, ACT); assert(nice_of[1] == -4);   // overlapping, the first ends first
    t_end(a); assert(nice_of[1] == -4); t_end(b); assert(nice_of[1] == 10);
    a = t_start(o, INI); b = t_start(o, ACT); t_end(b); assert(nice_of[1] == 0); t_end(a); assert(nice_of[1] == 10);   // the last ends first
    a = t_start(o, ACT); b = t_start(o, ACT); assert(b); t_end(a); assert(nice_of[1] == -4); t_end(b); assert(nice_of[1] == 10);   // two equal ones
    a = t_start(o, ACT); nice_of[1] = -14; t_end(a); assert(nice_of[1] == -14);   // set by something else meanwhile: left alone
    nice_of[1] = 10; a = t_start(o, ACT); gone[1] = 1; t_end(a); assert(!t_start(o, ACT) && !g_loans);   // the owner ended
    puts("qos loans: ok");
    return 0;
}
