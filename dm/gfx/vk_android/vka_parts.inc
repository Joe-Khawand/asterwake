// ---------- Shader parts made before play (DM_VK_PARTS) ----------
// DM_VK_PARTS=1 (restart, 0; the app sets it with Turnip, RendererEnv.java): both shader parts (graphics pipeline libraries) of every vertex and fragment pair the game's files name are compiled
// before the first play and kept on disk, and a draw whose pipeline is new takes them from there: read, unpacked and joined, no shader compiled. A part does not depend on
// target formats, blending, depth or culling, so a pair needs one set of parts however many pipelines the game makes from it.
//   Pairs: source-programs.tsv beside the shader library (shader_split.py: the pairs of the game's shader files; where the files name none, every pair that fits,
//   that is, whose pixel shader reads only what the vertex shader writes: fitting_pairs, at most 20,000).
//   State: what a part does depend on (vkla_pre, vkla_fs: vka_libsahead.h) is taken from earlier runs' recipes, else the plain one, for both depth conventions, since the
//   game chooses that only when it runs. In 4,806 recorded pipelines of Ocarina of Time and 4,266 of Kirby Air Riders the plain state is right for 99.9 % and 100 % of the
//   fragment shaders and 80 % and 100 % of the vertex shaders; the others compile as before (integer vertex formats without DM_VK_VIN_RAW).
//   Parts, not pairs, are stored: the part of the stage whose bindings come first depends on its own bindings alone, the other's on the pair's binding layout, and most pairs of one shader have the
//   same (part_layout_of; both on the pair's with another driver than Turnip). A pair whose parts other pairs have
//   costs nothing, listed or not (Monster Hunter Rise: 102,345 pairs of 20,617 vertex and 21,475 fragment shaders).
//   Files: <cache>.parts holds the blobs (vkGetPipelineCacheData of a cache with that part alone, deflated), <cache>.parts.idx one ptrec a part, written after its
//   blob: a stop at any moment loses only the parts in work, and the next pass goes on after them. The id is only where to look: the driver takes a blob by its own key, so a
//   wrong one is a miss, never a wrong shader. A start reads the index only (40 bytes a part).
//   <cache>.parts.set: the switches they were made with that change what the driver compiles (vka_buildset.h), and which parts have their own layout. A start with others says so and marks the parts' record open, so the
//   pass runs again; it then tries each stored part in the driver, compiling nothing, and makes only those that no longer fit.
//   <cache>.parts.tried, only while that pass is not through: its settings and the ids it has found right or made, so a pass that was stopped goes on after them.
//   The pass (nxhost_vk_prepare_parts) runs in the import process after the compute pass, with the same crash record and result codes.
#include <sched.h>
#include <sys/statvfs.h>
#include <zlib.h>
enum { PT_MB = 4096, PT_FREE_MB = 2048, PT_WINDOW_NS = 16000000, PT_NEED = 3,   // PT_NEED: parts a pair can need
       PT_OPEN = (VKPB_MAX - 2 * VKPG_CAP_MAX) / 2, PT_AHEAD = PT_OPEN / 2 };   // PT_OPEN: pairs the crash record names beside those being made; a new record is written once fewer than PT_AHEAD of them are left
typedef struct { uint64_t id, off, sum, check; uint32_t len, raw; } ptrec;   // len 0: the driver made none (not tried again); check 0: to be made by this pass
typedef struct { uint64_t vs, fs; } ptpair;
static ptrec *g_pt; static uint32_t g_pt_n, *g_pt_slot, g_pt_cap;   // the index and its hash slots (i + 1); not changed while a game runs
static _Atomic uint32_t g_pt_disk;   // records in the file
static int g_pt_fd = -1, g_pt_ix = -1; static _Atomic uint64_t g_pt_end; static pthread_mutex_t g_pt_mu = PTHREAD_MUTEX_INITIALIZER;
static _Atomic uint64_t g_pt_loads, g_pt_other, g_pt_bad, g_pt_ns, g_pt_read_ns, g_pt_max, g_pt_raw;   // loads that gave both parts, that did not (another state), damaged blobs, their time (read: without the driver's)

