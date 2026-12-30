#include "../vka_oot_cube.h"
#include <assert.h>
#include <stdio.h>

int main(void) {
    oot_cube c = {0};
    tex_t t = {.serial = 1, .d = {.width = 128, .height = 128, .target = NVN_TEXTURE_TARGET_CUBEMAP}};
    p_set_rt rt = {.n = 1, .depth = &t, .color = {&t}, .has_cview = {1}, .cview = {{.set_layers = 1, .nlayers = 1}}};
    unsigned skipped[6] = {0};
    for (unsigned f = 0; f < 30; f++) {
        unsigned face = f % 6;
        rt.cview[0].min_layer = face;
        int skip = oot_cube_skip(&c, &rt, f, 4);
        assert(skip == oot_cube_skip(&c, &rt, f, 4));
        if (f < 6) assert(!skip);
        skipped[face] += skip;
    }
    for (unsigned i = 0; i < 6; i++) assert(skipped[i] == 3);
    assert(!oot_cube_skip(&c, &rt, 100, 4));
    t.serial++;
    assert(!oot_cube_skip(&c, &rt, 101, 4) && c.seen == 32);
    assert(!oot_cube_skip(&c, &rt, 102, 1));
    rt.cview[0].min_layer = 0;
    assert(!oot_cube_skip(&c, &rt, 103, 2) && c.seen == 1);
    t.d.target = NVN_TEXTURE_TARGET_2D;
    rt.cview[0].min_layer = 1;
    assert(!oot_cube_skip(&c, &rt, 104, 2) && c.seen == 1);
    puts("Ocarina reflection updates passed");
}
