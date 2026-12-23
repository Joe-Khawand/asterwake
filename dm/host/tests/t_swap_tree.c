// The save copy and the journaled save swap of plat_android.c (shared storage, where RENAME_EXCHANGE is missing), run on the Mac: the Makefile cuts that section out into
// swap_tree.inc. A folder that cannot be read to its end must fail the copy or the swap and keep every file, never pass for a folder with fewer files.
// Made-up files in a temporary folder only.
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <ftw.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#define st_atim st_atimespec
#define st_mtim st_mtimespec
#define LOG(...) ((void)snprintf(g_log, sizeof g_log, __VA_ARGS__))
#define SYS_renameat2 0
static char g_log[8192];
static int g_calls, g_fail_at, g_lstat_fail; static const char *g_lstat_name;
static struct dirent *t_readdir(DIR *d) { if (++g_calls == g_fail_at) { errno = EIO; return NULL; } return readdir(d); }
static int t_lstat(const char *p, struct stat *s) { const char *n = strrchr(p, '/'); if (g_lstat_name && n && !strcmp(n + 1, g_lstat_name) && strstr(p, g_lstat_fail ? ".new/" : "/")) { errno = EIO; return -1; } return lstat(p, s); }
static int t_syscall(int n, ...) { (void)n; errno = EINVAL; return -1; }   // shared storage's answer
static ssize_t llistxattr(const char *p, char *b, size_t n) { (void)p; (void)b; (void)n; return 0; }
static ssize_t lgetxattr(const char *p, const char *x, void *b, size_t n) { (void)p; (void)x; (void)b; (void)n; return -1; }
static int lsetxattr(const char *p, const char *x, const void *b, size_t n, int f) { (void)p; (void)x; (void)b; (void)n; (void)f; return -1; }
static int t_nftw(const char *p, int (*f)(const char *, const struct stat *, int, struct FTW *), int n, int fl) {   // the Mac's nftw refuses a plain file, Android's takes one
    struct stat st; if (!lstat(p, &st) && !S_ISDIR(st.st_mode)) return unlink(p);
    return nftw(p, f, n, fl);
}
#define nftw t_nftw
#define readdir t_readdir
#define lstat t_lstat
#define syscall t_syscall
#include "swap_tree.inc"
#undef readdir
#undef lstat

static int checks, failed;
#define CK(c, ...) do { checks++; if (!(c)) { failed++; printf("FAIL line %d: ", __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)
static char S[600], N[600], P1[600], P2[600];
static void put(const char *d, const char *n, const char *v) { char p[800]; snprintf(p, sizeof p, "%s/%s", d, n); FILE *f = fopen(p, "w"); if (!f) { perror(p); exit(2); } fputs(v, f); fclose(f); }
static int is(const char *d, const char *n, const char *v) { char p[800], b[32] = ""; snprintf(p, sizeof p, "%s/%s", d, n); FILE *f = fopen(p, "r"); if (!f) return v == NULL; if (fread(b, 1, sizeof b - 1, f)) {} fclose(f); return v && !strcmp(b, v); }
static int there(const char *p) { return !access(p, F_OK); }
static void wipe(void) { swap_rm_tree(S); swap_rm_tree(N); unlink(P1); unlink(P2); }
static void setup(void) {   // the old save and the new version: a and sub/c change, gone is deleted, more is new
    char p[800]; g_fail_at = 0; g_lstat_name = NULL; wipe();
    mkdir(S, 0755); snprintf(p, sizeof p, "%s/sub", S); mkdir(p, 0755); put(S, "a", "old"); put(S, "sub/c", "old"); put(S, "gone", "old");
    mkdir(N, 0755); snprintf(p, sizeof p, "%s/sub", N); mkdir(p, 0755); put(N, "a", "new"); put(N, "sub/c", "new"); put(N, "more", "new");
    g_calls = 0;
}
static int is_new(void) { return is(S, "a", "new") && is(S, "sub/c", "new") && is(S, "more", "new") && is(S, "gone", NULL); }

int main(void) {
    char t[400]; snprintf(t, sizeof t, "%s/swap_tree_XXXXXX", getenv("TMPDIR") ? getenv("TMPDIR") : "/tmp"); if (!mkdtemp(t)) { perror(t); return 2; }
    snprintf(S, sizeof S, "%s/save", t); snprintf(N, sizeof N, "%s.new", S); snprintf(P1, sizeof P1, "%s.pend1", S); snprintf(P2, sizeof P2, "%s.pend2", S);
    char c[600]; snprintf(c, sizeof c, "%s/copy", t);

    setup(); CK(!plat_clone_tree(N, c), "a plain copy"); CK(is(c, "a", "new") && is(c, "sub/c", "new") && is(c, "more", "new"), "the copy holds every file");
    int n = g_calls; swap_rm_tree(c);
    for (int k = 1; k <= n; k++) { setup(); g_fail_at = k; errno = 0; int r = plat_clone_tree(N, c); CK(r == -1 && errno == EIO, "copy with read %d failing: %d errno %d", k, r, errno); swap_rm_tree(c); }

    setup(); CK(!plat_rename_swap(N, S), "a plain swap"); CK(is_new() && !there(P1) && !there(P2), "the swap is complete");
    n = g_calls; CK(n > 6, "the swap read folders (%d)", n);
    for (int k = 1; k <= n; k++) {   // every read failing once: refused, the journal stays, and the next mount finishes it
        setup(); g_fail_at = k; int r = plat_rename_swap(N, S);
        CK(r == -1, "swap with read %d failing: %d", k, r); CK(there(P1) || there(P2), "read %d: the journal stays", k);
        g_fail_at = 0; plat_swap_recover(S); CK(is_new(), "read %d: recovery ends at the new version", k); CK(!there(P1) && !there(P2), "read %d: the journal is gone", k);
    }
    for (int side = 0; side < 2; side++) {   // a file that cannot be looked at (on either side, or only in the new version) is not a missing file
        setup(); g_lstat_name = "a"; g_lstat_fail = side; int r = plat_rename_swap(N, S);
        CK(r == -1 && is(S, "a", "old"), "lstat failing (side %d): %d, the old file stays", side, r);
        g_lstat_name = NULL; plat_swap_recover(S); CK(is_new(), "lstat failing (side %d): recovery ends at the new version", side);
    }
    wipe(); rmdir(t);
    printf("t_swap_tree: %d checks, %d failed\n", checks, failed); return failed != 0;
}
