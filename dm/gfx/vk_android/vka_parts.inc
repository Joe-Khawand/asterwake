// ---------- Shader parts made before play (DM_VK_PARTS) ----------
// DM_VK_PARTS=1 (restart, default 0 while it is measured): both shader parts (graphics pipeline libraries) of every vertex and fragment pair the game's files name are compiled
// before the first play and kept on disk, and a draw whose pipeline is new takes them from there: read, unpacked and joined, no shader compiled. A part does not depend on
// target formats, blending, depth or culling, so a pair needs one set of parts however many pipelines the game makes from it.
//   Pairs: source-programs.tsv beside the shader library (shader_split.py: the pairs of the game's shader files).
//   State: what a part does depend on (vkla_pre, vkla_fs: vka_libsahead.h) is taken from earlier runs' recipes, else the plain one, for both depth conventions, since the
//   game chooses that only when it runs. In 4,806 recorded pipelines of Ocarina of Time and 4,266 of Kirby Air Riders the plain state is right for 99.9 % and 100 % of the
//   fragment shaders and 80 % and 100 % of the vertex shaders; the others compile as before (integer vertex formats, depth clamp).
//   Files: <cache>.parts holds the blobs (vkGetPipelineCacheData of a cache with that pair's parts alone, deflated), <cache>.parts.idx one ptrec a pair, written after its
//   blob: a stop at any moment loses only the pairs in work, and the next pass goes on after them. A pair is made again when its shaders' bytes change. A start reads the
//   index only (56 bytes a pair).
//   The pass (nxhost_vk_prepare_parts) runs in the import process after the compute pass, with the same crash record and result codes.
#include <sys/statvfs.h>
#include <zlib.h>
enum { PT_MB = 4096, PT_FREE_MB = 2048, PT_GROUP = 8, PT_FRAME_NS = 2000000, PT_WINDOW_NS = 16000000 };   // PT_GROUP: pairs a worker takes per drained group, about
typedef struct { uint64_t vs, fs, content, off, sum, check; uint32_t len, raw; } ptrec;   // len 0: the driver made neither part (not tried again)
typedef struct { uint64_t vs, fs; } ptpair;
static ptrec *g_pt; static _Atomic uint32_t g_pt_n; static uint32_t *g_pt_slot, g_pt_cap;   // the index and its hash slots (i + 1); not changed while a game runs
static int g_pt_fd = -1, g_pt_ix = -1; static uint64_t g_pt_end; static pthread_mutex_t g_pt_mu = PTHREAD_MUTEX_INITIALIZER;
static _Atomic uint64_t g_pt_loads, g_pt_other, g_pt_bad, g_pt_ns, g_pt_read_ns, g_pt_max;   // loads that gave both parts, that did not (another state), damaged blobs, their time (read: without the driver's)

static int parts_on(void) { static _Atomic int v = -1; int r = atomic_load(&v); if (r < 0) { r = VKA_ENV("DM_VK_PARTS", 0) != 0; atomic_store(&v, r); } return r; }
static uint32_t *pt_find(uint64_t vs, uint64_t fs) {   // the pair's slot, or the free one it would take
    uint64_t k[2] = {vs, fs};
    uint32_t s = (uint32_t)vka_pw_fnv(k, sizeof k, VKA_PW_FNV0) & (g_pt_cap - 1);
    while (g_pt_slot[s] && (g_pt[g_pt_slot[s] - 1].vs != vs || g_pt[g_pt_slot[s] - 1].fs != fs)) s = (s + 1) & (g_pt_cap - 1);
    return &g_pt_slot[s];
}
static uint64_t pt_check(const ptrec *r) { ptrec c = *r; c.check = 0; return vka_pw_fnv(&c, sizeof c, VKA_PW_FNV0); }
// The index read (more: room for that many new pairs, 0 = a game's start, which only reads). 0 = no usable store
static int pt_open(uint32_t more) {
    char path[1100], ix[1120]; vkps_hdr want, h; struct stat st, bs; const char *tu = getenv("TU_DEBUG");
    if (!g_pc_path[0] || !V.cache_ctl) return 0;
    snprintf(path, sizeof path, "%s.parts", g_pc_path); snprintf(ix, sizeof ix, "%s.idx", path);
    vkps_header(&want, V.props.pipelineCacheUUID, tu ? vka_pw_fnv(tu, strlen(tu), VKA_PW_FNV0) : 0); memcpy(want.magic, "NXVKPT01", 8);   // (its compile options, not a library: ptrec.content)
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
        *pt_find(g_pt[ok].vs, g_pt[ok].fs) = ok + 1;
        if (g_pt[ok].off + g_pt[ok].len > g_pt_end) g_pt_end = g_pt[ok].off + g_pt[ok].len;
    }
    if (more && ok < n && ftruncate(g_pt_ix, (off_t)(sizeof h + ok * sizeof *g_pt))) goto none;
    atomic_store(&g_pt_n, ok);
    VLOGQ(pso, "shader parts store: %u pairs, %llu MiB on disk%s", ok, (unsigned long long)(g_pt_end >> 20), same ? "" : "; started again (none yet, or another driver or its options)");
    return 1;
