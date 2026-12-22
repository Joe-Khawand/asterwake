// Recording/submission side only. Never wait for placement from a replay worker.
// A byte becomes known only through an inline push in this command stream.
// A deferred push is an invalidation here. Its source belongs to replay.
#pragma once
#include <string.h>
typedef struct {
    uint8_t bytes[sizeof(((nvn_push *)0)->compute)], known[sizeof(((nvn_push *)0)->compute)];
} push_demand;
static inline void push_demand_write(push_demand *p, unsigned cs, unsigned off, unsigned size, const void *data) {
    if (!cs) return;
    unsigned n = size & ~NVN_PUSH_DEFERRED;
    if (!nvn_push_valid(cs, off, n)) { memset(p->known, 0, sizeof p->known); return; }
    int available = data && !(size & NVN_PUSH_DEFERRED);
    memset(p->known + off, available, n);
    if (available) memcpy(p->bytes + off, data, n);
}
static inline void push_demand_visit(const push_demand *p, const dmsh_vk_entry *e, const dmsh_vk_bind *bs,
                                     unsigned gen, void (*need)(uint64_t)) {
    if (!e || !bs || e->stage != DMSH_VK_STAGE_CS) return;
    for (unsigned i = 0; i < e->bind_count; i++) {
        const dmsh_vk_bind *b = &bs[i];
        if (b->kind != DMSH_VK_KIND_SBUF_UBO || b->desc != VK_DESCRIPTOR_TYPE_STORAGE_BUFFER ||
            b->set != DMSH_VK_SET_DRAW || b->reg != DMSH_PUSH_BANK - 3 || (b->flags & DMSH_VK_BF_NOSLOT)) continue;
        uint64_t known, addr;
        if (b->off > sizeof p->bytes - sizeof addr) continue;
        memcpy(&known, p->known + b->off, sizeof known);
        if (known != UINT64_C(0x0101010101010101)) continue;
        memcpy(&addr, p->bytes + b->off, sizeof addr);
        if (!addr) continue;
        // A previous placement can wait while the shader layer changes.
        if (gen != vka_layer_gen()) return;
        need(addr);
    }
}
