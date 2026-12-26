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

// The real kernel calls and threads (hle_svc.c, hle_thread.c, thread.c, entry.S); these are what those ask of the rest of the host
struct dm_flags g_flag;
uint64_t g_t0_ns;
uint64_t unimpl_stubs[MAX_STUB];
__thread _Atomic int dm_host_work;
uint64_t now_ns(void) { return clock_gettime_nsec_np(CLOCK_UPTIME_RAW); }
uint64_t guest_ns(void) { return now_ns(); }
static uint64_t g_ticks = 0x123456789;
uint64_t guest_ticks(void) { return g_ticks++; }
uint64_t dm_entropy64(void) { return 0; }
int dm_detclock_enabled(void) { return 0; }
void guest_clock_read_wait(void) {}
void hlecount_seal(void) {}
void hlecount_svc(int n) { (void)n; }
void *hlecount_wrap(const char *kind, const char *name, void *fn) { (void)kind; (void)name; return fn; }
void crash_thread_init(void) {}
void dm_backtrace(uint64_t fp) { (void)fp; }
void dm_audren_dump(void) {}
void dm_guest_write_prepare(void *p, size_t n) { (void)p; (void)n; }
int dm_ue_heap_owns(uint64_t a, uint64_t n) { (void)a; (void)n; return 0; }
void dm_ue_heap_why(uint64_t a, uint64_t n, char *buf, size_t len) { (void)a; (void)n; snprintf(buf, len, "no Unreal allocator"); }
void dm_fault_explain_register(void (*fn)(void *)) { (void)fn; }
Result sf_send_sync_request(uint32_t h, uint32_t *m, uint64_t size) { (void)h; (void)m; (void)size; abort(); }

void guest_thread_init(void); uint32_t svc_thread_main_init(void);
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
    guest_thread_init(); svc_thread_main_init();
    arm32_thread_init(ARM32_STACK_START + 0x100000);
    run_module_inits();
    uint32_t bad = arm32_call(address("run"), arm32_thread_ctx()->tls32, 0, 0, 0);
    if (bad) { fprintf(stderr, "t_arm32_load: failed checks, one bit each (main.c): %#x\n", bad); return 1; }
    alarm(60);
    bad = arm32_call(address("threads"), 0, 0, 0, 0);
    if (bad) { fprintf(stderr, "t_arm32_load: failed kernel checks, one bit each (threads.c): %#x\n", bad); return 1; }
    assert(arm32_thread_ctx()->r[13] == ARM32_STACK_START + 0x100000);
    assert(signal_of("call_missing") == SIGABRT);      // names the function and stops
    int s = signal_of("write_code"); assert(s == SIGSEGV || s == SIGBUS);
    puts("32-bit program: two modules loaded, bound to each other, initialized and run, with kernel calls and threads: OK");
    return 0;
}
