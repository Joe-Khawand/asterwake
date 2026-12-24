// vka_spv_match (part of vka_spvpatch.c): "which lanes of the warp hold my value" (Ampere's MATCH) with a loop over the values, not over the lanes.
//
// The translator makes the mask from 32 shuffles: for each lane k of the own 32, (value of lane k == mine) << k, all ORed. Adreno has no shuffle, so Turnip loops for each
// of them: 32 loops, of two rounds or more in a wave of 64 or 128 lanes. RE Engine asks it in its material shaders ("do most of my lanes use one material?"), and there and
// in what hangs on it lay two fifths of the instructions.
//
// Here the mask is one call of m(v): take the first lane's value, ballot the lanes that hold it, let those leave with the ballot, go on with the rest. One round while all
// lanes agree, one more for each other value. The own 32 lanes' word of the ballot is the mask. The bits are the same for every lane that takes part; a lane that does not
// has a 0 here, where a shuffle from it is undefined (SPIR-V), so no shader can count on it.
// Only the whole chain is taken: k = 0..31 in order, one value, one scope, every index (own lane & ~31) | k. The shuffles then have no user, and the driver drops them.
enum { OpCapability_ = 17, OpTypeFunction_ = 33, OpBitwiseOr_ = 197 };
typedef struct { uint32_t v[2], scope, var, type; } mt_t;   // the value (or both halves of a 64-bit one), the subgroup scope, SubgroupLocalInvocationId's variable, the mask's type
static uint32_t mt_bits(const rl_mod *m, uint32_t id) { while (rl_op(m, id) == OpBitcast) id = rl_w(m, id, 3); return id; }
static int mt_const(const rl_mod *m, uint32_t id, uint32_t *v) { if (rl_op(m, id) != OpConstant || !rl_i32(m, rl_w(m, id, 1))) return 0; *v = rl_w(m, id, 3); return 1; }
static int mt_bin(const rl_mod *m, uint32_t id, uint32_t op, uint32_t c, uint32_t *other) {   // id = other op c
    uint32_t v; if (rl_op(m, id) != op) return 0;
    for (int k = 3; k < 5; k++) if (mt_const(m, rl_w(m, id, k), &v) && v == c) { *other = mt_bits(m, rl_w(m, id, 7 - k)); return 1; }
    return 0;
}
static int mt_same(const rl_mod *m, uint32_t c, uint32_t k, uint32_t lane, mt_t *t, int h) {   // c = lane k's value h is mine
    uint32_t a, b, s, i; if (rl_op(m, c) != OpIEqual) return 0;
    a = mt_bits(m, rl_w(m, c, 3)); b = mt_bits(m, rl_w(m, c, 4)); s = rl_op(m, a) == OpGNUShuffle ? a : b; if (rl_op(m, s) != OpGNUShuffle) return 0;
    if (s == b) b = a;
    if (mt_bits(m, rl_w(m, s, 4)) != b || !rl_i32(m, rl_w(m, b, 1)) || (t->v[h] && t->v[h] != b) || (t->scope && t->scope != rl_w(m, s, 3))) return 0;
    t->v[h] = b; t->scope = rl_w(m, s, 3); i = mt_bits(m, rl_w(m, s, 5));
    if (k && !mt_bin(m, i, OpBitwiseOr_, k, &i)) return 0;
    return mt_bin(m, i, RL_BitwiseAnd, ~31u, &i) && rl_op(m, i) == OpLoad && rl_w(m, i, 3) == lane;
}
static int mt_lane(const rl_mod *m, uint32_t sel, uint32_t k, uint32_t lane, mt_t *t) {   // sel = the value of lane k is mine ? 1 << k : 0
    uint32_t a, b, c; if (rl_op(m, sel) != OpSelect || !mt_const(m, rl_w(m, sel, 4), &a) || !mt_const(m, rl_w(m, sel, 5), &b) || a != 1u << k || b) return 0;
    c = rl_w(m, sel, 3);
    if (rl_op(m, c) != RL_LogicalAnd) return !t->v[1] && mt_same(m, c, k, lane, t, 0);
    return (k == 31 || t->v[1]) && mt_same(m, rl_w(m, c, 3), k, lane, t, 0) && mt_same(m, rl_w(m, c, 4), k, lane, t, 1);
}
static int mt_chain(const rl_mod *m, uint32_t id, uint32_t lane, mt_t *t) {   // id = the OR of all 32
    memset(t, 0, sizeof *t); t->type = rl_w(m, id, 1);
    for (uint32_t k = 31; k; k--) {
        if (rl_op(m, id) != OpBitwiseOr_) return 0;
        uint32_t a = mt_bits(m, rl_w(m, id, 3)), b = mt_bits(m, rl_w(m, id, 4)), v;
        if (rl_op(m, b) != OpSelect || !mt_const(m, rl_w(m, b, 4), &v) || v != 1u << k) { uint32_t x = a; a = b; b = x; }
        if (!mt_lane(m, b, k, lane, t)) return 0;
        id = a;
    }
    return mt_lane(m, id, 0, lane, t);
}
uint32_t *vka_spv_match(const uint32_t *w, size_t nw, size_t *out_nw, int *masks) {
    rl_mod M = {w, nw, nw, 0, NULL}, *m = &M; vec_t o = {0}, d = {0}, f = {0}; int bad = 0, cap = 0, any = 0; uint32_t nb, lane = 0, tbool = 0, u32 = 0, v4 = 0, fn[4] = {0}, ty[4] = {0}, sc[4] = {0}, tw[4] = {0}; int nf = 0; *out_nw = 0; *masks = 0;
    if (nw < 5 || w[0] != 0x07230203 || w[3] > (1u << 22)) return NULL;
    for (size_t i = 5; i < nw; i += w[i] >> 16) { if (!(w[i] >> 16) || i + (w[i] >> 16) > nw) return NULL; any += (w[i] & 0xffff) == OpGNUShuffle; }
    if (any < 32 || !(m->at = calloc(w[3] + 1, 4))) return NULL;
    m->bound = w[3]; nb = w[3];
    for (size_t i = 5; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16, r = 0;
        if (op == OpFunction && m->first_fn == nw) m->first_fn = i;
        if (op == OpCapability_) cap |= w[i + 1] == 64;   // GroupNonUniformBallot
        if (op == OpDecorate && len == 4 && w[i + 2] == 11 && w[i + 3] == 41) lane = w[i + 1];   // BuiltIn SubgroupLocalInvocationId
        if (i < m->first_fn) { if (op >= OpTypeVoid && op <= OpTypeForwardPointer && len >= 2) r = w[i + 1]; else if (((op >= OpConstantTrue && op <= OpSpecConstantOp) || op == OpVariable) && len >= 3) r = w[i + 2]; }
        else if (op == OpLabel) r = w[i + 1];
        else if (!no_result(op) && len >= 3) r = w[i + 2];
        if (r && r < m->bound) m->at[r] = (uint32_t)i;
        if (op == OpTypeBool) tbool = r; if (op == OpTypeInt && w[i + 2] == 32 && !w[i + 3]) u32 = r; if (op == OpTypeVector && w[i + 2] == u32 && u32 && w[i + 3] == 4) v4 = r;
    }
    if (!cap || !lane || !tbool || !u32 || !v4) goto out;
#define ME(v, ...) do { const uint32_t x_[] = {__VA_ARGS__}; bad |= !put_n(v, x_, sizeof x_ / 4); } while (0)
#define MI(n, op) ((uint32_t)(n) << 16 | (uint32_t)(op))
    for (size_t i = m->first_fn; i < nw && !bad; i += w[i] >> 16) {
        const uint32_t *x = w + i; mt_t t; int k = 0;
        if ((x[0] & 0xffff) != OpBitwiseOr_ || !mt_chain(m, x[2], lane, &t)) { bad |= !put_n(&o, x, x[0] >> 16); continue; }
        const uint32_t T = rl_w(m, t.v[0], 1), two = t.v[1] != 0;
        if (two && rl_w(m, t.v[1], 1) != T) { bad |= !put_n(&o, x, x[0] >> 16); continue; }
        while (k < nf && (ty[k] != T || sc[k] != t.scope || tw[k] != two)) k++;
        if (k == 4) { bad |= !put_n(&o, x, x[0] >> 16); continue; }   // (a fifth form: left as it is)
        if (k == nf) {
            uint32_t ft = 0; nf++; ty[k] = T; sc[k] = t.scope; tw[k] = two; fn[k] = nb++;
            // a function type is declared once: the module's own, or one made here
            for (size_t j = 5; j < m->first_fn && !ft; j += w[j] >> 16) if (w[j] == MI(4 + two, OpTypeFunction_) && w[j + 2] == u32 && w[j + 3] == T && (!two || w[j + 4] == T)) ft = w[j + 1];
            for (size_t j = 0; j < d.n && !ft; j += d.w[j] >> 16) if (d.w[j] == MI(4 + two, OpTypeFunction_) && d.w[j + 3] == T) ft = d.w[j + 1];
            if (!ft) { ft = nb++; if (two) ME(&d, MI(5, OpTypeFunction_), ft, u32, T, T); else ME(&d, MI(4, OpTypeFunction_), ft, u32, T); }
            uint32_t n = nb, zero = n, one = n + 1, five = n + 2, most = n + 3, p = n + 4, E = n + 5, L = n + 6, B = n + 7, C = n + 8, R = n + 9, c = n + 10, c2 = n + 11, first = n + 12, eq = n + 13, bal = n + 14, over = n + 15, end = n + 16, ln = n + 17, half = n + 18, r = n + 19, p2 = n + 20, first2 = n + 21, eq1 = n + 22, eq2 = n + 23; nb += 24;
            ME(&d, MI(4, OpConstant), u32, zero, 0, MI(4, OpConstant), u32, one, 1, MI(4, OpConstant), u32, five, 5, MI(4, OpConstant), u32, most, 128);
            ME(&f, MI(5, OpFunction), u32, fn[k], 0, ft, MI(3, OpFunctionParameter), T, p); if (two) ME(&f, MI(3, OpFunctionParameter), T, p2);
            ME(&f, MI(2, OpLabel), E, MI(4, OpLoad), u32, ln, lane, MI(5, 194), u32, half, ln, five, MI(2, OpBranch), L,
               MI(2, OpLabel), L, MI(7, OpPhi), u32, c, zero, E, c2, C, MI(4, OpLoopMerge), R, C, 2, MI(2, OpBranch), B,   // (not unrolled)
               MI(2, OpLabel), B, MI(5, OpGNUBroadcastFirst), T, first, t.scope, p, MI(5, OpIEqual), tbool, two ? eq1 : eq, first, p);
            if (two) ME(&f, MI(5, OpGNUBroadcastFirst), T, first2, t.scope, p2, MI(5, OpIEqual), tbool, eq2, first2, p2, MI(5, RL_LogicalAnd), tbool, eq, eq1, eq2);
            ME(&f, MI(5, OpGNUBallot), v4, bal, t.scope, eq, MI(5, 77), u32, r, bal, half,   // (77: OpVectorExtractDynamic; in the round, so that a lane that left keeps its own round's word)
               MI(5, OpIAdd), u32, c2, c, one, MI(5, RL_UGreaterThanEqual), tbool, over, c2, most, MI(5, RL_LogicalOr), tbool, end, eq, over,   // (each round at least the first lane leaves: 128 are enough, whatever a driver does)
               MI(4, OpBranchConditional), end, R, C, MI(2, OpLabel), C, MI(2, OpBranch), L, MI(2, OpLabel), R, MI(2, OpReturnValue), r, MI(1, OpFunctionEnd));
        }
        uint32_t r = x[1] == u32 ? x[2] : nb++; ME(&o, MI(5 + two, OpFunctionCall), u32, r, fn[k], t.v[0]); if (two) ME(&o, t.v[1]);
        if (r != x[2]) ME(&o, MI(4, OpBitcast), x[1], x[2], r);
        ++*masks;
    }
#undef ME
#undef MI
    if (bad || !*masks) goto out;
    { vec_t z = {0}; bad = !put_n(&z, w, m->first_fn) || !put_n(&z, d.w, d.n) || !put_n(&z, o.w, o.n) || !put_n(&z, f.w, f.n); free(o.w); o = z; if (!bad) { o.w[3] = nb; *out_nw = o.n; } }
    free(d.w); free(f.w); free(m->at); if (bad) { free(o.w); *masks = 0; return NULL; }
    return o.w;
out:
    free(o.w); free(d.w); free(f.w); free(m->at); *masks = 0; return NULL;
}
