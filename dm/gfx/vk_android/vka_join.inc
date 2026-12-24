// ---------- Jobs of one shader in one dispatch (DM_VK_CS_JOIN; included by vka_draw.c) ----------
// A GPU may run the workgroups of one dispatch side by side, but the Adreno 740 runs dispatches one after another, whatever their size (32 workgroups: 81 to 95 us in one dispatch,
// 675 to 2,654 us in 32). PRAGMATA's corridor has rows of up to 69 dispatches of one shader, a workgroup or a few each, with no barrier between them. NVN gives such a row no order, so
// up to VKA_MEMU_MANY_MAX of its jobs become one dispatch of x by y by jobs (vka_spv_many): the shader takes each buffer that differs between jobs from an array, by WorkgroupId.z.
// A job is held here with its descriptor writes; what ends the row records it: another shader or size, a replay command that is not plain state (vka_exec.c), or, as the net under
// both, any command of the replay's (vka_gbar.c). A program is held only once two of its jobs came in a row. Its textures and images must be the same in all jobs of a dispatch.
// Not joined: indirect dispatches, z above 1, spilled shared memory, texture pools, retyped images, and shaders vka_spv_many refuses
enum { JOIN_BINDS = 24, JOIN_PROGS = 64, JOIN_FORMS = 3 };   // JOIN_FORMS: modules made for one program while its set of differing buffers grows; the last has every buffer in an array
typedef struct { const vka_shader *of; uint64_t same; vka_shader *cs; vka_layout lay; int forms, no; } join_prog;   // same: bit b = set 0's binding b was the same in every job of each row so far
static join_prog g_jp[JOIN_PROGS];
static struct {
    VkCommandBuffer cb; vka_shader *sh; join_prog *g; vka_layout lay; VkPipeline p; uint32_t x, y, nw;
    VkWriteDescriptorSet w[JOIN_BINDS]; VkDescriptorImageInfo ii[JOIN_BINDS]; VkBufferView bv[JOIN_BINDS]; VkDescriptorBufferInfo bi[JOIN_BINDS][VKA_MEMU_MANY_MAX];
} J;
int vka_join_n;   // the jobs held (the replay thread's)
static join_prog *join_find(const vka_shader *sh, int add) {
    for (int k = 0, i = (int)(sh->key % JOIN_PROGS); k < JOIN_PROGS; k++, i = (i + 1) % JOIN_PROGS) {
        if (g_jp[i].of == sh) return g_jp[i].no ? NULL : &g_jp[i];
        if (!g_jp[i].of) { if (!add) return NULL; g_jp[i] = (join_prog){.of = sh, .same = ~0ull}; return &g_jp[i]; }
    }
    return NULL;   // ponytail: the first 64 programs of a session; PRAGMATA has about 10
}
// The program's module for its present set of differing buffers. 0: not to be had
static int join_make(join_prog *g, vka_shader *s) {
    unsigned ub = 0, sb = 0, all = 0; const VkPhysicalDeviceLimits *l = &V.props.limits; const unsigned most = VKA_MEMU_MANY_MAX;
    if (++g->forms >= JOIN_FORMS || V.cs_join > 1) for (unsigned i = 0; i < s->e->bind_count; i++)
        if (s->b[i].set == DMSH_VK_SET_DRAW && s->b[i].binding < 64 && (s->b[i].desc == VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER || s->b[i].desc == VK_DESCRIPTOR_TYPE_STORAGE_BUFFER)) g->same &= ~(1ull << s->b[i].binding);
    #define JOIN_ARR(b) ((b)->set == DMSH_VK_SET_DRAW && (b)->binding < 64 && !(g->same >> (b)->binding & 1))
    char err[256] = "more buffers than the device takes"; size_t nb = 0, on = 0; uint32_t *w = NULL, *o = NULL; g->cs = NULL;
    for (unsigned i = 0; i < s->e->bind_count; i++) {
        const dmsh_vk_bind *b = &s->b[i]; if (b->set != DMSH_VK_SET_DRAW) continue;
        unsigned c = JOIN_ARR(b) ? most : b->count ? b->count : 1; all += c;
        if (b->desc == VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER) ub += c; else if (b->desc == VK_DESCRIPTOR_TYPE_STORAGE_BUFFER) sb += c;
    }
    if (V.cs_join > 1 || (ub <= l->maxPerStageDescriptorUniformBuffers && ub <= l->maxDescriptorSetUniformBuffers && sb <= l->maxPerStageDescriptorStorageBuffers &&
                          sb <= l->maxDescriptorSetStorageBuffers && all <= l->maxPerStageResources)) {   // (2, a test: the Mac's drivers take more buffers than the limits they give)
        w = vka_shader_memu_words(s, &nb, err, sizeof err); if (w) o = vka_spv_many(w, nb / 4, g->same, &on, err, sizeof err);
    }
    VkShaderModuleCreateInfo ci = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = on * 4, .pCode = o}; VkShaderModule mod = VK_NULL_HANDLE;
    vka_shader *v = o ? calloc(1, sizeof *v + sizeof(dmsh_vk_entry) + s->e->bind_count * sizeof *s->b) : NULL;
    if (v && !vk.vkCreateShaderModule(V.dev, &ci, NULL, &mod)) {
        dmsh_vk_entry *e = (dmsh_vk_entry *)(v + 1); dmsh_vk_bind *b = (dmsh_vk_bind *)(e + 1);
        vka_shader_own_init(v, s, mod); v->joined = 1; v->chash = 0; *e = *s->e; memcpy(b, s->b, e->bind_count * sizeof *b);
        e->key = v->key = s->key ^ 0x4a4f494e4a4f494eull ^ (uint64_t)g->forms;
        for (unsigned i = 0; i < e->bind_count; i++) if (JOIN_ARR(&b[i])) b[i].count = most;
        v->e = e; v->b = b;
        vka_shader *sh[VKA_NSTAGE] = {[5] = v}; if (vka_layout_of(sh, 1, &g->lay) && !g->lay.push) g->cs = v;   // (over 32 descriptors: never pushed on Turnip. v stays: the layout table has it)
    } else free(v);
    #undef JOIN_ARR
    free(w); free(o);
    static int n; if (++n <= 40) VLOGQ(draw, "compute shader %016llx: %s (DM_VK_CS_JOIN; %u descriptors)", (unsigned long long)s->key, g->cs ? "its jobs in a row may share a dispatch" : err, all);
    if (!g->cs) g->no = 1;
    return g->cs != NULL;
}
static int join_bind(const vka_layout *lay, VkPipeline p) {   // J.w's writes, whole: J is apart from g_w, which the caller may be filling
    if (lay->push) vk.vkCmdPushDescriptorSetKHR(J.cb, VK_PIPELINE_BIND_POINT_COMPUTE, lay->layout, 0, J.nw, J.w);
    else {
        VkDescriptorSet set = vka_set_alloc(lay->set0); if (!set) return 0;
        for (uint32_t k = 0; k < J.nw; k++) J.w[k].dstSet = set;
        vk.vkUpdateDescriptorSets(V.dev, J.nw, J.w, 0, NULL);
        vk.vkCmdBindDescriptorSets(J.cb, VK_PIPELINE_BIND_POINT_COMPUTE, lay->layout, 0, 1, &set, 0, NULL);
    }
    g_pd[1].n = 0;   // (the replay's last compute push is forgotten)
    vk.vkCmdBindPipeline(J.cb, VK_PIPELINE_BIND_POINT_COMPUTE, p);
    return 1;
}
void vka_join_flush(void) {
    enum { skip_dispatch = 1 };   // (COUNT_SKIP)
    int n = vka_join_n; if (!n) return;
    vka_join_n = 0;   // first: the commands below come through vka_gbar.c's net
    if (J.cb != g_cb) return;   // (a recording given up after a hang)
    join_prog *g = J.g; VkPipeline p = VK_NULL_HANDLE;
    if ((n > 1 || V.cs_join > 1) && !g->no) {
        uint64_t same = g->same;
        for (uint32_t k = 0; k < J.nw; k++) if (J.w[k].pBufferInfo) for (int i = 1; i < n; i++) if (memcmp(&J.bi[k][i], &J.bi[k][0], sizeof J.bi[k][0])) { same &= ~(1ull << J.w[k].dstBinding); break; }
        if ((same == g->same && g->cs) || (g->same = same, join_make(g, J.sh))) p = V.cs_join > 1 ? vka_cs_pipeline(g->cs, &g->lay) : vka_cs_pipeline_spare(g->cs, &g->lay);
    }
    vka_crumb(J.cb, CR_DISPATCH, J.sh->key);
    if (vka_gp_active) vka_gp_note('c', J.sh->key, 0, (uint64_t)J.x * J.y * (uint64_t)n);
    if (p) {
        for (uint32_t k = 0; k < J.nw; k++) if (J.w[k].pBufferInfo && !(g->same >> J.w[k].dstBinding & 1)) {
            for (int i = n; i < VKA_MEMU_MANY_MAX; i++) J.bi[k][i] = J.bi[k][0];   // (every element is a valid buffer)
            J.w[k].descriptorCount = VKA_MEMU_MANY_MAX;
        }
        if (join_bind(&g->lay, p)) { vk.vkCmdDispatch(J.cb, J.x, J.y, (uint32_t)n); g_join_jobs += (uint64_t)n; g_join_disp++; } else COUNT_SKIP(VKS_BIND);
    } else for (int i = 0; i < n; i++) {
        for (uint32_t k = 0; k < J.nw; k++) if (J.w[k].pBufferInfo) J.w[k].pBufferInfo = &J.bi[k][i];
        if (join_bind(&J.lay, J.p)) vk.vkCmdDispatch(J.cb, J.x, J.y, 1); else COUNT_SKIP(VKS_BIND);
    }
}
// The job whose writes are in g_w, held. 0: not one to hold (what was held before is recorded)
static int join_add(join_prog *g, vka_shader *sh, const vka_layout *lay, VkPipeline p, uint32_t x, uint32_t y) {
    int ok = g_w.n > 0 && g_w.n <= JOIN_BINDS;
    for (uint32_t k = 0; ok && k < g_w.n; k++) {
        const VkWriteDescriptorSet *w = &g_w.w[k];
        ok = w->descriptorCount == 1 && !w->dstArrayElement && w->dstBinding < 64 && (w->pBufferInfo ? w->pBufferInfo->buffer != VK_NULL_HANDLE : w->pImageInfo ? w->pImageInfo->imageView != VK_NULL_HANDLE : w->pTexelBufferView && *w->pTexelBufferView);
    }
    int fits = ok && vka_join_n && J.sh == sh && J.p == p && J.lay.layout == lay->layout && J.x == x && J.y == y && J.nw == g_w.n;
    for (uint32_t k = 0; fits && k < g_w.n; k++) {
        const VkWriteDescriptorSet *w = &g_w.w[k], *h = &J.w[k];
        fits = w->dstBinding == h->dstBinding && w->descriptorType == h->descriptorType && !w->pBufferInfo == !h->pBufferInfo && !w->pImageInfo == !h->pImageInfo &&
               (!w->pImageInfo || (w->pImageInfo->imageView == J.ii[k].imageView && w->pImageInfo->sampler == J.ii[k].sampler && w->pImageInfo->imageLayout == J.ii[k].imageLayout)) &&
               (w->pBufferInfo || w->pImageInfo || *w->pTexelBufferView == J.bv[k]);
    }
    if (vka_join_n && !fits) vka_join_flush();
    if (!ok) return 0;
    if (!vka_join_n) { J.cb = g_cb; J.sh = sh; J.g = g; J.lay = *lay; J.p = p; J.x = x; J.y = y; J.nw = g_w.n; }
    for (uint32_t k = 0; k < g_w.n; k++) {
        const VkWriteDescriptorSet *w = &g_w.w[k];
        if (w->pBufferInfo) J.bi[k][vka_join_n] = *w->pBufferInfo;
        if (vka_join_n) continue;
        J.w[k] = *w;
        if (w->pBufferInfo) J.w[k].pBufferInfo = J.bi[k]; else if (w->pImageInfo) { J.ii[k] = *w->pImageInfo; J.w[k].pImageInfo = &J.ii[k]; } else { J.bv[k] = *w->pTexelBufferView; J.w[k].pTexelBufferView = &J.bv[k]; }
    }
    if (++vka_join_n == VKA_MEMU_MANY_MAX) vka_join_flush();
    return 1;
}
