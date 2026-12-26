"""Which shader part may be made with its own bindings alone (vka_pso.c part_layout_of): only one whose descriptors come first in the joined set."""
import subprocess, tempfile, unittest
from pathlib import Path

PSO = Path(__file__).resolve().parents[2] / 'gfx/vk_android/vka_pso.c'
MODEL = r'''
#include <assert.h>
#include <stdint.h>
enum { VKA_NSTAGE = 8 };
typedef struct { int first, memu; } vka_shader;
typedef struct { uint64_t id; } vka_layout;
static uint32_t vka_vs_base; static int vka_free_parts;
static uint32_t pad_units(const vka_shader *vs) { (void)vs; return 16; }
static int pre_layout_on(void) { return 1; }
static int vka_tf_shader(const vka_shader *s) { (void)s; return 0; }
static int layout_pad(vka_shader *const sh[VKA_NSTAGE], int compute, uint32_t pad, vka_layout *o) { (void)compute; o->id = (sh[0] ? 1 : 2) + pad; return 1; }
'''
MAIN = r'''
int main(void) {
    const vka_layout both = {3};
    for (int pixel_first = 0; pixel_first < 2; pixel_first++) for (int mesh = 0; mesh < 2; mesh++) {
        // a mesh draw's generated vertex shader binds at VKA_MEMU_ARENA_BINDING, behind every pixel shader's bindings
        vka_vs_base = pixel_first ? 320 : 0;
        vka_shader vs = {mesh ? 382 : (int)vka_vs_base, mesh ? 2 : 0}, fs = {64, 0}, *sh[VKA_NSTAGE] = {&vs, &fs};
        assert(part_layout_of(sh, &both, 0).id == (vs.first < fs.first ? 1 : 3));
        uint64_t pixel = part_layout_of(sh, &both, 1).id;
        assert(pixel == 3 || (pixel == 2 && fs.first < vs.first));
    }
    // parts that fit every partner: both alone, the pixel shader's behind the padding of its vertex shader (a mesh draw's too), the generated vertex shader's with the pair
    vka_vs_base = 0; vka_free_parts = 1;
    for (int mesh = 0; mesh < 2; mesh++) {
        vka_shader vs = {mesh ? 382 : 0, mesh ? 2 : 0}, fs = {64, 0}, *sh[VKA_NSTAGE] = {&vs, &fs};
        assert(part_layout_of(sh, &both, 0).id == (mesh ? 3 : 1));
        assert(part_layout_of(sh, &both, 1).id == 2 + 16);
    }
}
'''


class PartLayout(unittest.TestCase):
    def test_which_parts_have_their_own_layout(self):
        text = PSO.read_text()
        start = text.index('static vka_layout part_layout_of(')
        body = text[start:text.index('\n}\n', start) + 3]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 't.c'
            src.write_text(MODEL + body + MAIN)
            subprocess.run(['cc', '-Wall', '-Werror', str(src), '-o', f'{tmp}/t'], check=True)
            self.assertEqual(subprocess.run([f'{tmp}/t'], capture_output=True).returncode, 0)


if __name__ == '__main__':
    unittest.main()
