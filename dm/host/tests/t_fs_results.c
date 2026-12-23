// The result codes of the file calls: a game tells "not found", "exists" and "not empty" apart, and a call the console refuses must not be done, or counted as a failed save write.
// Expected values are the fs module's (2) documented descriptions, written out here
#include <dirent.h>
#include <errno.h>
#include <stddef.h>
static int g_reads, g_fail_at;   // the g_fail_at-th readdir answers NULL with EIO, as a folder on a failing card does; 0: none
static struct dirent *t_readdir(DIR *d) { if (++g_reads == g_fail_at) { errno = EIO; return NULL; } return readdir(d); }
#define readdir t_readdir
#include "../hle_fs.c"
#undef readdir
struct dm_flags g_flag; uint64_t g_t0_ns; uint64_t now_ns(void) { return 0; }
void dm_guest_write_prepare(void *a, size_t n) { (void)a; (void)n; }
extern int g_nfail;
static int checks, fails;
#define CHECK(c, text) do { checks++; int ok_ = !!(c); fails += !ok_; printf("%s %s\n", ok_ ? "PASS" : "FAIL", text); } while (0)
#define IS(call, desc) do { Result r_ = (call); checks++; int ok_ = r_ == ((desc) ? (2u | (desc) << 9) : 0u); fails += !ok_; printf("%s %s = 2-%u%s", ok_ ? "PASS" : "FAIL", #call, (unsigned)(desc), ok_ ? "\n" : ""); if (!ok_) printf(", got %#x\n", r_); } while (0)
enum { OK = 0, NOT_FOUND = 1, EXISTS = 2, NOT_EMPTY = 8, RANGE = 3005, NULL_ARG = 6063, BAD_MODE = 6072, NEEDS_APPEND = 6201, NO_READ = 6202, NO_WRITE = 6203 };

