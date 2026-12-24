// Which shader parts loaded ahead (DM_VK_PARTS, vka_pso.c la_one) a live program of the game still names. The game deletes an area's programs when it leaves the area; their
// parts stayed in memory for the whole run (Ocarina of Time, 12 minutes: 7,024 parts, 8 of them ever joined). A program without a live user for keep_ns lets go of its
// parts, and a part no program holds is the caller's to destroy: it is in the store, so the program's next creation loads it again. Only parts loaded for a program are in
// here, never one compiled in play. Plain C, no Vulkan and no locks (one thread, vk-pslib), so the unit test (dm/host/tests/t_android_partslive.c) feeds it
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { VKPL_BUCKETS = 4096 };   // chains: a game has some thousand programs at once
typedef struct vkpl_part { struct vkpl_part *next; void *lib; void *key; uint64_t h; int kind; uint32_t refs, raw; } vkpl_part;   // key, h: the caller's map entry; raw: its bytes in the budget
typedef struct vkpl_prog { struct vkpl_prog *next; uint64_t k[5]; uint32_t live; uint64_t dead_ns; vkpl_part *part[2]; } vkpl_prog;
typedef struct vkpl_ser { struct vkpl_ser *next; uint64_t serial; vkpl_prog *p; } vkpl_ser;
typedef struct { vkpl_part *part[VKPL_BUCKETS]; vkpl_prog *prog[VKPL_BUCKETS]; vkpl_ser *ser[VKPL_BUCKETS]; uint32_t nprog, npart, ndead; } vkpl_state;

static inline uint32_t vkpl_b(uint64_t v) { return (uint32_t)((v * 0x9E3779B97F4A7C15ull) >> 52); }
static inline uint32_t vkpl_pb(const uint64_t k[5]) { uint64_t h = 0; for (int i = 0; i < 5; i++) h = (h ^ k[i]) * 0x100000001B3ull + 0x9E3779B97F4A7C15ull; return vkpl_b(h); }
static inline int vkpl_user(vkpl_state *s, uint64_t serial, vkpl_prog *p) {   // 0 = out of memory: not noted
    vkpl_ser *e = (vkpl_ser *)malloc(sizeof *e); if (!e) return 0;
    uint32_t b = vkpl_b(serial); *e = (vkpl_ser){s->ser[b], serial, p}; s->ser[b] = e;
    if (!p->live++ && p->dead_ns) { p->dead_ns = 0; s->ndead--; }
    return 1;
}
// The game made a program (serial) of these stages: 1 = its parts are held already, nothing to load
static inline int vkpl_again(vkpl_state *s, uint64_t serial, const uint64_t k[5]) {
    for (vkpl_prog *p = s->prog[vkpl_pb(k)]; p; p = p->next) if (!memcmp(p->k, k, sizeof p->k)) return vkpl_user(s, serial, p);
    return 0;
}
// A program whose parts were just loaded; vkpl_hold then gives it each part. NULL = out of memory (its parts then stay for the run)
static inline vkpl_prog *vkpl_add(vkpl_state *s, uint64_t serial, const uint64_t k[5]) {
    vkpl_prog *p = (vkpl_prog *)calloc(1, sizeof *p); if (!p) return NULL;
    memcpy(p->k, k, sizeof p->k);
    if (!vkpl_user(s, serial, p)) { free(p); return NULL; }
    uint32_t b = vkpl_pb(k); p->next = s->prog[b]; s->prog[b] = p; s->nprog++;
    return p;
}
// p uses the part lib. fresh: loaded for it just now; else it counts only if it is in here already (one compiled in play is not: it stays)
static inline void vkpl_hold(vkpl_state *s, vkpl_prog *p, int slot, void *lib, int fresh, int kind, const void *key, size_t klen, uint64_t h, uint32_t raw) {
    uint32_t b = vkpl_b((uint64_t)(uintptr_t)lib); vkpl_part *q = s->part[b];
    while (q && q->lib != lib) q = q->next;
    if (!q) {
        if (!fresh || !(q = (vkpl_part *)malloc(sizeof *q))) return;
        void *kc = malloc(klen); if (!kc) { free(q); return; }
        memcpy(kc, key, klen);
        *q = (vkpl_part){s->part[b], lib, kc, h, kind, 0, raw}; s->part[b] = q; s->npart++;
    }
    q->refs++; p->part[slot] = q;
}
// The game deleted the program (or gave it other shaders); an unknown serial is one whose parts were never loaded ahead
static inline void vkpl_gone(vkpl_state *s, uint64_t serial, uint64_t now_ns) {
    for (vkpl_ser **e = &s->ser[vkpl_b(serial)]; *e; e = &(*e)->next) if ((*e)->serial == serial) {
        vkpl_ser *d = *e; *e = d->next;
        if (!--d->p->live) { d->p->dead_ns = now_ns ? now_ns : 1; s->ndead++; }
        free(d); return;
    }
}
// Programs without a live user for keep_ns are forgotten; the parts none holds any more come back as a list, out of the state: the caller's (vkpl_free each)
static inline vkpl_part *vkpl_sweep(vkpl_state *s, uint64_t now_ns, uint64_t keep_ns) {
    vkpl_part *out = NULL;
    if (!s->ndead) return NULL;
    for (uint32_t b = 0; b < VKPL_BUCKETS; b++) for (vkpl_prog **pp = &s->prog[b]; *pp;) {
        vkpl_prog *p = *pp;
        if (!p->dead_ns || now_ns < p->dead_ns || now_ns - p->dead_ns < keep_ns) { pp = &p->next; continue; }
        *pp = p->next; s->nprog--; s->ndead--;
        for (int i = 0; i < 2; i++) if (p->part[i] && !--p->part[i]->refs) {
            vkpl_part **q = &s->part[vkpl_b((uint64_t)(uintptr_t)p->part[i]->lib)]; while (*q != p->part[i]) q = &(*q)->next;
            *q = p->part[i]->next; p->part[i]->next = out; out = p->part[i]; s->npart--;
        }
        free(p);
    }
    return out;
}
static inline void vkpl_free(vkpl_part *q) { free(q->key); free(q); }
