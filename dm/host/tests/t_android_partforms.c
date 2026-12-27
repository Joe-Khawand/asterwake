// The parts pass's real queue. Two vertex shaders (descriptor starts 16 and 32), two pixel shaders and a list of recipes.
// Stand in for the module selector and layouts. No Vulkan headers, driver or game files.
#include <stdio.h>
#include <stdlib.h>
#include "gfx/nvn/dmsh_abi_vk.h"
#include "gfx/vk_android/vka_partid.h"
#include "gfx/vk_android/vka_spvpatch.h"
#define CHECK(c) do { if (!(c)) { fprintf(stderr, "forms line %d: %s\n", __LINE__, #c); exit(1); } } while (0)
#define VLOG(...) ((void)0)
enum { VKA_NSTAGE = 8, TYPED_ASK, VK_POLYGON_MODE_FILL = 0, VKA_PAD_UNITS = 16 };
typedef struct { uint64_t vs, fs; int vertex; } ptpair;
typedef struct { uint64_t id; uint32_t len, check; } ptrec;
typedef struct { uint64_t id; } vka_layout;
typedef struct { uint64_t key, chash, tex, buf; dmsh_vk_entry *e; int lib, twins; uint32_t u, s; } vka_shader;
static struct { int clip_ctl, vin_raw, vin_dyn, tex_raw, sample_shading, dual_src;
                struct { struct { uint32_t framebufferColorSampleCounts, framebufferDepthSampleCounts; } limits; } props; } V;
static vka_shader shs[5]; static dmsh_vk_entry ent[5];
static int vka_free_parts = 1, typed, vin_reads, equal_modules, probes; static uint32_t g_pw_load_n;
static ptrec *g_pt; static uint32_t g_pt_cap, g_pt_n, *g_pt_slot; static uint8_t *g_pt_tried, *g_pw_load; static size_t g_pw_load_len;
static int vka_pass_typed(int who) { CHECK(who == TYPED_ASK); return typed; }
static int vka_pso_prep_skip(uint64_t k) { return k > 4; }
static void vka_shader_same(uint64_t *k, uint64_t *h) { (void)h; if (*k == 33) *k = 3; }
static vka_shader *vka_shader_by_key(uint64_t k) { return &shs[k]; }
static uint32_t vka_shader_lib_graphics(uint64_t **vs, uint32_t *nv, uint64_t **fs) {
    *vs = malloc(2 * sizeof **vs); *fs = malloc(2 * sizeof **fs);
    (*vs)[0] = 2; (*vs)[1] = 1; (*fs)[0] = 3; (*fs)[1] = 4; return *nv = 2;
}
static uint32_t pad_start_of(const vka_shader *s) { return (uint32_t)s->key; }
static int pt_pair(const ptpair *p, vka_shader **sh, vka_layout *lay) {
    sh[0] = &shs[p->vs]; sh[1] = p->fs ? &shs[p->fs] : NULL; lay->id = p->vs * 16; return 1;
}
static vka_layout part_layout_of(vka_shader **sh, const vka_layout *lay, int fs) { (void)sh; return fs ? *lay : (vka_layout){1}; }
static int held;
static void vka_shader_pin(vka_shader **sh, int n) { CHECK(sh[0] && n == 2 && !held); held = 1; }
static void vka_shader_unpin(vka_shader **sh, int n) { CHECK(sh[0] && n == 2 && held); held = 0; }
static int vka_shader_part_twins(vka_shader *s) { CHECK(held); return s->twins; }
static int vka_shader_vin_uses(vka_shader *v, uint32_t *u, uint32_t *s) { vin_reads++; *u = v->u; *s = v->s; return (*u | *s) != 0; }
static int vka_shader_int_uses(vka_shader *s, uint64_t *all, uint64_t *buf) { *all = s->tex; *buf = s->buf; return *all != 0; }
static uint64_t vka_shader_writes(vka_shader *s) { (void)s; return 1; }
static const dmsh_vk_module *vka_shlib_module(int lib, const dmsh_vk_entry *e, int v) {
    static const dmsh_vk_module m = {.size = 64}; (void)e; return lib >> v & 1 ? &m : NULL;
}
static int vka_shader_dual(vka_shader *s) { return !!(s->lib & 8); }
static int pt_pick(vka_shader *const *sh, const vka_layout *lay, const vka_gkey *k, int fs, uint8_t *picked, uint64_t *code) {
    (void)lay;
    *picked = fs ? vkpt_twins((sh[1]->twins & VKPT_CENTROID) && k->samples > 1, !!(sh[1]->twins & VKPT_LATE), k->a2c & 1, k->alpha_func) : !!k->vp_swz;
    if (code) {
        probes++;
        unsigned v = fs ? k->fs_variant : 0;
        if (equal_modules) v = v == 2 ? 1 : v == 3 ? 0 : v;
        uint64_t m[] = {v, *picked, fs ? 0 : k->vp_swz, fs ? 0 : k->vin_u, fs ? 0 : k->vin_s, k->tex_u[4 * fs], k->tex_s[4 * fs]};
        *code = 0;
        for (unsigned i = 0; i < sizeof m / sizeof *m; i++) if (m[i]) { *code = vka_pw_fnv(m, sizeof m, VKA_PW_FNV0); break; }
    }
    return 1;
}
static uint64_t pt_id(vka_shader *const *sh, uint64_t layout, const vka_gkey *k, int fs, uint8_t picked) {
    vka_shader *s = sh[fs];
    return vkpt_id(s->key, s->chash, layout, k, fs, 0, !V.clip_ctl && (s->e->flags & DMSH_VK_F_GL_DEPTH), picked);
}
static uint32_t *pt_find(uint64_t id) {
    uint32_t i = (uint32_t)id % g_pt_cap;
    while (g_pt_slot[i] && g_pt[g_pt_slot[i] - 1].id != id) i = (i + 1) % g_pt_cap;
    return g_pt_slot + i;
}
static uint64_t layout_key;
static int pt_layout_key(uint64_t k) { return k == layout_key; }
#include "gfx/vk_android/vka_partjobs.inc"

