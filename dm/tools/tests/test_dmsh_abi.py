"""The shader library ABI (dm/gfx/nvn/dmsh_abi.h): the one definition of the NVN driver segment layout and the binding kinds that the shader build and the host share. The header
parses, its tables fit together, the build writes every kind it names, and the translator's own copy of the c2 layout (Program.cs) agrees."""
from pathlib import Path
import re
import sys
import unittest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
import dmsh_abi as abi   # noqa: E402

class Header(unittest.TestCase):
    def test_parses(self):
        self.assertEqual(abi.load(abi.HEADER), abi.VALUES)
        for name in ('C2_TEX', 'C2_SAMP', 'C0_SSBO_PS', 'DRV_SIZE', 'KIND_CBUF', 'KIND_UNKNOWN'): self.assertIn(name, abi.VALUES)
        kinds = [v for k, v in abi.VALUES.items() if k.startswith('KIND_')]
        self.assertEqual(len(kinds), len(set(kinds)), 'two binding kinds with the same name')

    def test_reader_is_strict(self):
        good = '// comment\n#pragma once\n\n#define DMSH_A 0x20   // a\n#define DMSH_B "b"\n#define DMSH_C 0\n'
        self.assertEqual(abi.parse(good), {'A': 0x20, 'B': 'b', 'C': 0})
        for bad in ('#define DMSH_A (0x20 + 8)', '#define DMSH_A 010', '#define A 1', 'enum { DMSH_A = 1 };', '#define DMSH_A 1 /* a */', '#define DMSH_A 1\n#define DMSH_A 2', '// only a comment'):
            with self.assertRaises(ValueError, msg=bad): abi.parse(bad)

    def test_tables_fit(self):   # the same as nvn_mtl.m's _Static_asserts, and what dmsh_build.py's slot decoding relies on
        a = abi
        self.assertEqual(a.C2_TEX + a.C2_ROW * a.C2_TEX_SLOTS, a.C2_SEPTEX)
        self.assertEqual(a.C2_TEX + a.C2_ROW * 32, a.C2_IMG, 'combined slot 32 shares its word with image slot 0 (nvn_mtl.m tex_slot_h)')
        self.assertLessEqual(a.C2_IMG + a.C2_ROW * a.C2_IMG_SLOTS, a.C2_SEPTEX)
        self.assertEqual(a.C2_SEPTEX + a.C2_ROW * a.C2_SEP_SLOTS, a.C2_SAMP)
        self.assertLessEqual(a.C2_SAMP + a.C2_ROW * a.C2_SEP_SLOTS, a.DRV_SIZE)
        self.assertEqual(a.SEPTEX_SLOT0 + a.C2_SEP_SLOTS, 256, 'the host has 256 texture slots a stage (nvn_mtl.m NTEX)')
        self.assertEqual(a.C0_CS_UBO + a.C0_ROW * a.C0_CS_UBO_SLOTS, a.C0_SSBO_CS)
        self.assertLessEqual(a.C0_DISPATCH + 12, a.C0_CS_UBO)
        bases = sorted((a.C0_SSBO_VS, a.C0_SSBO_CS, a.C0_SSBO_GS, a.C0_SSBO_PS))
        for lo, hi in zip(bases, bases[1:]): self.assertLessEqual(lo + a.C0_ROW * a.C0_SSBO_SLOTS, hi, 'storage buffer tables overlap')
        self.assertLessEqual(bases[-1] + a.C0_ROW * a.C0_SSBO_SLOTS, a.C0_POINT_SIZE)
        self.assertLessEqual(a.C0_BASE_INSTANCE + 4, a.DRV_SIZE)


class Build(unittest.TestCase):
    def test_every_kind_is_written_by_the_build(self):
        src = (REPO / 'dm/gfx/tools/vk_android_build.py').read_text() + (REPO / 'dm/gfx/tools/shader_job.py').read_text()
        self.assertEqual([k for k in abi.VALUES if k.startswith('KIND_') and f'abi.{k}' not in src], [], 'binding kinds in dmsh_abi.h that the build never writes')

    def test_chain_covers_the_abi(self):   # the header and its reader decide the build output: they are part of the chain version
        sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
        import dmsh_chain
        self.assertIn('nvn/dmsh_abi.h', dmsh_chain.FILES)
        self.assertIn('tools/dmsh_abi.py', dmsh_chain.FILES)


class Translator(unittest.TestCase):
    def test_translator_agrees(self):   # Program.cs keeps its own copy of the c2 layout (a C# file cannot include the header)
        m = re.search(r'const int TexBase = (\w+), ImgBase = (\w+), ImgSlots = (\w+), SepTexBase = (\w+), SepTexSlot0 = (\w+), SampBase = (\w+);',
                      (REPO / 'dm/gfx/tools/dmsh_xlate/Program.cs').read_text())
        assert m, 'Program.cs c2 layout line not found'
        self.assertEqual([int(x, 0) for x in m.groups()], [abi.C2_TEX, abi.C2_IMG, abi.C2_IMG_SLOTS, abi.C2_SEPTEX, abi.SEPTEX_SLOT0, abi.C2_SAMP])
        m = re.search(r'const int C2HandleWords = \(SampBase \+ 8 \* (\d+)\) / 8;', (REPO / 'dm/gfx/tools/dmsh_xlate/Program.cs').read_text())
        assert m, 'Program.cs C2HandleWords line not found'
        self.assertEqual(int(m.group(1)), abi.C2_SEP_SLOTS)
        self.assertEqual(abi.C2_ROW, 8)


if __name__ == '__main__':
    unittest.main()
