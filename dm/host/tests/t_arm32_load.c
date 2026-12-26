// Loads the 32-bit test program (arm32_program/, translated by arm32_xlate) through the real loader and runs it: t_arm32_load <folder>
#include "../hle.h"
#include "../arm32.h"
#include <assert.h>
#include <signal.h>
#include <sys/wait.h>
#include <unistd.h>
#define plat_table no_table
static const void *no_table(const char *sect, unsigned long *size) { (void)sect; *size = 0; return NULL; }
#include "../hle.c"
#include "../loader.c"
#undef plat_table

struct dm_flags g_flag;
uint64_t unimpl_stubs[MAX_STUB];
static uint64_t g_ticks = 0x123456789;
uint64_t now_ns(void) { return 0; }
uint64_t guest_ns(void) { return 0; }
uint64_t guest_ticks(void) { return g_ticks++; }
void guest_clock_read_wait(void) {}
void hlecount_seal(void) {}
void *hlecount_wrap(const char *kind, const char *name, void *fn) { (void)kind; (void)name; return fn; }
int svc_nro_deactivate(module_t *m) { m->loaded = 0; return 1; }
void thr_svc_enter(uint64_t *r, uint64_t a) { (void)r; (void)a; }
void thr_svc_leave(void) {}
void dm_spin_wait(uint64_t r, uint64_t a) { (void)r; (void)a; }
uint64_t svc_dispatch(int n, uint64_t *r, uint64_t a) { (void)n; (void)r; (void)a; abort(); }
Result sf_send_sync_request(uint32_t h, uint32_t *m, uint64_t size) { (void)h; (void)m; (void)size; abort(); }

static uint32_t address(const char *name) { uint8_t *p = guest_sym(name); assert(p); return (uint32_t)(p - g_guest32_base); }
static int signal_of(const char *function) {   // how a call that must not come back ends
    pid_t pid = fork(); assert(pid >= 0);
    if (!pid) { signal(SIGSEGV, SIG_DFL); signal(SIGBUS, SIG_DFL); freopen("/dev/null", "w", stderr); alarm(5); arm32_call(address(function), 0, 0, 0, 0); _exit(0); }
    int status; assert(waitpid(pid, &status, 0) == pid);
    return WIFSIGNALED(status) ? WTERMSIG(status) : 0;
}

int main(int argc, char **argv) {
    assert(argc == 2);
    const char *names[] = {"main", "sdk"};
    load_modules(argv[1], names, 2);
    assert(g_is_arm32 && g_nmod == 2 && g_mod[0].is_arm32 && g_mod[0].guest_base32 == ARM32_MOD_START && !(g_mod[1].guest_base32 & 0xFFFF));
    assert(module_of(g_mod[1].base + 4) == &g_mod[1] && dm_game_imports("sdk_") && !dm_game_imports("nothing_"));
    arm32_thread_init(ARM32_STACK_START + 0x100000);
    run_module_inits();
    uint32_t bad = arm32_call(address("run"), arm32_thread_ctx()->tls32, 0, 0, 0);
    if (bad) { fprintf(stderr, "t_arm32_load: failed checks, one bit each (main.c): %#x\n", bad); return 1; }
    assert(arm32_thread_ctx()->r[13] == ARM32_STACK_START + 0x100000);
    assert(signal_of("call_missing") == SIGABRT);      // names the function and stops
    int s = signal_of("write_code"); assert(s == SIGSEGV || s == SIGBUS);
    puts("32-bit program: two modules loaded, bound to each other, initialized and run: OK");
    return 0;
}
