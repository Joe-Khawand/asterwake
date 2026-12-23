// DM_VK_LATE_WRITE (diagnostic): buffer bytes that changed between the recording of the draw that reads them and the end of its GPU work.
// A copy of the bytes is kept per range and submission and compared once the fence is reached, before the game is told so: from then on a change is the game's right.
// What the GPU itself wrote is left out (256-byte blocks, for good once written), so what remains was written by the CPU while the GPU could still read it.
// It cannot tell whether the GPU read before or after the change. No Vulkan here: dm/tools/tests/late_write.c runs it alone.
#pragma once
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { LW_BLOCK = 256, LW_SEEN = 8192, LW_GPU_WORDS = 1 << 21, LW_MAX_BYTES = 64 << 20 };   // the GPU map: 2^27 blocks, 32 GiB of addresses before two share a bit
typedef struct lw_rec { struct lw_rec *next; uint64_t addr, key, frame, fence, ns; uint32_t n; int st, binding; uint8_t data[]; } lw_rec;
typedef int (*lw_read)(uint64_t addr, void *out, size_t n);
typedef void (*lw_hit)(const lw_rec *r, uint32_t off, uint32_t was, uint32_t now, uint32_t words);   // off: the first changed word (bytes); words: how many changed
static struct {
    lw_rec *open;   // this submission's (recording thread only, with seen and sub)
    struct { uint64_t addr, sub; uint32_t n; } seen[LW_SEEN]; uint64_t sub;
    pthread_mutex_t mu; lw_rec *head, **tail;
    _Atomic uint64_t gpu[LW_GPU_WORDS];
    _Atomic uint64_t held, ranges, bytes, dropped, changed, unread;
} LW = {.sub = 1, .mu = PTHREAD_MUTEX_INITIALIZER, .tail = &LW.head};

static inline void lw_gpu(uint64_t addr, uint64_t n) {   // the GPU writes [addr, addr + n)
    if (!n) return;
    for (uint64_t b = addr / LW_BLOCK, e = (addr + n - 1) / LW_BLOCK; b <= e; b++) atomic_fetch_or_explicit(&LW.gpu[b / 64 % LW_GPU_WORDS], 1ull << b % 64, memory_order_relaxed);
}
static inline int lw_is_gpu(uint64_t addr) { uint64_t b = addr / LW_BLOCK; return atomic_load_explicit(&LW.gpu[b / 64 % LW_GPU_WORDS], memory_order_relaxed) >> b % 64 & 1; }
static inline void lw_note(uint64_t addr, uint64_t size, uint32_t max, uint64_t key, int st, int binding, uint64_t frame, uint64_t ns, lw_read rd) {
    uint32_t n = (uint32_t)(size && size < max ? size : max) & ~3u, i = (uint32_t)((addr ^ addr >> 13) / 16 % LW_SEEN);
    if (!addr || !n || (LW.seen[i].addr == addr && LW.seen[i].sub == LW.sub && LW.seen[i].n >= n)) return;   // (its first bytes in this submission are the ones to keep)
    LW.seen[i].addr = addr; LW.seen[i].sub = LW.sub; LW.seen[i].n = n;
    lw_rec *r = atomic_load(&LW.held) + n > LW_MAX_BYTES ? NULL : malloc(sizeof *r + n);
    if (!r) { atomic_fetch_add(&LW.dropped, 1); return; }
    *r = (lw_rec){LW.open, addr, key, frame, 0, ns, n, st, binding};   // before the copy: the assignment may also write the padding at its end, where data starts
    if (!rd(addr, r->data, n)) { free(r); atomic_fetch_add(&LW.unread, 1); return; }
    LW.open = r; atomic_fetch_add(&LW.held, n);
}
static inline void lw_commit(uint64_t fence) {
    lw_rec *r = LW.open, *last = r; LW.open = NULL; LW.sub++;
    if (!r) return;
    for (lw_rec *q = r; q; last = q, q = q->next) q->fence = fence;
    pthread_mutex_lock(&LW.mu); *LW.tail = r; LW.tail = &last->next; pthread_mutex_unlock(&LW.mu);
}
static inline void lw_check(uint64_t done, lw_read rd, lw_hit hit) {   // every fence up to done is reached and not published yet
    for (;;) {
        pthread_mutex_lock(&LW.mu); lw_rec *r = LW.head;
        if (r && r->fence <= done) { LW.head = r->next; if (!LW.head) LW.tail = &LW.head; } else r = NULL;
        pthread_mutex_unlock(&LW.mu);
        if (!r) return;
        uint8_t *now = malloc(r->n);
        if (!now || !rd(r->addr, now, r->n)) atomic_fetch_add(&LW.unread, 1);
        else if (memcmp(now, r->data, r->n)) {
            uint32_t words = 0, at = 0, a, b;
            for (uint32_t o = 0; o < r->n; o += 4) if (memcmp(now + o, r->data + o, 4) && !lw_is_gpu(r->addr + o) && !words++) at = o;
            if (words) { atomic_fetch_add(&LW.changed, 1); memcpy(&a, r->data + at, 4); memcpy(&b, now + at, 4); hit(r, at, a, b, words); }
        }
        atomic_fetch_add(&LW.ranges, 1); atomic_fetch_add(&LW.bytes, r->n); atomic_fetch_sub(&LW.held, r->n);
        free(now); free(r);
    }
}
