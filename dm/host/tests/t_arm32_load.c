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
#include "kinds_host.h"   // made by arm32_program/kinds.py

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

static void tokens(void) {   // what the game holds for host pointers and 64-bit handles
    static char block[8]; uint64_t handle = 0x1234567800000001ull;
    uint32_t a = arm32_out((uint64_t)(uintptr_t)block), b = arm32_out(handle);
    assert(a != b && a == arm32_out((uint64_t)(uintptr_t)block) && arm32_in(a) == block && arm32_handle(b) == handle);
    assert(arm32_out((uint64_t)(uintptr_t)arm32_ptr(ARM32_STACK_START)) == ARM32_STACK_START && !arm32_out(0) && !arm32_handle(0) && !arm32_in(0));
    arm32_handle_free(b); assert(arm32_out(handle + 1) == b && arm32_handle(b) == handle + 1);   // the slot is used again
    for (uint64_t i = 1; i < 200000; i++) { uint32_t t = arm32_out(handle + i); assert(arm32_handle(t) == handle + i); arm32_handle_free(t); }   // opened and closed for hours
    assert(arm32_in(a) == block);
    uint32_t f = address("both"); void *cb = arm32_callback(f); assert(cb == arm32_callback(f) && arm32_out((uint64_t)(uintptr_t)cb) == f && !arm32_callback(0));
    uint32_t text = arm32_dup_str("some text"); char same[] = "some text"; assert(text == arm32_dup_str(same) && !strcmp(arm32_ptr(text), same));
}

// The host's own thread in the game, and its own event for the game
void *dm_guest_thread_spawn(void (*fn)(void *), void *arg, int prio, size_t stack_size); void dm_guest_thread_join(void *tt); uint32_t thr_cur_handle(void);
static uint32_t g_answer, g_handle;
static void host_body(void *arg) { g_handle = thr_cur_handle(); g_answer = arm32_call(address("sdk_calls_both"), 0, 0, 0, 0) + *(uint32_t *)arg; }
static void host_side(void) {
    static uint32_t given = 41; static uint8_t event[0x80];
    for (int i = 0; i < 20; i++) { g_answer = 0; dm_guest_thread_join(dm_guest_thread_spawn(host_body, &given, 16, 0x4000)); assert(g_answer == 42 && g_handle && g_handle != thr_cur_handle()); }
    hle_bind_system_event(event, 1);
    uint32_t at = arm32_out((uint64_t)(uintptr_t)event); assert(at >= ARM32_AUX_START && at < ARM32_AUX_START + ARM32_AUX_SIZE);
    assert(!arm32_call(address("event_is_set"), at, 0, 0, 0));
    hle_signal_system_event(event); assert(arm32_call(address("event_is_set"), at, 0, 0, 0));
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
    int kind = (int)arm32_call(address("kinds"), 0, 0, 0, 0);
    if (kind || g_kind_wrong || g_kind_calls != KINDS) { fprintf(stderr, "t_arm32_load: calls into the host: %d of %d made, %d wrong arguments, wrong result of %s\n", g_kind_calls, KINDS, g_kind_wrong, kind ? g_kind_name[kind - 1] : "none"); return 1; }
    tokens(); host_side();
    assert(!signal_of("call_missing"));      // a function nobody has: said in the log, answers 0
    int s = signal_of("write_code"); assert(s == SIGSEGV || s == SIGBUS);
    puts("32-bit program: two modules loaded, bound to each other, initialized and run, with kernel calls and threads: OK");
    return 0;
}
