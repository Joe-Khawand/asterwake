// Include the entire unit to exercise its private state transitions as well
// as its public entry points. The device, memory pools and clock belong to the test.
#include "fixture.h"
#ifdef __APPLE__
#define RUSAGE_THREAD RUSAGE_SELF
#endif
static int dirty_upload;
#undef DM_GAME_TEX_DIRTY_UPLOAD
#define DM_GAME_TEX_DIRTY_UPLOAD dirty_upload
#include <fcntl.h>
#include <unistd.h>
static int available_mb = 1200;
static int proc_open(const char *path, int flags, ...) {
    if (strcmp(path, "/proc/meminfo")) return -1;
    int fd[2];
    assert(!pipe(fd));
    assert(dprintf(fd[1], "MemTotal: 8388608 kB\nMemAvailable: %d kB\n", available_mb * 1024) > 0);
    close(fd[1]);
    return fd[0];
}
#include "../../../gfx/tex/nvn_deswizzle.h"
static _Atomic int visits[8];
static int upload_rows(const nvn_texdesc *desc, unsigned level, unsigned layer, const void *source,
                       void *dest, size_t pitch, uint32_t y0, uint32_t y1) {
    if (desc) return nvn_deswizzle_rows(desc, level, layer, source, dest, pitch, y0, y1);
    assert(y0 < 8);
    visits[y0]++;
    return 0;
}
#define nvn_deswizzle_rows upload_rows
#define open proc_open
// The renderer passes const image pointers to two cache helpers.
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wincompatible-pointer-types-discards-qualifiers"
#include "vka_tex.c"
#pragma clang diagnostic pop
#undef open
#undef nvn_deswizzle_rows

static int nvn2, flushed, test_dirty, tracked = 1, unmapped;
static uint64_t frame = 42, fence = 100, test_time = 20;
int vka_direct_pools = 1;
static uint64_t done, generation = 1;
uint64_t vka_done(void) { return done; }
size_t nvn_dirty_block_bytes(void) { return 0; }
uint64_t nvn_dirty_now(void) { return generation; }
int nvn_dirty_since_span(const void *span, const void *p, size_t len, uint64_t stamp) { return nvn_dirty_since(p, len, stamp); }
uint64_t vka_frame(void) { return frame; }
uint64_t vka_rp_fence(void) { return fence; }
static unsigned test_pool_flags;
int vka_nvn2(void) { return nvn2; }
uint64_t now_ns(void) { return test_time; }
uint64_t vka_mem_placed_nolock(void) { return 0; }
uint64_t vka_fileback_bytes(void) { return 0; }
void vka_scratch_pressure(int pressed, uint64_t quiet_frame) {}
uint64_t vka_fp_host(const char *who) { return 0; }
void nvn_dirty_protect(const void *p, size_t len) {}
uint64_t dm_guest_unmapped(uintptr_t addr, size_t len) { return unmapped; }
int nvn_flushed(const void *p, uint64_t size) { return flushed; }
uint64_t nvn_pool_fin(void) { return 1; }
uint64_t nvn_pool_live(const void *pool, unsigned *flags, int *sparse) {
    if (flags) *flags = test_pool_flags;
    if (sparse) *sparse = 0;
    return 1;
}
const void *nvn_dirty_span(const void *p, size_t size) { return tracked ? p : NULL; }
int nvn_dirty_since(const void *addr, size_t len, uint64_t stamp) { return test_dirty; }
uint64_t dm_guest_read_mapped(void *dst, uintptr_t addr, size_t len) {
    if (unmapped) { memset(dst, 0, len); return len; }
    memcpy(dst, (const void *)addr, len);
    return 0;
}
static void format_properties(VkPhysicalDevice pd, VkFormat format, VkFormatProperties *out) {
    *out = (VkFormatProperties){.optimalTilingFeatures=VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT | VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT};
}

#include "cpu.inc"
#include "wide.inc"
#include "history.inc"

int main(int argc, char **argv) {
    assert(argc >= 2);
    vk.vkGetPhysicalDeviceFormatProperties = format_properties;
    if (!strcmp(argv[1], "storage")) { assert(argc == 3); storage_test(atoi(argv[2])); }
    else if (!strcmp(argv[1], "flush")) flush_test();
    else if (!strcmp(argv[1], "wide")) { assert(argc == 3); wide_test(argv[2]); }
    else if (!strcmp(argv[1], "saver_returns")) saver_returns();
    else if (!strcmp(argv[1], "atlas_load")) atlas_load();
    else if (!strcmp(argv[1], "parked_slot")) parked_slot();
    else if (!strcmp(argv[1], "gpu_regret")) gpu_regret();
    else if (!strcmp(argv[1], "keep_windows")) keep_windows();
    else if (!strcmp(argv[1], "batch_claims")) batch_claims();
    else abort();
}
