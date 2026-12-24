// vka_spv_rawpage (part of vka_spvpatch.c): a raw global memory load of one word through a page table instead of a search.
//
// The library's function for a raw load (cache_raw_loads, vk_android_spv.py) is F(lo, hi): is the address in the pool table entry kept last? then load through it, else
// find the entry by the hint of its 2 MiB chunk or in 13 steps, and keep it. Turnip inlines every call, search and all: a pixel shader of 80 calls had 200 loops, half of
// its 22,000 instructions. On the Adreno 740 48 such loads that go from pool to pool took 4.3 ms at 768x432 by the hint and 17.0 by the search; this form 1.55, and 1.05
// against 1.31 when all stay in one pool (gpu-cost lookupbench, 2026-12-24).
//
// Here the last 4 KiB page is kept: is the address in it? else two reads of the page table behind the pool table (vka_gmem.h) give the device's page, or a page of zeros
// for an address in no pool (F gives 0 there). Then the load, in every case the same one.
//
// Taken only when F has vka_spv_rawgroup's form (rg_shape) with a proven entry (rg_entry), and one load of one 32-bit word. The new function
// stands beside F and keeps the page in three words of its own; a group calls F to learn the entry it kept, so a function that uses those words goes on calling F. After
// vka_spv_rawgroup, therefore.
static uint32_t rp_load(rg_t *s, const rg_fn *f, uint32_t i) { uint32_t p = s->nb++, r = s->nb++; RGE(&s->f, RGI(6, OpAccessChain), f->tp, p, f->tb, f->c0, i, RGI(4, OpLoad), s->u32, r, p); return r; }
static int rp_fits(const rg_t *s, const rg_fn *f, size_t *conv) {   // *conv: the address made a pointer; what follows it must need nothing else of the function
    const rl_mod *m = &s->m; const uint32_t *w = m->w; int loads = 0; *conv = 0;
    if (!f->tb || f->nst || !(rl_i32(m, f->ret) || rl_v4u(m, f->ret))) return 0;
    for (size_t i = f->h0; i < f->h1; i += w[i] >> 16) {
        const uint32_t *x = w + i; uint32_t op = x[0] & 0xffff, to = op == OpLoad ? 4 : x[0] >> 16;
        if (op == OpConvertUToPtr) { if (*conv) return 0; *conv = i; continue; }
        if (!*conv) continue;
        if (op == OpLoad) { if (loads++ || !rl_i32(m, x[1])) return 0; }
        else if (op != OpAccessChain && op != OpBitcast && op != OpCompositeConstruct && op != OpCopyObject) return 0;
        for (uint32_t j = 3; j < to; j++) { size_t d = x[j] < m->bound ? m->at[x[j]] : 0; if (!d || (d >= m->first_fn && (d < *conv || d >= i))) return 0; }
    }
    return *conv && loads == 1;
}
static void rp_emit(rg_t *s, const rg_fn *f, size_t a, uint32_t id, size_t conv, const uint32_t kept[3]) {   // kept: the page (two words), the device's page
    const uint32_t *w = s->m.w, U = s->u32; uint32_t lo = s->nb++, hi = s->nb++, plo = lo, phi = hi, L[3], k[2];
    for (int j = 0; j < 3; j++) L[j] = s->nb++;
    RGE(&s->f, w[a], f->ret, id, w[a + 3], w[a + 4], RGI(3, OpFunctionParameter), f->pt[0], lo, RGI(3, OpFunctionParameter), f->pt[1], hi, RGI(2, OpLabel), L[0]);
    if (f->pt[0] != U) { lo = s->nb++; RGE(&s->f, RGI(4, OpBitcast), U, lo, plo); }
    if (f->pt[1] != U) { hi = s->nb++; RGE(&s->f, RGI(4, OpBitcast), U, hi, phi); }
    uint32_t c12 = rg_const(s, 12), page = rg_op2(s, PF_ShiftRightLogical, U, lo, c12);
    for (int j = 0; j < 2; j++) { k[j] = s->nb++; RGE(&s->f, RGI(4, OpLoad), U, k[j], kept[j]); }
    uint32_t in = rg_op2(s, RL_LogicalAnd, s->tbool, rg_op2(s, OpIEqual, s->tbool, page, k[0]), rg_op2(s, OpIEqual, s->tbool, hi, k[1]));
    RGE(&s->f, RGI(3, OpSelectionMerge), L[2], 0, RGI(4, OpBranchConditional), in, L[2], L[1], RGI(2, OpLabel), L[1], RGI(3, OpStore), kept[0], page, RGI(3, OpStore), kept[1], hi);
    uint32_t chunk = rg_op2(s, 197, U, rg_op2(s, PF_ShiftLeftLogical, U, hi, rg_const(s, 32 - VKA_GMEM_CHUNK_BITS)), rg_op2(s, PF_ShiftRightLogical, U, lo, rg_const(s, VKA_GMEM_CHUNK_BITS)));
    chunk = rg_sel(s, U, rg_op2(s, RL_ULessThan, s->tbool, hi, rg_const(s, 256)), chunk, rg_const(s, 0));
    uint32_t node = rp_load(s, f, rg_op2(s, OpIAdd, U, chunk, rg_const(s, VKA_GMEM_DIR_AT)));
    uint32_t dev = rp_load(s, f, rg_op2(s, OpIAdd, U, rg_op2(s, OpIAdd, U, node, rg_op2(s, RL_BitwiseAnd, U, page, rg_const(s, VKA_GMEM_NODE - 1))), rg_const(s, VKA_GMEM_PAGES_AT)));
    uint32_t g = s->nb++; RGE(&s->f, RGI(3, OpStore), kept[2], dev, RGI(2, OpBranch), L[2], RGI(2, OpLabel), L[2], RGI(4, OpLoad), U, g, kept[2]);
    uint32_t al = rg_op2(s, 197, U, rg_op2(s, PF_ShiftLeftLogical, U, g, c12), rg_op2(s, RL_BitwiseAnd, U, lo, rg_const(s, 4095))), ah = rg_op2(s, PF_ShiftRightLogical, U, g, rg_const(s, 20));
    // F's own words for the address: its two halves made one value, then the pointer
    uint32_t c = w[conv + 3], cast[4], n = 0; while (rl_op(&s->m, c) == OpBitcast && n < 4) { cast[n++] = c; c = rl_w(&s->m, c, 3); }   // (rg_entry has seen the pair at the end)
    uint32_t v = s->nb++; RGE(&s->f, RGI(5, OpCompositeConstruct), rl_w(&s->m, c, 1), v, al, ah);
    while (n--) { uint32_t r = s->nb++; RGE(&s->f, RGI(4, OpBitcast), rl_w(&s->m, cast[n], 1), r, v); v = r; }
    s->map[w[conv + 3]] = v; rg_copy(s, conv, f->h1);
    RGE(&s->f, RGI(2, OpReturnValue), rg_get(s, f->val), RGI(1, OpFunctionEnd));
}
uint32_t *vka_spv_rawpage(const uint32_t *w, size_t nw, size_t *out_nw, int *calls) {
    rg_t S = {.m = {w, nw, nw, 0, NULL}}, *s = &S; rl_mod *m = &s->m; size_t ep = 0, nf = 0, conv; vec_t o = {0}; int any = 0; uint32_t *to = NULL; *out_nw = 0; *calls = 0;
    if (nw < 5 || w[0] != 0x07230203 || w[3] > (1u << 22)) return NULL;
    for (size_t i = 5; i < nw; i += w[i] >> 16) { if (!(w[i] >> 16) || i + (w[i] >> 16) > nw) return NULL; any |= (w[i] & 0xffff) == OpConvertUToPtr; nf += (w[i] & 0xffff) == OpFunction; }
    if (!rg_read(s, &ep, any, nf) || !(to = calloc(s->nfn, sizeof *to))) goto out;
    uint32_t kept[3], pr = s->nb++, none = rg_const(s, ~0u); RGE(&s->d, RGI(4, OpTypePointer), pr, SCPrivate, s->u32);
    for (int j = 0; j < 3; j++) { kept[j] = s->nb++; RGE(&s->d, RGI(5, OpVariable), pr, kept[j], SCPrivate, none); }   // (no page has that number)
    for (size_t k = 0; k < s->nfn; k++) if (rp_fits(s, s->fn + k, &conv)) { to[k] = s->nb++; rp_emit(s, s->fn + k, m->at[s->fn[k].fn], to[k], conv, kept); }
    int uses = 0;
    for (size_t i = m->first_fn; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16, id = op == OpFunctionCall && len == 6 && w[i + 3] < m->bound ? s->isfn[w[i + 3]] : 0;
        if (op == OpFunction) { uses = 0; for (size_t j = i; (w[j] & 0xffff) != OpFunctionEnd; j += w[j] >> 16) for (size_t k = 0; k < s->nfn; k++) for (int q = 0; q < 6; q++) uses |= rl_uses(w + j, s->fn[k].kept[q]); }
        s->bad |= !put_n(&s->o, w + i, len);
        if (id && to[id - 1] && !uses && !s->bad) { s->o.w[s->o.n - len + 3] = to[id - 1]; ++*calls; }
    }
    if (s->bad || !*calls) goto out;
    size_t dn = w[1] >= 0x10400 ? 3 : 0, el = w[ep] >> 16; if (el + dn > 0xffff) goto out;   // (SPIR-V 1.4: the entry point lists every global variable it uses)
    int bad = !put_n(&o, w, ep) || !put(&o, RGI(el + dn, OpEntryPoint)) || !put_n(&o, w + ep + 1, el - 1) || !put_n(&o, kept, dn) || !put_n(&o, w + ep + el, m->first_fn - ep - el);
    bad |= !put_n(&o, s->d.w, s->d.n) || !put_n(&o, s->o.w, s->o.n) || !put_n(&o, s->f.w, s->f.n);
    if (bad) { free(o.w); o.w = NULL; } else { o.w[3] = s->nb; *out_nw = o.n; }
out:
    if (!o.w) *calls = 0;
    free(to); rg_free(s); return o.w;
}
