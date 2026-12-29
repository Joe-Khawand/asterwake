// Compile the render-pass and descriptor paths used by the image replays.
#include <assert.h>
// The Apple SDK deprecates sprintf, used by a renderer diagnostic.
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
#include "vka_draw.c"
#pragma clang diagnostic pop

#define LINEAR ((VkSampler)(uintptr_t)1)
#define NEAREST ((VkSampler)(uintptr_t)2)
// Both shader variants return the same module. Only the pool choice changes.
static int modules_read;
static const uint32_t module[] = {
    0x07230203, 0x10000, 0, 45, 0,
    4u<<16|71, 1, 33, 0,   4u<<16|71, 2, 33, 12,  // image array and scalar
    4u<<16|71, 3, 33, 13,  4u<<16|71, 4, 33, 14,  // sampler array and scalar
    4u<<16|71, 5, 33, 0,   4u<<16|71, 5, 34, 1,   // same binding number in the pool set
    4u<<16|71, 6, 33, 15,  4u<<16|71, 7, 33, 16,
    4u<<16|43, 20, 8, 1,
    5u<<16|65, 20, 22, 1, 30,  5u<<16|65, 20, 23, 3, 30,
    4u<<16|61, 20, 24, 22, 4u<<16|61, 20, 25, 23, 5u<<16|86, 20, 26, 24, 25,
    4u<<16|61, 20, 27, 2,  4u<<16|61, 20, 28, 4,  5u<<16|86, 20, 29, 27, 28,
    5u<<16|86, 20, 31, 24, 28,  // the scalar sampler can also sample any image array element
    5u<<16|65, 20, 32, 5, 30,   4u<<16|61, 20, 33, 32, 4u<<16|61, 20, 34, 6, 5u<<16|86, 20, 35, 33, 34,
    5u<<16|65, 20, 36, 1, 8,    4u<<16|61, 20, 37, 36, 4u<<16|61, 20, 38, 7, 5u<<16|86, 20, 39, 37, 38
};
const dmsh_vk_module *vka_shlib_module(const vka_shlib *l, const dmsh_vk_entry *e, int variant) {
    static dmsh_vk_module mod; return &mod;
}
uint32_t *vka_shlib_spirv(const vka_shlib *l, const dmsh_vk_module *m, size_t *bytes, char *err, size_t n) {
    uint32_t *w = malloc(sizeof module); memcpy(w, module, sizeof module);
    modules_read++; *bytes = sizeof module; return w;
}

// The array exchanges the two registered 2D images. Match each shader
// resource's numeric class to its view so it samples those bits directly.
static void image_array(vka_res *r, int integer_first) {
    vka_res *integer = &r[integer_first ? 1 : 4];
    vka_res *color = &r[integer_first ? 4 : 1];
    integer->tid = 1;
    integer->dim = 1 | DMSH_VK_DIM_UINT;
    color->tid = 2;
    color->dim = 1;
}

void write_samplers(void) {
    vka_res r[] = {
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLER, .binding=13, .sid=1},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,.binding=0,.what=VKA_R_TEX},
        {.desc=VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,.binding=10,.what=VKA_R_TEX,.dim=1,.tid=2,.sid=1},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLER,.binding=13,.elem=1,.sid=1},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,.binding=0,.elem=1,.what=VKA_R_TEX},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,.binding=12,.what=VKA_R_TEX,.dim=1,.tid=2},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLER,.binding=14,.sid=1},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLER,.binding=15,.sid=1},
        {.desc=VK_DESCRIPTOR_TYPE_SAMPLER,.binding=16,.sid=1}
    };
    dmsh_vk_entry entry = {0}; vka_shlib lib = {0}; vka_shader sh = {.e=&entry,.lib=&lib};
    vka_shader pool_shader = sh;
    static vka_dstate state;
    g_cb = vka_rp_cb();
    int pool = 0;
#define WRITE(count, filter) do { \
    g_w.n = 0; \
    assert(stage_write_descriptors(&state, 1, pool ? &pool_shader : &sh, \
                                   r, count, pool, NULL, filter, 0)); \
} while (0)
    image_array(r, 1);
    WRITE(3, 0); assert(g_w.ii[0].sampler == LINEAR);
    WRITE(3, 1); assert(g_w.ii[0].sampler == NEAREST && g_w.ii[2].sampler == LINEAR && !modules_read);
    WRITE(7, 1); assert(g_w.ii[0].sampler == NEAREST && g_w.ii[3].sampler == LINEAR && g_w.ii[6].sampler == NEAREST);
    image_array(r, 0);
    WRITE(7, 1); assert(g_w.ii[0].sampler == LINEAR && g_w.ii[3].sampler == NEAREST && g_w.ii[6].sampler == NEAREST);
    assert(modules_read == 1);
    pool = 1; WRITE(9, 1); assert(g_w.ii[7].sampler == LINEAR && g_w.ii[8].sampler == NEAREST);
    image_array(r, 1);
    WRITE(9, 1); assert(g_w.ii[0].sampler == NEAREST && g_w.ii[7].sampler == LINEAR && g_w.ii[8].sampler == LINEAR);
    assert(modules_read == 2);
#undef WRITE
}

static void begin_paint(VkCommandBuffer cb, const VkRenderingInfo *info) {
    assert(cb == g_cb && info->colorAttachmentCount == 1);
    assert(info->pColorAttachments->imageView && info->pColorAttachments->loadOp == VK_ATTACHMENT_LOAD_OP_LOAD);
    assert(info->renderArea.extent.width == 260 && info->renderArea.extent.height == 260);
}
static void end_paint(VkCommandBuffer cb) { assert(cb == g_cb); }
void bind_published(vka_img *im, tex_t *t) {
    static vka_dstate state;
    vka_shader *shaders[VKA_NSTAGE] = {0};
    p_set_rt rt = {.n = 1, .color = {t}};
    g_cb = vka_rp_cb();
    vk.vkCmdBeginRendering = begin_paint;
    vk.vkCmdEndRendering = end_paint;
    assert(rp_begin(&rt, 1, NULL, 0, &state, 0, shaders) == 1);
    assert(R.nci == 1 && R.cim[0] == im);
    vka_rp_end();
}

#include "draw_host.inc"