int main(void) {
    char root[1024], save[1100]; const char *tmp = getenv("TMPDIR");
    snprintf(root, sizeof root, "%s/t_fs_results.XXXXXX", tmp ? tmp : "/private/tmp");
    if (!mkdtemp(root)) { perror("mkdtemp"); return 2; }
    snprintf(save, sizeof save, "%s/save", root); mkdir(save, 0755);
    setenv("DM_SAVE", save, 1); unsetenv("DM_TEST_FS_FAIL");
    IS(h_fs_MountSave("s", NULL), OK);
    uint64_t h = 0; char b[32] = "abcdefgh"; size_t got = 99; int64_t n = 0; int32_t type = -1;

    IS(h_fs_CreateFile("s:/f", 8), OK); IS(h_fs_CreateFile("s:/g", -1), RANGE); IS(h_fs_GetEntryType(&type, "s:/g"), NOT_FOUND);
    IS(h_fs_CreateDirectory("s:/d"), OK); IS(h_fs_CreateFile("s:/d/in", 0), OK);
    IS(h_fs_DeleteDir("s:/d"), NOT_EMPTY);

    // a rename of the other kind finds nothing, and leaves the entry where it was
    IS(h_fs_RenameFile("s:/d", "s:/d2"), NOT_FOUND); IS(h_fs_RenameDir("s:/f", "s:/f2"), NOT_FOUND);
    IS(h_fs_GetEntryType(&type, "s:/d"), OK); IS(h_fs_GetEntryType(&type, "s:/f"), OK);
    IS(h_fs_RenameFile("s:/none", "s:/f2"), NOT_FOUND); IS(h_fs_RenameFile("s:/f", "s:/d"), EXISTS);
    IS(h_fs_RenameFile("s:/f", "s:/f2"), OK); IS(h_fs_RenameFile("s:/f2", "s:/f"), OK);
    IS(h_fs_RenameDir("s:/d", "s:/d2"), OK); IS(h_fs_RenameDir("s:/d2", "s:/d"), OK);

    IS(h_fs_OpenFile(&h, "s:/f", 0), BAD_MODE); IS(h_fs_OpenFile(&h, "s:/f", MODE_APPEND), BAD_MODE);
    IS(h_fs_OpenDirectory(&h, "s:/d", 0), BAD_MODE); IS(h_fs_OpenFile(&h, "s:/d", MODE_READ), NOT_FOUND); IS(h_fs_OpenFile(&h, "s:/d", MODE_WRITE), NOT_FOUND);

    IS(h_fs_OpenFile(&h, "s:/f", MODE_READ), OK);
    IS(h_fs_WriteFile(h, 0, b, 1, NULL), NO_WRITE); IS(h_fs_SetFileSize(h, 4), NO_WRITE);
    IS(h_fs_ReadFile(&got, h, -1, b, 1), RANGE); IS(h_fs_ReadFile(&got, h, 0, NULL, 1), NULL_ARG); IS(h_fs_ReadFile(&got, h, 0, b, SIZE_MAX), RANGE);
    IS(h_fs_ReadFile(&got, h, 9, b, 1), RANGE); IS(h_fs_ReadFileExact(h, 4, b, 8), RANGE);
    IS(h_fs_ReadFile(&got, h, 8, b, 1), OK); CHECK(got == 0, "a read at the end of the file gives 0 bytes");
    IS(h_fs_ReadFile(&got, h, 4, b, 8), OK); CHECK(got == 4, "a read across the end gives what is there");
    IS(h_fs_ReadFile(&got, h, 99, NULL, 0), OK); CHECK(got == 0, "a read of nothing succeeds anywhere");
    h_fs_CloseFile(h);

    IS(h_fs_OpenFile(&h, "s:/f", MODE_WRITE), OK);
    IS(h_fs_ReadFile(&got, h, 0, b, 1), NO_READ);
    IS(h_fs_WriteFile(h, 0, b, 8, NULL), OK); IS(h_fs_WriteFile(h, 4, b, 5, NULL), NEEDS_APPEND);
    IS(h_fs_WriteFile(h, -1, b, 1, NULL), RANGE); IS(h_fs_WriteFile(h, 0, NULL, 1, NULL), NULL_ARG); IS(h_fs_WriteFile(h, 0, NULL, 0, NULL), OK);
    IS(h_fs_SetFileSize(h, -1), RANGE);
    IS(h_fs_GetFileSize(&n, h), OK); CHECK(n == 8, "a refused write leaves the size alone");
    IS(h_fs_SetFileSize(h, 9), OK); IS(h_fs_WriteFile(h, 4, b, 5, NULL), OK);
    h_fs_CloseFile(h);
    IS(h_fs_OpenFile(&h, "s:/f", MODE_WRITE | MODE_APPEND), OK); IS(h_fs_WriteFile(h, 9, b, 3, NULL), OK); h_fs_CloseFile(h);

    // calls that take a handle the SDK would read as its own object: nothing is left to download, and a file has its times
    uint8_t info[0x40]; memset(info, 0xaa, sizeof info); int64_t range[2] = {5, 5}, times[4] = {0}; int rate = -1; static const uint8_t zero[0x40];
    IS(h_fs_OpenFile(&h, "s:/f", MODE_READ), OK);
    IS(h_fs_QueryRange(info, h, 0, 8), OK); CHECK(!memcmp(info, zero, sizeof info), "a plain file's range: no key, no speed emulation");
    IS(h_fs_InvalidateCache(h), OK);
    IS(h_fs_UnpreparedRange(range, h), OK); CHECK(!range[0] && !range[1], "no part of a file is missing");
    IS(h_fs_LazyLoadRate(&rate, h, 0), OK); CHECK(rate == 100, "a file is all there");
    h_fs_CloseFile(h);
    IS(h_fs_FileTimeStamp(times, "s:/f"), OK); CHECK(times[0] > 1700000000 && times[1] >= times[0] && times[2] > 1700000000, "created, modified and read times in seconds");
    IS(h_fs_FileTimeStamp(times, "s:/none"), NOT_FOUND); IS(h_fs_FileTimeStamp(times, "s:/d"), NOT_FOUND);

    IS(h_fs_DeleteSaveId(1), 1002); IS(h_fs_DeleteSaveIdIn(1, 1), 1002); IS(h_fs_FileTimeStamp(times, "s:/f"), OK);

    IS(h_fs_Commit("s"), OK); CHECK(g_nfail == 0, "a refused call is no failed save write: the save commits");

    // a commit is on the storage only when every folder was read to its end, whichever read fails
    g_reads = g_fail_at = 0; CHECK(!sync_tree(save) && g_reads > 4, "a save that can be read is synced"); int all = g_reads, caught = 0;
    for (int k = 1; k <= all; k++) { g_reads = 0; g_fail_at = k; errno = 0; caught += sync_tree(save) == -1 && errno == EIO; }
    g_fail_at = 0; CHECK(caught == all, "a folder that cannot be read to its end is no finished sync, and says why");

    char cmd[1200]; snprintf(cmd, sizeof cmd, "rm -rf '%s'", root); system(cmd);
    printf("%d checks, %d failed\n", checks, fails); return !!fails;
}
