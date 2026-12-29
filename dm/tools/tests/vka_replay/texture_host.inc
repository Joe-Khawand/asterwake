// External renderer services. An unexpected allocation or GPU operation fails the test.
_Atomic int vka_hang_declared;
_Thread_local int vka_scr_up;
_Atomic(VkCommandBuffer) vka_disp_pend;
uint64_t vka_disp_cleared;
int vka_gp_active;
void dm_guest_write_prep_register(void (*fn)(void *addr, size_t len)) {}
void mtl_pool_add(const void *mem, uint64_t size) { abort(); }
int nvn_dirty_bounds_since(const void *span, const void *addr, size_t len, uint64_t stamp, size_t *lo, size_t *hi) { return 0; }
void nvn_dirty_debug(const void *span, const void *addr, size_t len, uint64_t stamp, char *out, size_t n) { abort(); }
static int pool_busy;
int nvn_pool_try_use(void) {
    if (pool_busy) return 0;
    uses++;
    return 1;
}
void nvn_pool_use(int on) { uses += on ? 1 : -1; }
int nvn_sparse_any(const void *pool, uint64_t a, uint64_t n) { return 0; }
uint64_t nvn_sparse_buffer_run(uint64_t a, uint64_t n, uint64_t *physical) { abort(); }
uint64_t nvn_sparse_copy(const void *pool, void *dst, uint64_t a, uint64_t n) { abort(); }
uint64_t nvn_sparse_gen(void) { return generation; }
int nvn_sparse_mapped(const void *pool, uint64_t a, uint64_t n) { abort(); }
int nvn_sparse_protect_since(const void *pool, uint64_t a, uint64_t n, uint64_t gen) { abort(); }
int nvn_sparse_since(const void *pool, uint64_t a, uint64_t n, uint64_t gen, uint64_t stamp) { abort(); }
static int addr_queries;
static uint64_t addressable, addressable_bytes;
static uint8_t staging[1 << 20];
static int allow_scratch, fail_scratch;
static VkDeviceSize scratch_offset;
int vka_addr(uint64_t addr, uint64_t len, VkBuffer *buf, VkDeviceSize *off, VkDeviceAddress *bda) {
    addr_queries++;
    if (addr != addressable || len > addressable_bytes) return 0;
    *buf = (VkBuffer)2;
    *off = 0;
    assert(!bda);
    return 1;
}
uint64_t vka_addr_run(uint64_t addr, uint64_t len, VkBuffer *buf, VkDeviceSize *off) {
    if (addr < placed) return 0;
    uint64_t rest = 0x10000 - ((addr - guest_base) & 0xffff);
    return len < rest ? len : rest;
}
void vka_enc_sync(void) {}
uint64_t vka_fence_last(void) { return fence; }
static uint64_t queued = UINT64_MAX, prep = UINT64_MAX;
uint64_t vka_fence_queued(void) { return queued == UINT64_MAX ? fence : queued; }
uint64_t vka_fence_use(void) { return fence; }
void vka_gp_mark(VkCommandBuffer cb, const char *file, int line) {}
int vka_ind_watch(void) { return 0; }
void vka_late_host_tex(uint64_t serial, const void *mem, uint64_t size) {}
int vka_later_running(void) { return 0; }
void vka_mem_grew(uint64_t bytes) {}
uint32_t vka_mem_type(uint32_t bits, VkMemoryPropertyFlags want, VkMemoryPropertyFlags avoid) {
    assert(sparse_device && bits == 1); return 0;
}
int vka_nan_on(void) { return 0; }
int vka_ok(void) { return 1; }
void vka_pso_kept_every(uint64_t ns) {}
void vka_qtrace(int kind, uint64_t q, uint64_t fence, uint64_t x, uint32_t a, uint32_t b, uint32_t c, uint32_t d, const volatile void *w) {}
static int pruning;
static void *expect_retire;
static uint64_t retired_at;
void vka_retire(uint64_t submit, void (*fn)(void *), void *arg) {
    if (pruning) {
        vka_img *im = arg;
        assert(fn == img_retired && !im->refs && !im->live_ix && !map_get(im->serial));
        return;
    }
    assert(arg && arg == expect_retire && fn == img_retired);
    retired_at = submit;
    expect_retire = NULL;
}
void vka_rp_image_move(void) {}
uint64_t vka_rp_prep_fence(void) { return prep == UINT64_MAX ? fence : prep; }
int vka_scratch(VkDeviceSize n, VkDeviceSize align, vka_span *out) {
    assert(allow_scratch && n && n <= sizeof staging && align);
    if (fail_scratch) return 0;
    *out = (vka_span){.buf=(VkBuffer)1, .ptr=staging, .off=scratch_offset};
    return 1;
}
void vka_staging_gpu(uint64_t a, uint64_t n) { assert(a && n); }
void vka_late_gpu(uint64_t a, uint64_t n) { assert(a && n); }
void vka_rc_transfer(uint64_t a, uint64_t n) { abort(); }
int vka_texstats_on(void) { return 0; }
uint64_t vka_tick_done(void) { return done; }
uint64_t vka_tick_queued(void) { return fence; }
VkCommandBuffer vka_up_begin(void) { abort(); }
VkCommandBuffer vka_up_cur(VkCommandBuffer cb) { return cb; }
void vka_up_end(void) { abort(); }
int vka_up_on(void) { return 0; }
VkCommandBuffer vka_up_point(VkCommandBuffer cb) { return cb; }
void vka_up_throttle(void) {}
void vks_free(vks_img *s) { abort(); }
uint64_t vks_img_bytes(vks_img *s) { abort(); }
vks_img *vks_new(VkImage img, uint32_t type, uint32_t w, uint32_t h, uint32_t levels, uint32_t layers, uint32_t tw, uint32_t th, uint32_t tiled) {
    assert(sparse_device && !type && tw && th && tiled);
    return transient ? NULL : (vks_img *)img;
}
int vks_on(void) {
    return sparse_device;
}
void vks_stats(char *b, size_t n) {
    assert(sparse_device && n); *b = 0;
}
int vks_tile(vks_img *s, uint32_t lv, uint32_t ly, uint32_t tx, uint32_t ty, int want) { abort(); }
int vks_tile_bound(vks_img *s, uint32_t lv, uint32_t ly, uint32_t tx, uint32_t ty) { abort(); }
uint32_t vks_tiled(const vks_img *s) {
    assert(sparse_device && s); return 1;
}
uint64_t vks_va_free(void) { abort(); }
void vks_va_give(uint64_t bytes) {
    assert(sparse_device && bytes == actual);
}
int vks_va_take(uint64_t bytes) {
    assert(sparse_device && bytes == actual); reserved++; return 1;
}
vks_img *vks_zero(VkImage img, const VkMemoryRequirements *mr) { abort(); }