static int parts_on(void) { static _Atomic int v = -1; int r = atomic_load(&v); if (r < 0) { r = VKA_ENV("DM_VK_PARTS", 0) != 0; atomic_store(&v, r); } return r; }
#include "vka_partid.h"
// Both the pass and a load use the shader's canonical name, its part layout, the state and the module choices made by pstate_fill.
static uint64_t pt_id(vka_shader *const pair[2], uint64_t layout, const vka_gkey *k, int fs, uint8_t picked) {
    const vka_shader *sh = pair[fs]; uint64_t key = sh->key, content = sh->chash; vka_shader_same(&key, &content);
    int slot = fs ? vka_memu_fragment_slot(pair[0], pair[1]) : 0;   // a mesh draw's primitive number
    return vkpt_id(key, content, layout, k, fs, slot, !V.clip_ctl && (sh->e->flags & DMSH_VK_F_GL_DEPTH), picked);
}
// Only before a build (preparation and loading ahead). A draw already has P->picked. Ordinary keys need no modules to decide.
static int pt_pick(vka_shader *const sh[VKA_NSTAGE], const vka_layout *lay, const vka_gkey *k, int fs, uint8_t *picked) {
    *picked = 0;
    if (fs ? k->samples <= 1 && !(k->a2c & 1) && !k->alpha_func : !k->vp_swz) return 1;
    pstate *P = calloc(1, sizeof *P);
    int ok = P && pstate_fill(P, sh, lay, k);
    if (ok) *picked = P->picked[fs];
    pstate_free(P);
    return ok;
}
static uint32_t *pt_find(uint64_t id) {   // the part's slot, or the free one it would take
    uint32_t s = (uint32_t)(id ^ id >> 32) & (g_pt_cap - 1);
    while (g_pt_slot[s] && g_pt[g_pt_slot[s] - 1].id != id) s = (s + 1) & (g_pt_cap - 1);
    return &g_pt_slot[s];
}
static uint64_t pt_check(const ptrec *r) { ptrec c = *r; c.check = 0; uint64_t h = vka_pw_fnv(&c, sizeof c, VKA_PW_FNV0); return h ? h : 1; }
static void pt_header(vkpt_hdr *h) {
    vkpt_header(h, V.props.pipelineCacheUUID, vkpt_tu_debug(getenv("TU_DEBUG")));   // (its compile options, not a library: ptrec.id)
}
static void pt_close(void) {
    if (g_pt_fd >= 0) close(g_pt_fd);
    if (g_pt_ix >= 0) close(g_pt_ix);
    free(g_pt); free(g_pt_slot); g_pt = NULL; g_pt_slot = NULL; g_pt_fd = g_pt_ix = -1; g_pt_end = 0; g_pt_n = 0; atomic_store(&g_pt_disk, 0);
}
// The index read (more: room for that many new parts, 0 = a game's start, which only reads). 0 = no usable store
static int pt_open(uint32_t more) {
    char path[1100], ix[1120]; vkpt_hdr want, h; struct stat st, bs;
    if (!g_pc_path[0] || !V.cache_ctl) return 0;
    snprintf(path, sizeof path, "%s.parts", g_pc_path); snprintf(ix, sizeof ix, "%s.idx", path);
    pt_header(&want); pt_close();
    int flags = more ? O_RDWR | O_CREAT | O_CLOEXEC : O_RDONLY | O_CLOEXEC;
    g_pt_fd = open(path, flags, 0644); g_pt_ix = open(ix, flags, 0644);
    if (g_pt_fd < 0 || g_pt_ix < 0 || fstat(g_pt_ix, &st) || fstat(g_pt_fd, &bs)) goto none;
    int same = pread(g_pt_ix, &h, sizeof h, 0) == sizeof h && !memcmp(&h, &want, sizeof h);
    if (!same && (!more || ftruncate(g_pt_ix, 0) || ftruncate(g_pt_fd, 0) || pwrite(g_pt_ix, &want, sizeof want, 0) != sizeof want)) goto none;
    uint32_t n = same ? (uint32_t)((st.st_size - sizeof h) / sizeof *g_pt) : 0, ok = 0;
    for (g_pt_cap = 256; g_pt_cap < 2 * (n + more); g_pt_cap *= 2) {}
    g_pt = calloc(n + more + 1, sizeof *g_pt); g_pt_slot = calloc(g_pt_cap, sizeof *g_pt_slot);
    if (!g_pt || !g_pt_slot || (n && pread(g_pt_ix, g_pt, n * sizeof *g_pt, sizeof h) != (ssize_t)(n * sizeof *g_pt))) goto none;
    for (; ok < n && g_pt[ok].check == pt_check(&g_pt[ok]) && g_pt[ok].off + g_pt[ok].len <= (same ? (uint64_t)bs.st_size : 0); ok++) {   // (up to the first record a stop cut short)
        *pt_find(g_pt[ok].id) = ok + 1;
        if (g_pt[ok].off + g_pt[ok].len > g_pt_end) g_pt_end = g_pt[ok].off + g_pt[ok].len;
    }
    if (more && ok < n && ftruncate(g_pt_ix, (off_t)(sizeof h + ok * sizeof *g_pt))) goto none;
    memset(g_pt + ok, 0, (n + more + 1 - ok) * sizeof *g_pt);
    g_pt_n = ok; atomic_store(&g_pt_disk, ok);
    VLOGQ(pso, "shader parts store: %u parts, %llu MiB on disk%s", ok, (unsigned long long)(g_pt_end >> 20), same ? "" : "; started again (none yet, or another driver or its options)");
    return 1;
none:
    pt_close();
    return 0;
}
static int pt_put(ptrec *r, const uint8_t *blob, uint32_t len, uint32_t raw) {   // r's blob, then its record
    pthread_mutex_lock(&g_pt_mu);
    ptrec w = {.id = r->id, .off = g_pt_end, .sum = vka_pw_fnv(blob, len, VKA_PW_FNV0), .len = len, .raw = raw}; w.check = pt_check(&w);
    uint32_t n = atomic_load(&g_pt_disk);
    int ok = (!len || pwrite(g_pt_fd, blob, len, (off_t)w.off) == (ssize_t)len) && pwrite(g_pt_ix, &w, sizeof w, (off_t)(sizeof(vkpt_hdr) + n * sizeof w)) == sizeof w;
    if (ok) { *r = w; g_pt_end += len; atomic_store(&g_pt_disk, n + 1); }
    pthread_mutex_unlock(&g_pt_mu);
    return ok;
}
// The order of the bindings for this run (vka_order_init, before the cache's files are open): 1 = the pixel shader's first. A store that holds parts of this driver keeps its own;
// a new one, or one that starts again, gets them first. So only the import process (vka_importing) starts with them first: a game played without a store keeps the order its
// driver cache was made in
static const char pt_pixel_first[] = "pixel bindings first\n", pt_free[] = "parts that fit every partner\n";
// Free parts only where vka_order_init takes them (the driver's descriptors have the sizes they need): elsewhere an older store keeps its order
int vka_parts_order(void) {   // 0 the vertex shader's first, 1 the pixel shader's, 2 parts that fit every partner (DM_VK_FREE_PARTS)
    const int fresh = !vka_importing ? 0 : VKA_ENV("DM_VK_FREE_PARTS", V.ssbo_units != 0) ? 2 : 1;
    char base[1024], path[1120], made[2048]; vkpt_hdr want, h; struct stat st; FILE *f;
    if (!parts_on()) return 0;
    pc_name(base, sizeof base); if (!base[0]) return 0;
    snprintf(path, sizeof path, "%s.parts.idx", base); if (!(f = fopen(path, "rb"))) return fresh;
    pt_header(&want);
    int holds = fread(&h, sizeof h, 1, f) == 1 && !memcmp(&h, &want, sizeof h) && !fstat(fileno(f), &st) && st.st_size >= (off_t)(sizeof h + sizeof(ptrec)); fclose(f);
    if (!holds || fresh == 2) return fresh;   // (a preparation makes the parts of an older order anew; until it has, a game plays with those: the .set file still names theirs)
    snprintf(path, sizeof path, "%s.parts.set", base); if (!(f = fopen(path, "r"))) return 0;
    made[fread(made, 1, sizeof made - 1, f)] = 0; fclose(f);
    return strstr(made, pt_free) ? 2 : strstr(made, pt_pixel_first) != NULL;
}
// The switches the store was made with against those in force: 1 = the same; both texts for the log
static size_t pt_set_now(char *b, size_t n) {
    static const char own[] = "vertex parts by their own bindings\n";   // (not a switch line: it is on without one, and a store from before it must be told apart)
    size_t m = vka_build_switches(b, n);
    if (pre_layout_on() && m + sizeof own <= n) { memcpy(b + m, own, sizeof own); m += sizeof own - 1; }
    if (vka_vs_base && m + sizeof pt_pixel_first <= n) { memcpy(b + m, pt_pixel_first, sizeof pt_pixel_first); m += sizeof pt_pixel_first - 1; }
    if (vka_free_parts && m + sizeof pt_free <= n) { memcpy(b + m, pt_free, sizeof pt_free); m += sizeof pt_free - 1; }
    // The same: rules of the build that are on without their switch (set, a switch is a line above)
    const struct { const char *key, *line; int on; } rule[] = {{"DM_VK_FS_NAN_ZERO", "colours under alpha 0 finite\n", 1},
        {"DM_VK_LOW_BITS", "integer results from constants\n", 1}, {"DM_VK_LOAD_SINK", "memory reads next to their uses\n", vka_load_sink_on()}};
    for (size_t i = 0; i < sizeof rule / sizeof *rule; i++) {
        size_t k = strlen(rule[i].line);
        if (!getenv(rule[i].key) && m + k < n && rule[i].on) { memcpy(b + m, rule[i].line, k + 1); m += k; }
    }
    return m;
}
static int pt_set_same(char *made, size_t nm, char *now, size_t nn) {
    char path[1120]; snprintf(path, sizeof path, "%s.parts.set", g_pc_path); made[0] = 0;
    pt_set_now(now, nn);
    FILE *f = fopen(path, "r"); if (f) { made[fread(made, 1, nm - 1, f)] = 0; fclose(f); }
    return !strcmp(made, now);
}
static int pt_set_save(void) {
    char path[1120], now[2048]; snprintf(path, sizeof path, "%s.parts.set", g_pc_path);
    return vka_cache_replace(path, now, pt_set_now(now, sizeof now));
}
// The parts this pass, or one stopped before it with the same settings, has tried or made: g_pt_tried by record. Written after the part's record, so a stop loses no more than the last ones
static uint8_t *g_pt_tried; static int g_pt_tfd = -1;
static uint32_t pt_tried_open(void) {   // the parts known; again after pt_compact, which numbers the records anew
    char path[1120], now[2048], was[2048]; uint64_t id[512]; ssize_t r; uint32_t n = 0; size_t m = pt_set_now(now, sizeof now - 1); now[m++] = 0;   // (its end: settings that only begin the same are others)
    snprintf(path, sizeof path, "%s.parts.tried", g_pc_path); free(g_pt_tried); g_pt_tried = calloc(g_pt_n + 1u, 1);
    if (g_pt_tfd >= 0) close(g_pt_tfd);
    g_pt_tfd = open(path, O_RDWR | O_CREAT | O_CLOEXEC, 0644);
    if (g_pt_tfd < 0 || !g_pt_tried) return 0;   // (every part is tried, as without the file)
    off_t at = (off_t)m;
    if (pread(g_pt_tfd, was, m, 0) != (ssize_t)m || memcmp(was, now, m)) { if (ftruncate(g_pt_tfd, 0) || pwrite(g_pt_tfd, now, m, 0) != (ssize_t)m) { close(g_pt_tfd); g_pt_tfd = -1; unlink(path); return 0; } }
    else while ((r = pread(g_pt_tfd, id, sizeof id, at)) >= (ssize_t)sizeof *id) {
        for (int i = 0; i < r / (ssize_t)sizeof *id; i++) { uint32_t s = *pt_find(id[i]); if (s && !g_pt_tried[s - 1]) { g_pt_tried[s - 1] = 1; n++; } }
        at += r / (ssize_t)sizeof *id * (ssize_t)sizeof *id;
    }
    lseek(g_pt_tfd, at, SEEK_SET);   // (over an id a stop cut short)
    return n;
}
static void pt_tried(uint64_t id) {
    pthread_mutex_lock(&g_pt_mu); if (g_pt_tfd >= 0 && write(g_pt_tfd, &id, sizeof id) != sizeof id) { close(g_pt_tfd); g_pt_tfd = -1; } pthread_mutex_unlock(&g_pt_mu);
}
static void pt_tried_close(int through) {
    char path[1120]; snprintf(path, sizeof path, "%s.parts.tried", g_pc_path);
    if (g_pt_tfd >= 0) close(g_pt_tfd);
    g_pt_tfd = -1; free(g_pt_tried); g_pt_tried = NULL; if (through) unlink(path);
}
static void pt_line(char *s) { for (; *s; s++) if (*s == '\n') *s = s[1] ? ' ' : 0; }   // a switch a line, as one line
static void pt_progress(uint32_t done, uint32_t n, uint32_t skipped);
static void pt_open_play(void) {
    char made[2048], now[2048];
    const char *base = getenv("DM_VK_IMPORT_PROGRESS"); char path[1100]; unsigned done = 0, all = 0, left = 0; FILE *f = NULL;
    if (!parts_on()) return;
    if (base && snprintf(path, sizeof path, "%s.parts", base) < (int)sizeof path) f = fopen(path, "r");
    int read = f && fscanf(f, "1 %*x %u %u %u", &done, &all, &left) >= 2 && all; if (f) fclose(f);
    if (!pt_open(0) || !g_pt_n) {   // (pt_compact stopped between its files, or they are gone: a record that says they were made would keep them from being made again)
        if (read && done >= all && left < all) { VRED("shader parts made before play: the store is empty, though its record says %u. The next preparation makes them again", all - left); pt_progress(0, all, 0); }
        return;
    }
    const int typed = vka_pass_typed(TYPED_PLAY), same = pt_set_same(made, sizeof made, now, sizeof now);
    if (same && typed) return;
    pt_line(made); pt_line(now);
    if (same) VLOG("shader parts before play: this game was prepared without the second versions for whole-number textures: the pass after this play makes those alone");
    else VRED("shader parts made before play: with other settings than this start's, so some are not found and are compiled during play. Made with: %s. Now: %s. The next preparation makes those again",
         made[0] ? made : "none", now[0] ? now : "none");
    // The record goes back to 0 of what the pass had (all its parts, which the store may not hold); one a pass has opened already says how far that pass is, and stays
    if (same) { if (!read || done >= all) pt_progress(read ? all : g_pt_n, (read ? all : g_pt_n) + 1, left); }   // (one step open: the pass counts what there is)
    else if (!read) pt_progress(0, g_pt_n, 0); else if (done >= all) pt_progress(0, all, 0);
}
static VkPipelineCache pt_cache(const ptrec *r) {   // the driver's cache of one stored part, VK_NULL_HANDLE when the blob is damaged
    uint8_t *z = malloc(r->len), *b = malloc(r->raw); uLongf raw = r->raw; VkPipelineCache c = VK_NULL_HANDLE; uint64_t t0 = now_ns();
    if (z && b && pread(g_pt_fd, z, r->len, (off_t)r->off) == (ssize_t)r->len && vka_pw_fnv(z, r->len, VKA_PW_FNV0) == r->sum && uncompress(b, &raw, z, r->len) == Z_OK && raw == r->raw) {
        VkPipelineCacheCreateInfo ci = {VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO, .initialDataSize = raw, .pInitialData = b};
        atomic_fetch_add(&g_pt_read_ns, now_ns() - t0); atomic_fetch_add(&g_pt_raw, raw);
        if (vk.vkCreatePipelineCache(V.dev, &ci, NULL, &c) != VK_SUCCESS) c = VK_NULL_HANDLE;
    }
    free(z); free(b);
    return c;
}

