// SPDX-License-Identifier: MIT
// Adapted from Royal-Leiru/evenwake 9d81a8d2f. Track one reflection cube by texture serial.
// An unrelated render target, an incomplete first rotation and a new texture must draw.
#pragma once
#include "gpu/nvn_obj.h"

typedef struct {
    uint64_t serial, frame[6];
    unsigned every, seen, visits[6], skip[6];
} oot_cube;

static inline int oot_cube_skip(oot_cube *c, const p_set_rt *rt, uint64_t frame, unsigned every) {
    if (every != 2 && every != 4) { c->every = 0; return 0; }
    if (!rt || rt->n != 1 || !rt->depth || !rt->color[0] || !rt->has_cview[0]) return 0;
    const tex_t *t = rt->color[0];
    const view_t *v = &rt->cview[0];
    unsigned face = v->min_layer;
    if (!t->serial || t->d.width != 128 || t->d.height != 128 || t->d.target != NVN_TEXTURE_TARGET_CUBEMAP ||
        !v->set_layers || v->nlayers != 1 || face >= 6 || (v->set_levels && v->base_level)) return 0;
    if (c->serial != t->serial || c->every != every)
        *c = (oot_cube){.serial = t->serial, .every = every};
    unsigned bit = 1u << face;
    if ((c->seen & bit) && c->frame[face] == frame) return c->skip[face];
    // Never reuse a face after a long gap, even if the game retained the texture.
    for (unsigned i = 0; i < 6; i++)
        if ((c->seen & (1u << i)) && frame - c->frame[i] > 60) c->seen &= ~(1u << i);
    c->frame[face] = frame;
    c->skip[face] = c->seen == 63 && (++c->visits[face] + face) % every != 0;
    c->seen |= bit;
    return c->skip[face];
}