static void reset(void) {
    free(g_pt); free(g_pt_slot); free(g_pw_load); g_pw_load = NULL; g_pw_load_len = g_pt_n = g_pw_load_n = typed = vin_reads = equal_modules = probes = 0;
    g_pt_cap = 4; g_pt = calloc(2, sizeof *g_pt); g_pt_slot = calloc(g_pt_cap, sizeof *g_pt_slot);
    V = (typeof(V)){.clip_ctl = 1, .vin_raw = 1, .vin_dyn = 1, .sample_shading = 1, .dual_src = 1, .props.limits.framebufferColorSampleCounts = 7};
    memset(ent, 0, sizeof ent); ent[1].flags = DMSH_VK_F_GL_DEPTH; ent[3].flags = DMSH_VK_F_ALPHA_TEST;
    for (int i = 1; i <= 4; i++) shs[i] = (vka_shader){.key = i, .chash = 100 + i, .e = ent + i, .lib = 1};
}
static void add(uint64_t vs, uint64_t fs, vka_gkey k) {
    pwrec r = {.kind = VKA_PW_GFX, .key = {vs, fs}, .klen = offsetof(vka_gkey, va)};
    size_t n = vka_pw_size(&r);
    if (!g_pw_load) g_pw_load = calloc(10010, n);
    CHECK(g_pw_load_len < 10010 * n);
    memcpy(g_pw_load + g_pw_load_len, &r, sizeof r); memcpy(g_pw_load + g_pw_load_len + sizeof r, &k, r.klen); g_pw_load_len += n; g_pw_load_n++;
}
static ptplan plan(const ptpair *pairs, size_t n, unsigned total, unsigned left) {
    ptplan a; uint8_t *seen = calloc(g_pt_n + 1, 1);
    CHECK(pt_jobs(&a, pairs, (uint32_t)n, 0, 0, seen));
    CHECK(a.total == total && a.left == left && !held);
    uint8_t *requested = calloc(g_pt_n + 1, 1); uint32_t count = 0;
    for (uint32_t i = 0; i < a.n; i++) {
        const ptjob *j = a.job + i; vka_gkey k; vka_layout lay; vka_shader *sh[VKA_NSTAGE] = {0};
        CHECK(pt_pair(&j->p, sh, &lay)); pt_state(&j->form, sh, &k);
        for (int s = 0; s < 2; s++) if (j->need[s]) {
            uint8_t pick; CHECK(pt_pick(sh, &lay, &k, s, &pick, NULL));
            uint64_t id = pt_id(sh, part_layout_of(sh, &lay, s).id, &k, s, pick);
            CHECK(*pt_find(id) == j->need[s] && !requested[j->need[s]]++);
            CHECK(j->need[s] > a.had); count++;
        }
    }
    CHECK(count == left);
    count = 0; for (int i = 0; i < PT_REASONS; i++) count += a.count[i]; CHECK(count == total);
    for (uint32_t i = 0; i < a.links; i++) {
        ptname l = a.names[i]; CHECK(l.owner && l.slot && l.owner != l.slot && l.owner <= g_pt_n && l.slot <= g_pt_n);
        CHECK(!requested[l.slot] && (l.owner <= a.had || requested[l.owner]));
    }
    free(a.names); free(a.job); free(requested); free(seen); return a;
}
static int has(int v, int fs, vka_gkey k) {
    vka_shader *sh[2] = {&shs[v], &shs[fs]}; vka_layout lay = {v * 16}; uint8_t picked;
    CHECK(pt_pick(sh, &lay, &k, !!fs, &picked, NULL));
    return !!*pt_find(pt_id(sh, fs ? lay.id : 1, &k, !!fs, picked));
}
static void cases(void) {
    const ptpair pair[] = {{1, 3, 0}, {1, 3, 0}};
    reset(); plan(pair, 2, 2, 2);
    uint64_t old[2] = {g_pt[0].id, g_pt[1].id}; g_pt[0].len = 17; g_pt[1].len = 31;
    for (int i = 0; i < 10000; i++) add(1, 33, (vka_gkey){.samples = i & 1 ? 2 : 4, .a2c = i & 3, .vp_swz = i & 1, .alpha_func = i & 4 ? 5 : 3, .cfmt = {i}, .vin_u = 1});
    add(1, 3, (vka_gkey){.samples = 3});   // invalid
    ptplan a = plan(pair, 2, 7, 5);
    CHECK(a.recipes == 10000 && a.count[PT_RECIPE] == 5 && a.used == 48 && !vin_reads && probes < 32);
    CHECK(g_pt[0].id == old[0] && g_pt[1].id == old[1]);
    CHECK(has(1, 0, (vka_gkey){0}) && has(1, 0, (vka_gkey){.vp_swz = 1}));
    CHECK(has(1, 3, (vka_gkey){0}) && has(1, 3, (vka_gkey){.alpha_func = 5}) && has(1, 3, (vka_gkey){.alpha_func = 3, .a2c = 2}));
    plan(pair, 2, 7, 0);
    // Move both the records and the jobs after some are queued. Keep the first 511 distinct swizzles and their plain one.
    reset();
    for (int i = 1; i <= 1024; i++) add(1, 3, (vka_gkey){.samples = 1, .vp_swz = i & 511});
    a = plan(pair, 1, 513, 513); CHECK(a.count[PT_RECIPE] == 511 && a.n == 512);
    for (int i = 0; i < 512; i++) CHECK(has(1, 0, (vka_gkey){.vp_swz = i}));
    plan(pair, 1, 513, 0);
    // A completed old pass may have stored the forced shader first, under the ordinary ID. Recheck it and give the
    // new ID the same bytes to try. Leave both vertex parts and the other pixel shader untouched.
    reset(); const ptpair old_pairs[] = {{1, 3, 0}, {2, 4, 0}}; plan(old_pairs, 2, 4, 4);
    g_pt[1].len = 45; g_pt[1].check = 1; add(1, 3, (vka_gkey){.samples = 4, .a2c = 2});
    uint8_t seen[4] = {0}; CHECK(pt_jobs(&a, old_pairs, 2, 0, 1, seen));
    CHECK(a.total == 5 && a.left == 2 && a.n == 2 && a.job[0].need[1] == 2 && a.job[1].need[1] == 5);
    CHECK(g_pt[4].len == 45 && !g_pt[4].check && g_pt[4].id != g_pt[1].id);
    CHECK(pt_copies(&a) == 1 && a.job[0].need[1] == 5 && a.job[1].need[1] == 2);
    free(a.names); free(a.job);
    // A settings retry that was interrupted keeps the records already tried.
    uint8_t tried[5] = {1, 0, 1, 0, 1}, again[5] = {0}; g_pt_tried = tried;
    CHECK(pt_jobs(&a, old_pairs, 2, 1, 0, again) && a.total == 5 && a.left == 2 && a.n == 2);
    CHECK(a.job[0].need[1] == 2 && a.job[1].need[1] == 4); g_pt_tried = NULL;
    free(a.names); free(a.job);
    // The old predictor could lend a forced state to a pixel shader with no recipe of its own.
    reset(); plan(old_pairs, 2, 4, 4);
    g_pt[3].len = 48; g_pt[3].check = 1; add(1, 3, (vka_gkey){.samples = 4, .a2c = 2});
    memset(seen, 0, sizeof seen); CHECK(pt_jobs(&a, old_pairs, 2, 0, 1, seen));
    CHECK(a.left == 3 && a.n == 3 && a.job[1].need[1] == 4 && g_pt[3].len == 48);
    CHECK(!has(2, 4, (vka_gkey){.samples = 4, .a2c = 2}));   // a cache-only check of plain, no such new form
    free(a.names); free(a.job);
    memset(again, 0, sizeof again); tried[3] = 1; g_pt_tried = tried;
    CHECK(pt_jobs(&a, old_pairs, 2, 0, 1, again) && a.left == 1 && a.n == 1 && a.job[0].need[1] == 2);
    g_pt_tried = NULL; free(a.names); free(a.job);
    // A 2D layout's pixel shader gets every comparison of the alpha test, another shader none, and one whose comparison a recipe names already no second part
    reset(); layout_key = 3; add(1, 3, (vka_gkey){.samples = 1, .alpha_func = 5});
    a = plan(old_pairs, 2, 10, 10); CHECK(a.count[PT_ALPHA] == 6 && !a.count[PT_RECIPE]);
    for (int i = 2; i <= 7; i++) CHECK(has(1, 3, (vka_gkey){.alpha_func = i}) && !has(2, 4, (vka_gkey){.alpha_func = i}));
    CHECK(!has(1, 3, (vka_gkey){.alpha_func = 1}));
    ent[3].flags = 0; plan(old_pairs, 2, 4, 0); layout_key = 0;   // (a shader without the test's constant)
    reset(); V.sample_shading = 0; add(1, 4, (vka_gkey){.samples = 4, .a2c = 3, .alpha_func = 5}); plan(pair, 1, 3, 3);
    CHECK(!has(1, 4, (vka_gkey){.alpha_func = 5}));
    for (int mask = 0; mask < 8; mask++) for (int dual = 0; dual <= 1; dual++) {
        reset(); V.dual_src = dual; shs[3].lib |= mask << 1;
        int n = 2 + !!(mask & 1) + !!(mask & 2) + (dual && (mask & 4));
        plan(pair, 2, n, n);
        for (int i = 1; i <= 3; i++) CHECK(has(1, 3, (vka_gkey){.fs_variant = i}) == ((mask >> (i - 1) & 1) && (i < 3 || dual)));
    }
    reset(); equal_modules = 1; shs[3].lib = 15;
    a = plan(pair, 2, 3, 3); CHECK(a.links == 2 && g_pt_n == 5);   // two stored names for base and two for the same output module
    for (int i = 0; i < 4; i++) CHECK(has(1, 3, (vka_gkey){.fs_variant = i}));
    a = plan(pair, 2, 3, 0); CHECK(a.links == 2);
    for (int t = 0; t < 4; t++) {
        reset(); shs[3].twins = t;
        int n = 2 + !!(t & 1) + !!(t & 2) + (t == 3);
        for (int i = 0; i < 4; i++) add(1, 3, (vka_gkey){.samples = i & 1 ? 4 : 1, .a2c = i >> 1});
        a = plan(pair, 2, n, n); CHECK(!a.count[PT_RECIPE] && a.count[PT_BOTH] == (unsigned)(t == 3));
    }
    reset(); shs[3].twins = 3; V.props.limits.framebufferColorSampleCounts = 1;
    plan(pair, 1, 3, 3); V.props.limits.framebufferDepthSampleCounts = 5;
    CHECK(pt_samples() == 4); plan(pair, 1, 5, 2);
    reset(); shs[1].u = 1; shs[1].s = 2; plan(pair, 2, 2, 2); CHECK(!vin_reads);
    V.vin_raw = V.clip_ctl = 0; typed = 1; shs[3].tex = 3; shs[3].buf = 1;
    a = plan(pair, 2, 7, 5); CHECK(vin_reads == 1 && a.count[PT_VIN] == 2 && a.count[PT_TEXTURE] == 2);
    CHECK(has(1, 0, (vka_gkey){.vin_u = 1, .vin_s = 2}) && !has(1, 0, (vka_gkey){.vin_u = 1, .vin_s = 1}));
    reset(); ptpair *list = malloc(sizeof *list); *list = *pair; uint32_t n = pt_any(&list, 1);
    plan(list, n, 4, 4); CHECK(!has(2, 3, (vka_gkey){0}) && !has(2, 4, (vka_gkey){0}));
    add(2, 3, (vka_gkey){.samples = 1}); a = plan(list, n, 5, 1);
    CHECK(a.starts == 1 && has(2, 3, (vka_gkey){0}) && !has(2, 4, (vka_gkey){0}));
    reset(); list[0].vs = 2; a = plan(list, n, 5, 5);
    CHECK(!a.recipes && a.starts == 1 && has(1, 3, (vka_gkey){0}) && has(2, 3, (vka_gkey){0}) && !has(2, 4, (vka_gkey){0}));
    free(list);
}
// Loads through access chains from three float vec4 inputs. Unsigned arithmetic, signed through a copy, then a location used both ways.
static void inputs(void) {
    uint32_t w[] = {0x07230203, 0x10000, 0, 48, 0, 0x40047, 10, 30, 0, 0x40047, 11, 30, 1, 0x40047, 12, 30, 31,
        0x30016, 1, 32, 0x40015, 2, 32, 0, 0x40015, 3, 32, 1, 0x40017, 4, 1, 4, 0x40020, 5, 1, 4,
        0x4003b, 5, 10, 1, 0x4003b, 5, 11, 1, 0x4003b, 5, 12, 1, 0x50036, 6, 7, 0, 8,
        0x50041, 9, 13, 10, 14, 0x4003d, 1, 15, 13, 0x4007c, 2, 16, 15, 0x500c7, 2, 17, 16, 14,
        0x4003d, 4, 18, 11, 0x50051, 1, 19, 18, 1, 0x40053, 1, 20, 19, 0x4007c, 3, 21, 20, 0x4006f, 1, 22, 21,
        0x4003d, 4, 23, 12, 0x50051, 1, 24, 23, 0, 0x4007c, 2, 25, 24, 0x40070, 1, 26, 25, 0x50081, 1, 27, 24, 26};
    size_t n = sizeof w / 4; uint32_t u, s;
    vka_spv_vin_uses(w, n, &u, &s); CHECK(u == 1 && s == 2);
    vka_spv_vin_uses(w, n - 5, &u, &s); CHECK(u == 0x80000001u && s == 2);
    for (size_t i = 0; i < n; i++) { vka_spv_vin_uses(w, i, &u, &s); CHECK(!(u & s)); }
    w[3] = 0; vka_spv_vin_uses(w, n, &u, &s); CHECK(!u && !s);
}
int main(void) {
    cases(); inputs(); free(g_pt); free(g_pt_slot); free(g_pw_load);
    puts("android part forms: ok");
    return 0;
}