// The shader parts of P that are not made yet, from the store: 1 = both are there (in the part maps, as any other), 0 = not stored, of another state, or damaged; nothing is
// ever compiled here. frame: on the frame path, where the loads of one 16 ms window stop after DM_VK_PARTS_FRAME_MS (live, 8; 2 until 2026-12-26: Mario Kart World's first play then left out 181 draws of 98
// pipelines, 27 ms of work in all); the draws past that take the background thread, which loads theirs
static pthread_once_t g_pt_open = PTHREAD_ONCE_INIT;
static int parts_has(vka_shader *const sh[VKA_NSTAGE], const vka_layout *lay, const vka_gkey *k) {   // sh's pixel part is in the store
    if (!parts_on()) return 0;
    pthread_once(&g_pt_open, pt_open_play);
    uint8_t twins;
    if (!g_pt_n || !sh[1]->chash || !pt_pick(sh, lay, k, 1, &twins)) return 0;
    const uint32_t slot = *pt_find(pt_id(sh, part_layout_of(sh, lay, 1).id, k, 1, twins)); return slot && g_pt[slot - 1].len;
}
static int parts_load(pstate *P, const vka_gkey *k, gpl_parts *G, int frame) {
    static uint64_t window, spent;   // (the frame path is one thread)
    const int more = P->sh[2] || P->sh[3] || P->sh[4];   // geometry or tessellation: the preparation knows no such sets of stages, but the pixel shader's part fits them too (vs_units)
    if (!parts_on() || !P->sh[0] || (more && !vka_free_parts)) return 0;
    pthread_once(&g_pt_open, pt_open_play);
    if (!g_pt_n) return 0;
    const ptrec *r[2] = {0}; int have = gpl_made(G), n = 0;
    if (more && frame && !(have & 1)) return 0;
    for (int i = more; i < 2; i++) if (P->sh[i] && !(have >> i & 1)) {   // (depth only: no pixel shader, its part is the driver's own empty one)
        const vka_shader *s = P->sh[i]; uint32_t slot = s->chash ? *pt_find(pt_id(P->sh, i ? P->fs_lay.id : P->pre_lay.id, k, i, P->picked[i])) : 0;
        if (slot && g_pt[slot - 1].len) { r[i] = &g_pt[slot - 1]; n++; }
        else if (frame) { atomic_fetch_add(&g_late[LATE_ABSENT], 1); return 0; }   // (one part must be compiled: the background thread takes the other from here)
    }
    if (!n && (have == 3 || more || P->sh[1] || !(have & 1))) return have == 3;   // (3: another thread made both since the caller asked)
    uint64_t t0 = now_ns();
    if (frame) { if (t0 - window > PT_WINDOW_NS) { window = t0; spent = 0; } if (spent > (uint64_t)VKA_ENV("DM_VK_PARTS_FRAME_MS", 8) * 1000000) { atomic_fetch_add(&g_late[LATE_TIME], 1); return 0; } }
    int ok = 0, bad = 0;
    for (int i = 0; i < 2; i++) if (r[i]) { if ((t_part_pc[i] = pt_cache(r[i]))) t_part_raw[i] = r[i]->raw; else bad = 1; }
    if (!(frame && bad)) { VkPipeline part[2]; uint32_t np = 0; ok = gpl_shader_parts(P, G, part, &np, PART_CACHED); }
    for (int i = 0; i < 2; i++) { if (t_part_pc[i]) vk.vkDestroyPipelineCache(V.dev, t_part_pc[i], NULL); t_part_pc[i] = VK_NULL_HANDLE; }
    atomic_fetch_add(ok || (more && gpl_made(G) & 2) ? &g_pt_loads : bad ? &g_pt_bad : &g_pt_other, 1);
    uint64_t ns = now_ns() - t0, m = atomic_load(&g_pt_max);
    if (frame) { spent += ns; if (!ok) atomic_fetch_add(&g_late[LATE_OTHER], 1); }
    atomic_fetch_add(&g_pt_ns, ns);
    while (ns > m && !atomic_compare_exchange_weak(&g_pt_max, &m, ns)) {}
    return ok;
}
// The parts of P that parts_load left: the preparation did not make them, so this start compiles them (or takes them from the driver's cache of an earlier one). Each is named with
// what its state has beside the plain one, which says what the preparation has to learn
static _Atomic uint32_t g_pt_absent;
static void parts_absent(const pstate *P, const vka_gkey *k, const gpl_parts *G) {
    enum { LINES = 200 };
    if (!g_pt_n || (g_pre_adapt & A_COMBINED)) return;
    const int have = gpl_made(G);
    for (int i = 0; i < 2; i++) if (P->sh[i] && !(have >> i & 1)) {
        const vka_shader *s = P->sh[i]; const uint32_t slot = s->chash ? *pt_find(pt_id(P->sh, i ? P->fs_lay.id : P->pre_lay.id, k, i, P->picked[i])) : 0; char t[256]; size_t o = 0; t[0] = 0;
        if (atomic_fetch_add(&g_pt_absent, 1) >= LINES) continue;
        const struct { const char *name; uint64_t v; } w[] = {{"samples", i && k->samples != 1 ? k->samples : 0}, {"alpha to coverage", i ? k->a2c : 0}, {"variant", i ? k->fs_variant : 0}, {"alpha test", i ? k->alpha_func : 0},
            {"samples off", i ? k->disabled_samples : 0}, {"uint textures", k->tex_u[i ? 4 : 0]}, {"sint textures", k->tex_s[i ? 4 : 0]}, {"uint inputs", i ? 0 : k->vin_u}, {"sint inputs", i ? 0 : k->vin_s},
            {"raster", i ? 0 : k->raster_flags}, {"polygon mode", i ? 0 : k->poly_mode}, {"geometry claim", i ? 0 : k->gs_fx}, {"other stages", (uint64_t)(P->sh[2] || P->sh[3] || P->sh[4])}};
        for (size_t q = 0; q < sizeof w / sizeof *w; q++) if (w[q].v && o < sizeof t) o += (size_t)snprintf(t + o, sizeof t - o, ", %s %#llx", w[q].name, (unsigned long long)w[q].v);
        VLOGQ(pso, "shader part not prepared: %s %016llx (%s)%s", i ? "pixel" : "vertex", (unsigned long long)s->key, !slot ? "not in the store" : !g_pt[slot - 1].len ? "the driver made none" : "stored, but in another state or damaged", t[0] ? t : ", plain state");
    }
}
static uint64_t parts_bytes(void) { return atomic_load(&g_pt_raw); }   // loaded and not given back (parts_freed)
static void parts_freed(uint64_t raw) { atomic_fetch_sub(&g_pt_raw, raw); }
static int parts_line(char *out, size_t n) {
    uint64_t l = atomic_load(&g_pt_loads), o = atomic_load(&g_pt_other), b = atomic_load(&g_pt_bad), all = l + o + b;
    return all ? snprintf(out, n, ", shader parts store (DM_VK_PARTS): %llu loaded, %llu of another state, %llu damaged, %.2f ms each (%.2f of it read and unpacked), longest %.2f, %u not prepared; draws left to the background: %u over the frame's loading time, %u not stored, %u of another state, damaged or being made, %u after a slow try", (unsigned long long)l, (unsigned long long)o,
                          (unsigned long long)b, atomic_load(&g_pt_ns) / 1e6 / all, atomic_load(&g_pt_read_ns) / 1e6 / all, atomic_load(&g_pt_max) / 1e6, atomic_load(&g_pt_absent),
                          atomic_load(&g_late[LATE_TIME]), atomic_load(&g_late[LATE_ABSENT]), atomic_load(&g_late[LATE_OTHER]), atomic_load(&g_late[LATE_PROBE])) : 0;
}