none:
    if (g_pt_fd >= 0) close(g_pt_fd);
    if (g_pt_ix >= 0) close(g_pt_ix);
    free(g_pt); free(g_pt_slot); g_pt = NULL; g_pt_slot = NULL; g_pt_fd = g_pt_ix = -1; g_pt_end = 0; atomic_store(&g_pt_n, 0);
    return 0;
}
static int pt_put(const ptpair *p, uint64_t content, const uint8_t *blob, uint32_t len, uint32_t raw) {
    ptrec r = {.vs = p->vs, .fs = p->fs, .content = content, .sum = vka_pw_fnv(blob, len, VKA_PW_FNV0), .len = len, .raw = raw};
    pthread_mutex_lock(&g_pt_mu);
    uint32_t n = atomic_load(&g_pt_n); r.off = g_pt_end; r.check = pt_check(&r);
    int ok = (!len || pwrite(g_pt_fd, blob, len, (off_t)r.off) == (ssize_t)len) && pwrite(g_pt_ix, &r, sizeof r, (off_t)(sizeof(vkps_hdr) + n * sizeof r)) == sizeof r;
    if (ok) { g_pt[n] = r; *pt_find(r.vs, r.fs) = n + 1; g_pt_end += len; atomic_store(&g_pt_n, n + 1); }
    pthread_mutex_unlock(&g_pt_mu);
    return ok;
}
static void pt_open_play(void) { if (parts_on()) pt_open(0); }

// Both shader parts of P from the store: 1 = made (in the part maps, as any other), 0 = not there, of another state, or damaged; nothing is ever compiled here. frame: on
// the frame path, where the loads of one 16 ms window stop after 2 ms; the draws past that take the background thread, which loads theirs
static int parts_load(pstate *P, gpl_parts *G, int frame) {
    static pthread_once_t once = PTHREAD_ONCE_INIT;
    static uint64_t window, spent;   // (the frame path is one thread)
    if (!parts_on() || !P->sh[0] || !P->sh[1] || P->sh[2] || P->sh[3] || P->sh[4]) return 0;
    pthread_once(&once, pt_open_play);
    if (!atomic_load(&g_pt_n)) return 0;
    uint32_t i = *pt_find(P->sh[0]->key, P->sh[1]->key);
    if (!i || !g_pt[i - 1].len) return 0;
    const ptrec *r = &g_pt[i - 1]; uint64_t t0 = now_ns();
    if (frame) { if (t0 - window > PT_WINDOW_NS) { window = t0; spent = 0; } if (spent > PT_FRAME_NS) return 0; }
    uint8_t *z = malloc(r->len), *b = malloc(r->raw); uLongf raw = r->raw; int ok = 0;
    if (z && b && pread(g_pt_fd, z, r->len, (off_t)r->off) == (ssize_t)r->len && vka_pw_fnv(z, r->len, VKA_PW_FNV0) == r->sum && uncompress(b, &raw, z, r->len) == Z_OK && raw == r->raw) {
        VkPipelineCacheCreateInfo ci = {VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO, .initialDataSize = raw, .pInitialData = b};
        atomic_fetch_add(&g_pt_read_ns, now_ns() - t0);
        if (vk.vkCreatePipelineCache(V.dev, &ci, NULL, &t_part_pc) == VK_SUCCESS) {
            VkPipeline part[2]; uint32_t np = 0;
            ok = gpl_shader_parts(P, G, part, &np, PART_CACHED);
            vk.vkDestroyPipelineCache(V.dev, t_part_pc, NULL);
        }
        t_part_pc = VK_NULL_HANDLE;
        atomic_fetch_add(ok ? &g_pt_loads : &g_pt_other, 1);
    } else atomic_fetch_add(&g_pt_bad, 1);
    free(z); free(b);
    uint64_t ns = now_ns() - t0, m = atomic_load(&g_pt_max);
    if (frame) spent += ns;
    atomic_fetch_add(&g_pt_ns, ns);
    while (ns > m && !atomic_compare_exchange_weak(&g_pt_max, &m, ns)) {}
    return ok;
}
static int parts_line(char *out, size_t n) {
    uint64_t l = atomic_load(&g_pt_loads), o = atomic_load(&g_pt_other), b = atomic_load(&g_pt_bad), all = l + o + b;
    return all ? snprintf(out, n, ", shader parts store (DM_VK_PARTS): %llu loaded, %llu of another state, %llu damaged, %.2f ms each (%.2f of it read and unpacked), longest %.2f", (unsigned long long)l, (unsigned long long)o,
                          (unsigned long long)b, atomic_load(&g_pt_ns) / 1e6 / all, atomic_load(&g_pt_read_ns) / 1e6 / all, atomic_load(&g_pt_max) / 1e6) : 0;
}

