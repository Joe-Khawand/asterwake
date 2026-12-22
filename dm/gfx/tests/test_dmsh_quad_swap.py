"""A pixel's read of a neighbour in its own 2x2 quad is a quad operation on Vulkan, which keeps the helper pixels alive."""
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest

from test_dmsh_indexed_interp import DIS, PT, VAL, XLATE, ampere_inst, maxwell_ipa, maxwell_pack

IDX, UP, DOWN, BFLY = range(4)
QUAD, WARP = 0x1c03, 0x001f


def maxwell(lane, mask, mode):
    header = bytearray(0x50)
    struct.pack_into('<I', header, 0, 2 | (3 << 5) | (5 << 10))
    header[0x18] = 0xaa
    struct.pack_into('<I', header, 18 * 4, 1)
    shfl = 0xef10000000000000 | PT << 48 | mask << 34 | mode << 30 | 3 << 28 | lane << 20 | PT << 16
    return bytes(header) + maxwell_pack([maxwell_ipa(0, 0x80), shfl, 0xe30000000007000f])


def ampere(lane, mask, mode):
    header = bytearray(0x80)
    struct.pack_into('<I', header, 0, 2 | (4 << 5) | (5 << 10))
    header[0x18] = 0xaa
    struct.pack_into('<I', header, 18 * 4, 1)
    return bytes(header) + b''.join([
        ampere_inst(0x326, fields=((64, 8, 0x80 >> 2),), rd=0),
        ampere_inst(0xf89, rd=0, ra=0, fields=((40, 13, mask), (53, 5, lane), (58, 2, mode), (81, 3, PT))),
        ampere_inst(0x94d, fields=((87, 3, PT),))])


@unittest.skipUnless(XLATE and DIS and VAL, 'requires DMSH_TEST_XLATE and SPIRV-Tools')
class QuadSwap(unittest.TestCase):
    def translate(self, make, *shuffle, subgroup=128):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / 'ps.bin').write_bytes(make(*shuffle))
            job = dict(key='ps', stage='ps', code=str(work / 'ps.bin'), tex={}, img={}, attr={}, fout={}, debug=False,
                       ssbo_align=64, subgroup_size=subgroup, **({'arch': 'sm86'} if make is ampere else {}))
            (work / 'jobs.json').write_text(json.dumps([job]))
            r = subprocess.run([XLATE, str(work / 'jobs.json'), directory], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            v = subprocess.run([VAL, '--target-env', 'vulkan1.1', str(work / 'ps.spv')], capture_output=True, text=True)
            self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
            return subprocess.check_output([DIS, str(work / 'ps.spv')], text=True)

    def swaps(self, text):
        return [int(d) for d in re.findall(r'OpGroupNonUniformQuadSwap %float %uint_3 %\S+ %uint_(\d)', text)]

    def test_neighbours_in_the_quad(self):
        for make in (maxwell, ampere):
            for lane in (1, 2, 3):   # horizontal, vertical, diagonal
                for mask in (QUAD, 0x1c1f):
                    with self.subTest(shader=make.__name__, lane=lane, mask=hex(mask)):
                        text = self.translate(make, lane, mask, BFLY)
                        self.assertEqual(self.swaps(text), [lane - 1])
                        self.assertNotIn('OpGroupNonUniformShuffle ', text)

    def test_other_reads_stay_shuffles(self):
        for make in (maxwell, ampere):
            for shuffle in ((4, QUAD, BFLY), (1, WARP, BFLY), (1, 0x1c01, BFLY), (1, QUAD, IDX), (1, QUAD, UP), (1, QUAD, DOWN)):
                with self.subTest(shader=make.__name__, shuffle=shuffle):
                    text = self.translate(make, *shuffle)
                    self.assertEqual(self.swaps(text), [])
                    self.assertIn('OpGroupNonUniformShuffle ', text)
            self.assertEqual(self.swaps(self.translate(make, 1, QUAD, BFLY, subgroup=32)), [])   # Metal's libraries


if __name__ == '__main__':
    unittest.main()