// ---- The pass ----
enum { PT_KINDS = 3 };   // a pair's parts as they are, and for whole-number textures (pt_typed)
typedef struct { ptpair p; ptrec *need[PT_NEED]; uint32_t bytes; int kind; } ptjob;   // a pair and the parts this pass makes with it: vertex in state 0, in state 1, fragment; the size of their shaders
static int pt_larger(const void *a, const void *b) { uint32_t x = ((const ptjob *)a)->bytes, y = ((const ptjob *)b)->bytes; return (x < y) - (x > y); }
// Workers take the pairs one after the other. The crash record on disk names all that are being made and the next ones, and is written again before they run out, so no worker waits
// for the slowest of a group or for the storage. mu holds next, open (the first pair the record does not name), noting (a worker writes the record) and at (the pair of each worker, -1 none)
typedef struct { ptjob *p; int n, alone, next, open, noting, stop, at[VKPG_CAP_MAX]; pthread_mutex_t mu; pthread_cond_t cv; _Atomic int id, made, none, failed, kept; _Atomic uint64_t busy, drv; } pt_group;   // kept: stored parts tried that still fit; busy, drv: ns in pt_one, and of those in the driver
static vkla_state g_pt_learned;   // the state of earlier runs' recipes, by shader (read only while the workers run)
static void pt_learn(void) {
    vkla_init(&g_pt_learned);
    for (size_t o = 0; g_pw_load && o + sizeof(pwrec) <= g_pw_load_len;) {
        pwrec r; memcpy(&r, g_pw_load + o, sizeof r); const uint8_t *kb = g_pw_load + o + sizeof r;
        if (r.kind == VKA_PW_GFX && vka_pw_rec_ok(&r, kb)) { vka_gkey k; memset(&k, 0, sizeof k); memcpy(&k, kb, r.klen < sizeof k ? r.klen : sizeof k); vka_vin_plain(&k);
            for (int i = 0; i < 2; i++) if (r.key[i]) vka_shader_same(&r.key[i], NULL);   // (as the pairs: pt_pairs)
            vkla_learn(&g_pt_learned, r.key, &k, 0); }
        o += vka_pw_size(&r);
    }
}
// The states a pair's parts are made in: earlier runs', else the plain one for both depth conventions (one part for both with V.clip_ctl)
static int pt_states(uint64_t vs, uint64_t fs, vka_gkey k[2]) {
    if (vkla_guess(&g_pt_learned, vs, fs, (uint32_t)!V.vin_dyn, &k[0])) return 1;
    memset(k, 0, 2 * sizeof *k);
    for (int i = 0; i < 2; i++) { k[i].samples = 1; k[i].poly_mode = VK_POLYGON_MODE_FILL; k[i].vin_static = (uint32_t)!V.vin_dyn; k[i].gl_depth = !i; }
    return V.clip_ctl ? 1 : 2;
}
static int pt_pair(const ptpair *p, vka_shader *sh[VKA_NSTAGE], vka_layout *lay) {   // 1 = a vertex and a fragment shader of the library, with a layout; a mesh shader drawn through compute gives the vertex shader of its output
    sh[0] = vka_shader_by_key(p->vs); sh[1] = vka_shader_by_key(p->fs);
    if (sh[0] && V.memu && sh[0]->e->stage == DMSH_VK_STAGE_MS) sh[0] = vka_memu_vs_for(vka_memu_vs_of(sh[0], 0), sh[1]);
    return sh[0] && sh[1] && sh[0]->chash && sh[1]->chash && vka_nvn_stage(sh[0]->e->stage) == 0 && vka_nvn_stage(sh[1]->e->stage) == 1 && vka_layout_of(sh, 0, lay);
}
// The second version of a pair's shaders for whole-number textures, into its states k: what a game binds is not known before play, so it is made beside the first. Kind 1: every texture the
// shader treats as whole numbers (vka_shader_int_uses), 2: the buffer textures alone, where that is not the same. 0 = there is none
static int pt_typed(vka_shader *const sh[VKA_NSTAGE], int kind, vka_gkey k[2]) {
    int any = !kind;
    for (int i = 0; i < 2 && kind; i++) {
        uint64_t all, buf; if (!vka_shader_int_uses(sh[i], &all, &buf) || (kind == 2 && (!buf || buf == all))) continue;
        int rg = vka_shader_tex_range(sh[i]); any = 1;
        for (int q = 0; q < 2; q++) { k[q].tex_u[rg] = kind == 2 ? buf : all; k[q].tex_s[rg] = 0; }
    }
    return any;
}
// The driver's cache of a part just made into its record: 1 stored, -1 not written
static int pt_store(ptrec *r, VkPipelineCache c, int made) {
    uint8_t *b = NULL, *z = NULL; size_t raw = 0; uLongf len = 0;
    if (made && vk.vkGetPipelineCacheData(V.dev, c, &raw, NULL) == VK_SUCCESS && raw && (b = malloc(raw)) && vk.vkGetPipelineCacheData(V.dev, c, &raw, b) == VK_SUCCESS
        && (z = malloc(compressBound(raw)))) { len = compressBound(raw); if (compress2(z, &len, b, raw, Z_BEST_SPEED) != Z_OK) len = 0; }
    int ok = (!made || len) && pt_put(r, z, (uint32_t)len, (uint32_t)raw);
    free(b); free(z);
    return ok ? 1 : -1;
}
static void pt_one(const ptjob *j, pt_group *g) {
    uint64_t t0 = now_ns(), t1;
    vka_shader *sh[VKA_NSTAGE] = {0}; vka_layout lay; vka_gkey k[2]; int ok = pt_pair(&j->p, sh, &lay), nk = pt_states(ok ? sh[0]->key : j->p.vs, j->p.fs, k);
    if (ok) pt_typed(sh, j->kind, k);
    t_part_alone = g->alone;
    for (int i = 0; i < nk; i++) {
        ptrec *need[2] = {j->need[i], i ? NULL : j->need[2]}; VkPipeline part[2] = {0}; uint32_t np = 0; VkPipelineCacheCreateInfo ci = {VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO};
        if (!need[0] && !need[1]) continue;
        pstate *P = calloc(1, sizeof *P); gpl_parts G; int filled = P && ok && pstate_fill(P, sh, &lay, &k[i]);
        if (filled) gpl_keys(P, &k[i], &G);
        // Parts stored with other settings (check is set): those the driver finds in their own blob stay
        for (int q = 0; q < 2; q++) t_part_pc[q] = need[q] && need[q]->check && need[q]->len ? pt_cache(need[q]) : VK_NULL_HANDLE;
        if (t_part_pc[0] || t_part_pc[1]) {
            t_part_try = 1; if (filled) gpl_shader_parts(P, &G, part, &np, PART_STORE); t_part_try = 0;
            for (int q = 0; q < 2; q++) {
                if (t_part_pc[q]) vk.vkDestroyPipelineCache(V.dev, t_part_pc[q], NULL);
                if (part[q]) { atomic_fetch_add(&g->kept, 1); pt_tried(need[q]->id); need[q] = NULL; }
                t_part_pc[q] = VK_NULL_HANDLE; part[q] = VK_NULL_HANDLE;
            }
            np = 0;
        }
        for (int q = 0; q < 2; q++) if (need[q] && vk.vkCreatePipelineCache(V.dev, &ci, NULL, &t_part_pc[q]) != VK_SUCCESS) { t_part_pc[q] = VK_NULL_HANDLE; atomic_fetch_add(&g->failed, 1); need[q] = NULL; }
        t1 = now_ns();
        if (filled && (need[0] || need[1])) gpl_shader_parts(P, &G, part, &np, PART_STORE);
        atomic_fetch_add(&g->drv, now_ns() - t1);
        if (P) pstate_free(P);
        for (int q = 0; q < 2; q++) if (need[q]) {
            int r = pt_store(need[q], t_part_pc[q], part[q] != VK_NULL_HANDLE);
            if (r > 0) pt_tried(need[q]->id);
            atomic_fetch_add(r < 0 ? &g->failed : part[q] ? &g->made : &g->none, 1);
            vk.vkDestroyPipelineCache(V.dev, t_part_pc[q], NULL); t_part_pc[q] = VK_NULL_HANDLE;
        }
    }
    atomic_fetch_add(&g->busy, now_ns() - t0);
}
static int pt_take(pt_group *g, int w) {   // worker w's next pair, -1 = no more
    int i = -1;
    pthread_mutex_lock(&g->mu); g->at[w] = -1;
    while (!g->stop && !atomic_load(&g->failed) && g->next < g->n) {
        if (!g->noting && g->open < g->n && g->open - g->next < PT_AHEAD) {
            uint64_t keys[VKPB_MAX]; int nkey = 0, end = g->n - g->next < PT_OPEN ? g->n : g->next + PT_OPEN;
            for (int k = 0; k < VKPG_CAP_MAX; k++) if (g->at[k] >= 0) { keys[nkey++] = g->p[g->at[k]].p.vs; keys[nkey++] = g->p[g->at[k]].p.fs; }
            qsort(g->p + g->open, (size_t)(end - g->open), sizeof *g->p, pt_larger);   // (only those no record names yet: the others are being taken) the longest first: one begun last keeps the others waiting at the end (96 pairs of Ocarina of Time: a fifth of the time)
            for (int k = g->next; k < end; k++) { keys[nkey++] = g->p[k].p.vs; keys[nkey++] = g->p[k].p.fs; }
            g->noting = 1; pthread_mutex_unlock(&g->mu);
            if (!g->alone) vka_pso_prep_begin(keys, nkey);   // (the others go on with the pairs of the last record, which this one names too)
            pthread_mutex_lock(&g->mu); g->noting = 0; g->open = end; pthread_cond_broadcast(&g->cv);
        } else if (g->next < g->open) { i = g->at[w] = g->next++; break; }
        else pthread_cond_wait(&g->cv, &g->mu);
    }
    pthread_mutex_unlock(&g->mu);
    return i;
}
static void *pt_main(void *a) {
    pt_group *g = a; int w = atomic_fetch_add(&g->id, 1); vka_fp_host("vk-parts");
    for (int i; (i = pt_take(g, w)) >= 0;) pt_one(&g->p[i], g);
    return NULL;
}
static uint64_t pt_cpu_ns(void) { struct timespec t; return clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t) ? 0 : (uint64_t)t.tv_sec * 1000000000ull + (uint64_t)t.tv_nsec; }
static int pt_cores(void) {   // the cores Android lets this process use
#ifdef __BIONIC__   // (the Mac's drawing test defines __ANDROID__)
    cpu_set_t c; if (!sched_getaffinity(0, sizeof c, &c)) return CPU_COUNT(&c);
#endif
    return 0;
}
// Workers now, 0 = stop here and go on in a new process. The boot hold's rule, not the compute pass's (one compile at a time on Turnip): no game runs, so nothing is submitted
// that could lose the device, and a hold's 4,335 pipelines took 8.6 minutes on four compiles where one took about 40 (the Thor, 2026-11-29; vka_pso.c gate_cap)
static int pt_slots(int limit) {
    int max = 0, maps = plat_maps_count(&max); uint64_t mb = mem_avail_mb();
    if (limit <= 0 || (max > 0 && maps >= max / 2) || (mb && mb < (uint32_t)VKA_ENV("DM_VK_PREWARM_MEM_MB", 2048))) return 0;
    return vkpg_slots(mb, maps, max, limit);
}
static int pt_full(void) { uint64_t mb = (uint32_t)VKA_ENV("DM_VK_PARTS_MB", PT_MB); return mb && g_pt_end >> 20 >= mb; }   // the store at its own size
static int pt_room(void) {   // the store under its size and the disk not nearly full
    struct statvfs v;
    return !pt_full() && !fstatvfs(g_pt_fd, &v) && (uint64_t)v.f_bavail * v.f_frsize >> 20 > PT_FREE_MB;
}
// The game's pairs, each once: *out malloc'd, their number
// With parts that fit every partner (vka_free_parts) every shader of the library gets its own, in a pair or not: each vertex shader once (its pipelines without a pixel shader take it too), and each
// pixel shader that no pair names at every start the library's vertex shaders need. The list of pairs then only says which other starts a pixel shader needs. PT_GUESSED pairs exactly are
// the ones fitting_pairs (shader_split.py) made up where the files name none: they say nothing, so they are left out and every pixel shader gets every start
static int pt_u64(const void *a, const void *b) { uint64_t x = *(const uint64_t *)a, y = *(const uint64_t *)b; return (x > y) - (x < y); }
enum { PT_GUESSED = 20000 };
static uint32_t pt_any(ptpair **list, uint32_t n) {
    uint64_t *vs, *fs, at[PT_STARTS] = {0}; uint32_t nvs, nfs = vka_shader_lib_graphics(&vs, &nvs, &fs), most = 0, small = 0, m = n == PT_GUESSED ? 0 : n, starts = 0; uint64_t few = 0;
    if (!nfs || !nvs) { free(vs); free(fs); return n; }
    for (uint32_t i = 0; i < nvs; i++) {   // the first vertex shader of each start stands for all of them
        uint32_t c = pad_start_of(vka_shader_by_key(vs[i]));
        if (c && c < PT_STARTS && !at[c]) { at[c] = vs[i]; if (c > most) most = c; starts++; }
    }
    for (uint32_t i = 0; i < nfs; i++) { vka_shader *s = vka_shader_by_key(fs[i]); if (s && s->chash && !vka_pso_prep_skip(fs[i]) && (!few || s->e->bind_count < small)) { few = fs[i]; small = s->e->bind_count; } }
    ptpair *p = few ? realloc(*list, (m + nvs + (size_t)nfs * starts) * sizeof *p) : NULL;
    if (!p) { free(vs); free(fs); return n; }
    uint64_t *seen = malloc((m + 1) * sizeof *seen);   // the pixel shaders of the pairs, sorted
    if (seen) { for (uint32_t i = 0; i < m; i++) seen[i] = p[i].fs; qsort(seen, m, sizeof *seen, pt_u64); }
    for (uint32_t i = 0; i < nvs; i++) p[m + i] = (ptpair){vs[i], few};
    uint32_t o = m + nvs;
    for (uint32_t i = 0; i < nfs; i++) if (!seen || !bsearch(&fs[i], seen, m, sizeof *seen, pt_u64)) for (uint32_t c = 1; c <= most; c++) if (at[c]) p[o++] = (ptpair){at[c], fs[i]};
    VLOG("shader parts before play: parts that fit every partner: %u vertex and %u pixel shaders, %u starts of the pixel shader's descriptors, %u pairs named", nvs, nfs, starts, m);
    free(vs); free(fs); free(seen); *list = p;
    return o;
}
static uint32_t pt_pairs(ptpair **out) {
    const char *lib = vka_shader_lib_path(), *slash = strrchr(lib, '/'); char path[1100], line[96]; uint32_t n = 0, cap = 0; ptpair *p = NULL;
    snprintf(path, sizeof path, "%.*s/source-programs.tsv", slash ? (int)(slash - lib) : 1, slash ? lib : ".");
    FILE *f = fopen(path, "r");
    while (f && fgets(line, sizeof line, f)) {
        unsigned long long vs, fs; unsigned files;
        if (sscanf(line, "%16llx %16llx %u", &vs, &fs, &files) != 3 || !vs || !fs) continue;
        if (n == cap) { ptpair *q = realloc(p, (cap = cap ? 2 * cap : 1024) * sizeof *p); if (!q) break; p = q; }
        uint64_t v = vs, x = fs; vka_shader_same(&v, NULL); vka_shader_same(&x, NULL);
        p[n++] = (ptpair){v, x};
    }
    if (f) fclose(f);
    if (vka_free_parts) n = pt_any(&p, n);
    *out = p;
    return n;
}
static void pt_progress(uint32_t done, uint32_t n, uint32_t skipped) { pass_progress("parts", done, n, skipped); }   // (a full store counts as done, with the rest as skipped)
// Beside that record while the disk, not the store's own size, left parts out: the app runs the pass again once there is room (ComputeProgress.partsRoom)
static void pt_short(int on) {
    const char *base = getenv("DM_VK_IMPORT_PROGRESS"); char path[1100];
    if (!base || snprintf(path, sizeof path, "%s.parts.short", base) >= (int)sizeof path) return;
    if (on) vka_cache_replace(path, "1\n", 2); else unlink(path);
}
// The blobs of parts no pair uses any more (an update changed their shaders) are let go once they are the larger half (a rewrite then costs less than it frees): the used ones into new files, the index last
static int pt_compact(const uint8_t *used, uint32_t more) {
    char path[1100], ix[1120], np[1120], ni[1140]; vkpt_hdr h; uint32_t n = 0; uint64_t end = 0; uint8_t *b = NULL; int ok = 1;
    snprintf(path, sizeof path, "%s.parts", g_pc_path); snprintf(ix, sizeof ix, "%s.idx", path); snprintf(np, sizeof np, "%s.new", path); snprintf(ni, sizeof ni, "%s.new", ix);
    int fd = open(np, O_RDWR | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
    ptrec *r = calloc(g_pt_n + 1, sizeof *r);
    for (uint32_t i = 0; r && fd >= 0 && ok && i < g_pt_n; i++) if (used[i]) {
        r[n] = g_pt[i]; r[n].off = end; r[n].check = pt_check(&r[n]);
        uint8_t *q = realloc(b, r[n].len + 1u); if (!q) { ok = 0; break; } b = q;
        ok = pread(g_pt_fd, b, r[n].len, (off_t)g_pt[i].off) == (ssize_t)r[n].len && pwrite(fd, b, r[n].len, (off_t)end) == (ssize_t)r[n].len;
        end += r[n++].len;
    }
    ok = ok && r && fd >= 0 && !fsync(fd); free(b); if (fd >= 0) close(fd);
    pt_header(&h);
    if (ok) ok = (fd = open(ni, O_RDWR | O_CREAT | O_TRUNC | O_CLOEXEC, 0644)) >= 0;
    if (ok) { ok = pwrite(fd, &h, sizeof h, 0) == sizeof h && pwrite(fd, r, n * sizeof *r, sizeof h) == (ssize_t)(n * sizeof *r) && !fsync(fd); close(fd); }
    free(r);
    if (!ok) { unlink(np); unlink(ni); return pt_open(more); }   // (no room: the store stays as it is)
    VLOG("shader parts before play: %u of %u stored parts are still used: %llu of %llu MiB kept", n, g_pt_n, (unsigned long long)(end >> 20), (unsigned long long)(g_pt_end >> 20));
    pt_close(); unlink(ix);   // (stopped between the two renames there is no index: the store starts again, and pt_open_play opens its record)
    if (rename(np, path) || rename(ni, ix)) { unlink(np); unlink(ni); }
    return pt_open(more);
}
// The pairs with a part still to make (retry: or stored with other settings, to be tried), each part with the first pair that needs it; *parts: the different parts of all pairs,
// *left: those of them to make or try, *used: the bytes of those stored already
static uint32_t pt_jobs(const ptpair *all, uint32_t n, int retry, ptjob *job, uint32_t *parts, uint32_t *left, uint8_t *seen, uint64_t *used) {
    uint32_t todo = 0, had = g_pt_n; *parts = *left = 0; *used = 0;
    const uint32_t kinds = vka_pass_typed(TYPED_ASK) ? PT_KINDS : 1;
    for (uint32_t at = 0; at < n * kinds; at++) {   // in the list's order (the most used first), the second versions after all the others
        const uint32_t i = at % n;
        vka_shader *sh[VKA_NSTAGE] = {0}; vka_layout lay; vka_gkey k[2]; ptjob j = {all[i], .kind = (int)(at / n)}; int any = 0;
        if (vka_pso_prep_skip(all[i].vs) || vka_pso_prep_skip(all[i].fs) || !pt_pair(&all[i], sh, &lay)) continue;
        const uint64_t part_id[2] = {part_layout_of(sh, &lay, 0).id, part_layout_of(sh, &lay, 1).id};
        int nk = pt_states(sh[0]->key, all[i].fs, k);   // (recipes name the shader drawn)
        if (!pt_typed(sh, j.kind, k)) continue;
        for (int q = 0; q < PT_NEED; q++) if (q == 2 || q < nk) {
            uint8_t picked; const vka_gkey *state = &k[q == 2 ? 0 : q];
            if (!pt_pick(sh, &lay, state, q == 2, &picked)) continue;
            uint64_t id = pt_id(sh, part_id[q == 2], state, q == 2, picked); uint32_t *s = pt_find(id);
            if (*s) {
                if (*s > had || seen[*s - 1]) continue;
                seen[*s - 1] = 1; ++*parts; *used += g_pt[*s - 1].len;
                if (retry && !(g_pt_tried && g_pt_tried[*s - 1])) { j.need[q] = &g_pt[*s - 1]; ++*left; any = 1; }
                continue;
            }
            g_pt[g_pt_n].id = id; j.need[q] = &g_pt[g_pt_n]; *s = ++g_pt_n; ++*parts; ++*left; any = 1;
        }
        if (any) { for (int q = 0; q < PT_NEED; q++) if (j.need[q]) { const dmsh_vk_module *m = vka_shlib_module(sh[q == 2]->lib, sh[q == 2]->e, DMSH_VK_MOD_BASE); if (m) j.bytes += m->size; }
            job[todo++] = j;
        }
    }
    return todo;
}
// 0 = all there is to make is made (or the store is full), 1 = the memory or map limit: go on in a new process, -3 = not saved
__attribute__((visibility("default"))) int nxhost_vk_prepare_parts(int (*limit)(void *), void *arg) {
    if (!parts_on()) return 0;
    vka_fp_host("vk-import"); vka_importing = 1;
    if (!vka_init()) return -1;
    pc_open();
    if (g_unf_blocked) return -3;   // (every shader counts as held back then, so no stored part would seem used)
    vka_pass_typed(TYPED_PASS);
    ptpair *all = NULL; uint32_t n = pt_pairs(&all), todo = 0, at = 0, total = 0, left = 0, made = 0, none = 0, full = 0; int rc = 0, last = 0;
    if (!n || !gpl_on() || g_pre_adapt || !pt_open(PT_KINDS * PT_NEED * n)) { VLOGQ(pso, "shader parts before play: none (%u pairs in the game's list, pipeline libraries %s)", n, gpl_on() ? "on" : "off"); pt_progress(0, 0, 0); free(all); return 0; }
    pt_short(0);
    uint64_t t0 = now_ns(), noted = t0, used = 0; uint32_t kept = 0;
    char set[2048], set_now[2048]; int same = pt_set_same(set, sizeof set, set_now, sizeof set_now), retry = g_pt_n && !same;
    const int older = retry && !strstr(set, pt_free) != !vka_free_parts;   // a store of another order: its game may be played until this pass is done, so its parts go last
    if (!g_pt_n && !pt_set_save()) { free(all); return -3; }   // (nothing stored yet: what follows is made with this start's)
    if (retry) { pt_line(set); pt_line(set_now); VLOG("shader parts before play: the %u stored ones were made with other settings (%s; now %s): each is tried in the driver, those that no longer fit are made again", g_pt_n, set[0] ? set : "none", set_now[0] ? set_now : "none"); }
    const uint32_t had = g_pt_n;   // (stored before this pass)
    pt_learn();
    uint32_t tried = retry ? pt_tried_open() : 0;
    ptjob *p = calloc(n, PT_KINDS * sizeof *p); uint8_t *seen = calloc(g_pt_n + 1, 1);
    if (p && seen) todo = pt_jobs(all, n, retry, p, &total, &left, seen, &used);
    if (p && seen && total && !older && g_pt_end > 2 * used) {   // (no part of any pair known: the list or the library is wrong, not the store)
        g_pt_n = atomic_load(&g_pt_disk); memset(p, 0, n * PT_KINDS * sizeof *p);
        if (!pt_compact(seen, PT_KINDS * PT_NEED * n)) { free(all); free(p); free(seen); pt_tried_close(0); return -3; }
        if (retry) tried = pt_tried_open();
        free(seen); seen = calloc(g_pt_n + 1, 1); todo = seen ? pt_jobs(all, n, retry, p, &total, &left, seen, &used) : 0;
    }
    if (!p || !seen) { free(all); free(p); free(seen); pt_tried_close(0); return 1; }
    if (tried) VLOG("shader parts before play: %u of them were tried or made by a pass that was stopped, which this one goes on with", tried);
    uint64_t start = g_pt_end;
    VLOG("shader parts before play: %u pairs use %u different parts, %u to make or try, %d earlier recipes' states known (%.1f s to look)", n, total, left, g_pt_learned.pre.n, (now_ns() - t0) / 1e9);
    t0 = now_ns();
    pt_progress(total - left, total, 0);
    uint64_t held = 0, busy = 0, drv = 0, cpu = pt_cpu_ns();   // ns: the workers' time, and of it that of making parts, and of that the driver's
    while (at < todo && !rc) {
        int slots = pt_slots(limit(arg)), nt = 0; pthread_t th[VKPG_CAP_MAX];
        if (!slots) { rc = 1; break; }
        if (!pt_room()) { full = left; VLOG("shader parts before play: the store is full or the disk nearly so (%llu MiB, DM_VK_PARTS_MB): %u parts are left to be made in play", (unsigned long long)(g_pt_end >> 20), full); pt_progress(total, total, full); pt_short(!pt_full()); break; }
        if (slots != last) { VLOGQ(pso, "shader parts before play: up to %d workers with %u parts left", slots, left); last = slots; }
        #define PT_ALONE(i) (vka_pso_prep_heavy(p[i].p.vs) || vka_pso_prep_heavy(p[i].p.fs))   /* a shader known to take long, or one of a record that ended the process */
        pt_group g = {.p = p + at, .n = 1, .alone = PT_ALONE(at), .mu = PTHREAD_MUTEX_INITIALIZER, .cv = PTHREAD_COND_INITIALIZER, .id = 1};
        for (int i = 0; i < VKPG_CAP_MAX; i++) g.at[i] = -1;
        if (!g.alone) while (at + g.n < todo && !PT_ALONE(at + g.n)) g.n++;
        uint64_t from = now_ns(), look = from;
        while (nt + 1 < slots && nt + 1 < g.n && !vka_compiler_thread(&th[nt], pt_main, &g)) nt++;
        // This thread works too, and looks each second whether the phone still allows as many workers: if not, the pairs begun are finished and the loop above decides
        #define PT_LEFT() (left - (uint32_t)(g.made + g.none + g.kept))
        for (int i; (i = pt_take(&g, 0)) >= 0;) {
            pt_one(&g.p[i], &g);
            uint64_t now = now_ns(); if (now - look < 1000000000ull) continue;
            look = now; pt_progress(total - PT_LEFT(), total, 0);
            if (now - noted > 30000000000ull) { noted = now; VLOGQ(pso, "shader parts before play: %u parts left, %.0f s, %llu MiB", PT_LEFT(), (noted - t0) / 1e9, (unsigned long long)((g_pt_end - start) >> 20)); }
            if (pt_slots(limit(arg)) != slots || !pt_room()) { pthread_mutex_lock(&g.mu); g.stop = 1; pthread_cond_broadcast(&g.cv); pthread_mutex_unlock(&g.mu); }
        }
        for (int i = 0; i < nt; i++) pthread_join(th[i], NULL);
        if (!g.alone) vka_pso_prep_end((uint64_t[2]){0}, 2);
        held += (now_ns() - from) * (uint64_t)(nt + 1); busy += g.busy; drv += g.drv;
        at += g.next; made += g.made; none += g.none; kept += g.kept; left -= g.made + g.none + g.kept;
        if (g.failed) rc = -3;
        else pt_progress(total - left, total, 0);
    }
    if (held) VLOG("shader parts before play: of the workers' time %.0f %% in the driver, %.0f %% around it, %.0f %% waiting; %.0f of their %.0f s on a core (%d allowed)", 100.0 * drv / held, 100.0 * (busy - drv) / held, 100.0 * (held - busy) / held,
                   (pt_cpu_ns() - cpu) / 1e9, held / 1e9, pt_cores());
    double s = (now_ns() - t0) / 1e9;
    uint8_t *live = older && !rc ? malloc(g_pt_n + 1u) : NULL; uint64_t fresh = 0; struct statvfs v;   // (a store of another order: the parts of this one that are made)
    if (live) for (uint32_t i = 0; i < g_pt_n; i++) if ((live[i] = g_pt[i].check && (i >= had || seen[i]))) fresh += g_pt[i].len;
    // Full with both orders in the store: the other one's parts go when the rest then fits (about their size less what is made), and the next process goes on. Else the game keeps its order
    const int trade = full && live && !fstatvfs(g_pt_fd, &v) && (uint64_t)v.f_bavail * v.f_frsize + fresh > (uint64_t)PT_FREE_MB << 20;
    int saved = !rc && retry && (!full || trade);
    if (saved && !pt_set_save()) { rc = -3; saved = 0; }
    pt_tried_close(saved);
    if (retry) VLOG("shader parts before play: %u stored parts still fit and stay", kept);
    if (saved && live) pt_compact(live, PT_NEED);
    free(live);
    if (saved && trade) { VLOG("shader parts before play: the parts of the older order went to make room, %u are left for the next process", left); pt_progress(total - left, total, 0); rc = 1; }
    VLOG("shader parts before play: %u parts made in %.1f s (%.1f ms each), %llu bytes on disk each, %u the driver refused, %u left, result %d", made, s, made ? s * 1000 / made : 0.0,
         (unsigned long long)(made ? (g_pt_end - start) / made : 0), none, left, rc);
    free(all); free(p); free(seen);
    return rc;
}