// ---- The pass ----
typedef struct { const ptpair *p; const uint64_t *content; int n, alone; _Atomic int next, made, none, failed; } pt_group;
static vkla_state g_pt_learned;   // the state of earlier runs' recipes, by shader (read only while the workers run)
static void pt_learn(void) {
    vkla_init(&g_pt_learned);
    for (size_t o = 0; g_pw_load && o + sizeof(pwrec) <= g_pw_load_len;) {
        pwrec r; memcpy(&r, g_pw_load + o, sizeof r); const uint8_t *kb = g_pw_load + o + sizeof r;
        if (r.kind == VKA_PW_GFX && vka_pw_rec_ok(&r, kb)) { vka_gkey k; memset(&k, 0, sizeof k); memcpy(&k, kb, r.klen < sizeof k ? r.klen : sizeof k); vka_vin_plain(&k); vkla_learn(&g_pt_learned, r.key, &k, 0); }
        o += vka_pw_size(&r);
    }
}
// One pair's parts into the store: 1 made, 0 the driver made none, -1 not written
static int pt_one(const ptpair *p, uint64_t content, int alone) {
    vka_shader *sh[VKA_NSTAGE] = {vka_shader_by_key(p->vs), vka_shader_by_key(p->fs)}; vka_layout lay; vka_gkey k[2]; int nk = 1, any = 0;
    uint8_t *b = NULL, *z = NULL; size_t raw = 0; uLongf len = 0;
    if (!vkla_guess(&g_pt_learned, p->vs, p->fs, (uint32_t)!V.vin_dyn, &k[0])) {
        memset(k, 0, sizeof k); nk = 2;
        for (int i = 0; i < nk; i++) { k[i].samples = 1; k[i].poly_mode = VK_POLYGON_MODE_FILL; k[i].vin_static = (uint32_t)!V.vin_dyn; k[i].gl_depth = !i; }
    }
    VkPipelineCacheCreateInfo ci = {VK_STRUCTURE_TYPE_PIPELINE_CACHE_CREATE_INFO};
    if (sh[0] && sh[1] && vka_nvn_stage(sh[0]->e->stage) == 0 && vka_nvn_stage(sh[1]->e->stage) == 1 && vka_layout_of(sh, 0, &lay)
        && vk.vkCreatePipelineCache(V.dev, &ci, NULL, &t_part_pc) == VK_SUCCESS) {
        t_part_alone = alone;
        for (int i = 0; i < nk; i++) {
            pstate *P = calloc(1, sizeof *P);
            if (P && pstate_fill(P, sh, &lay, &k[i])) { gpl_parts G; VkPipeline part[2] = {0}; uint32_t np = 0; gpl_keys(P, &k[i], &G); gpl_shader_parts(P, &G, part, &np, PART_STORE); any |= part[0] || part[1]; }
            pstate_free(P);
        }
        if (any && vk.vkGetPipelineCacheData(V.dev, t_part_pc, &raw, NULL) == VK_SUCCESS && raw && (b = malloc(raw)) && vk.vkGetPipelineCacheData(V.dev, t_part_pc, &raw, b) == VK_SUCCESS
            && (z = malloc(compressBound(raw)))) { len = compressBound(raw); if (compress2(z, &len, b, raw, Z_BEST_SPEED) != Z_OK) len = 0; }
        vk.vkDestroyPipelineCache(V.dev, t_part_pc, NULL); t_part_pc = VK_NULL_HANDLE;
    }
    int r = any && !len ? -1 : pt_put(p, content, z, (uint32_t)len, (uint32_t)raw) ? any : -1;
    free(b); free(z);
    return r;
}
static void *pt_main(void *a) {
    pt_group *g = a; vka_fp_host("vk-parts");
    for (int i; (i = atomic_fetch_add(&g->next, 1)) < g->n;) { int r = pt_one(&g->p[i], g->content[i], g->alone); atomic_fetch_add(r > 0 ? &g->made : r ? &g->failed : &g->none, 1); }
    return NULL;
}
// Workers now, 0 = stop here and go on in a new process. The boot hold's rule, not the compute pass's (one compile at a time on Turnip): no game runs, so nothing is submitted
// that could lose the device, and a hold's 4,335 pipelines took 8.6 minutes on four compiles where one took about 40 (the Thor, 2026-11-29; vka_pso.c gate_cap)
static int pt_slots(int limit) {
    int max = 0, maps = plat_maps_count(&max); uint64_t mb = mem_avail_mb();
    if (limit <= 0 || (max > 0 && maps >= max / 2) || (mb && mb < (uint32_t)VKA_ENV("DM_VK_PREWARM_MEM_MB", 2048))) return 0;
    return vkpg_slots(mb, maps, max, limit);
}
static int pt_room(void) {   // the store under its size and the disk not nearly full
    struct statvfs v; uint64_t mb = (uint32_t)VKA_ENV("DM_VK_PARTS_MB", PT_MB);
    return (!mb || g_pt_end >> 20 < mb) && !fstatvfs(g_pt_fd, &v) && (uint64_t)v.f_bavail * v.f_frsize >> 20 > PT_FREE_MB;
}
// The game's pairs, each once: *out malloc'd, their number
static uint32_t pt_pairs(ptpair **out) {
    const char *lib = vka_shader_lib_path(), *slash = strrchr(lib, '/'); char path[1100], line[96]; uint32_t n = 0, cap = 0; ptpair *p = NULL;
    snprintf(path, sizeof path, "%.*s/source-programs.tsv", slash ? (int)(slash - lib) : 1, slash ? lib : ".");
    FILE *f = fopen(path, "r");
    while (f && fgets(line, sizeof line, f)) {
        unsigned long long vs, fs; unsigned files;
        if (sscanf(line, "%16llx %16llx %u", &vs, &fs, &files) != 3 || !vs || !fs) continue;
        if (n == cap) { ptpair *q = realloc(p, (cap = cap ? 2 * cap : 1024) * sizeof *p); if (!q) break; p = q; }
        p[n++] = (ptpair){vs, fs};
    }
    if (f) fclose(f);
    *out = p;
    return n;
}
// How far the pass is, beside the compute pass's record and in its form (ComputeProgress.java adds the two): a full store counts as done, with the rest as skipped
static void pt_progress(uint32_t done, uint32_t n, uint32_t skipped) {
    const char *base = getenv("DM_VK_IMPORT_PROGRESS"); char path[1100], rec[120];
    if (!base || snprintf(path, sizeof path, "%s.parts", base) >= (int)sizeof path) return;
    if (!n) unlink(path);
    else vka_cache_replace(path, rec, (size_t)snprintf(rec, sizeof rec, "1 %016x %u %u %u\n", n, done, n, skipped));
}
// 0 = all there is to make is made (or the store is full), 1 = the memory or map limit: go on in a new process, -3 = not saved
__attribute__((visibility("default"))) int nxhost_vk_prepare_parts(int (*limit)(void *), void *arg) {
    if (!parts_on()) { pt_progress(0, 0, 0); return 0; }
    vka_fp_host("vk-import");
    if (!vka_init()) return -1;
    pc_open();
    ptpair *all = NULL, *p; uint32_t n = pt_pairs(&all), todo = 0, done = 0, made = 0, none = 0; int rc = 0, last = 0;
    if (!n || !gpl_on() || g_pre_adapt || !pt_open(n)) { VLOGQ(pso, "shader parts before play: none (%u pairs in the game's list, pipeline libraries %s)", n, gpl_on() ? "on" : "off"); pt_progress(0, 0, 0); free(all); return 0; }
    uint64_t *content = calloc(n, sizeof *content), t0 = now_ns(), start = g_pt_end, noted = t0;
    p = content ? all : NULL;
    for (uint32_t i = 0; p && i < n; i++) {   // the pairs still to make, in the list's order (the most used first)
        uint64_t c[2] = {vka_shader_content(all[i].vs), vka_shader_content(all[i].fs)}, h = vka_pw_fnv(c, sizeof c, VKA_PW_FNV0); uint32_t s = *pt_find(all[i].vs, all[i].fs);
        if (!c[0] || !c[1] || (s && g_pt[s - 1].content == h) || vka_pso_prep_skip(all[i].vs) || vka_pso_prep_skip(all[i].fs)) continue;
        p[todo] = all[i]; content[todo++] = h;
    }
    pt_learn();
    VLOG("shader parts before play: %u of %u pairs to make, %d earlier recipes' states known", todo, n, g_pt_learned.pre.n);
    uint32_t had = n - todo, full = 0;   // (made earlier, or not to be made)
    pt_progress(had, n, 0);
    while (p && done < todo && !rc) {
        int slots = pt_slots(limit(arg)), alone, ng = 0, nkey = 0, nt = 0; uint64_t keys[2 * PT_GROUP * VKPG_CAP_MAX]; pthread_t th[VKPG_CAP_MAX];
        if (!slots) { rc = 1; break; }
        if (!pt_room()) { VLOG("shader parts before play: the store is full or the disk nearly so (%llu MiB, DM_VK_PARTS_MB): %u pairs are left to be made in play", (unsigned long long)(g_pt_end >> 20), todo - done); full = todo - done; pt_progress(n, n, full); break; }
        if (slots != last) { VLOGQ(pso, "shader parts before play: up to %d workers at %u/%u", slots, done, todo); last = slots; }
        #define PT_ALONE(i) (vka_pso_prep_heavy(p[i].vs) || vka_pso_prep_heavy(p[i].fs))   /* a shader known to take long, or one of a group that ended the process */
        alone = PT_ALONE(done);
        while (done + ng < todo && ng < (alone ? 1 : slots * PT_GROUP) && (alone || !PT_ALONE(done + ng))) { keys[nkey++] = p[done + ng].vs; keys[nkey++] = p[done + ng].fs; ng++; }
        pt_group g = {.p = p + done, .content = content + done, .n = ng, .alone = alone};
        if (!alone) vka_pso_prep_begin(keys, nkey);
        while (nt + 1 < slots && nt + 1 < ng && !vka_compiler_thread(&th[nt], pt_main, &g)) nt++;
        pt_main(&g);
        for (int i = 0; i < nt; i++) pthread_join(th[i], NULL);
        if (!alone) vka_pso_prep_end(keys, nkey);
        done += ng; made += g.made; none += g.none;
        if (g.failed) rc = -3;
        else pt_progress(had + done, n, 0);
        if (now_ns() - noted > 30000000000ull) { noted = now_ns(); VLOGQ(pso, "shader parts before play: %u/%u, %.0f s, %llu MiB", done, todo, (noted - t0) / 1e9, (unsigned long long)((g_pt_end - start) >> 20)); }
    }
    double s = (now_ns() - t0) / 1e9;
    VLOG("shader parts before play: %u of %u pairs made in %.1f s (%.1f ms each), %u with no part, %llu bytes on disk each, result %d", made, todo, s, made ? s * 1000 / made : 0.0, none,
          (unsigned long long)(made ? (g_pt_end - start) / made : 0), rc);
    free(all); free(content);
    return rc;
}
