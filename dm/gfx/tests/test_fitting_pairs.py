"""shader_split.fitting_pairs: programs of one stage whose files name no pairs get the pairs that can be drawn (the pixel shader reads only what the vertex shader writes)."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import shader_split as split  # noqa: E402


def code(stage, attributes, header=True):
    """A shader's code area with only its attribute map set: a vertex shader's outputs (4 bits each) or a pixel shader's inputs (8 bits each)"""
    sph = bytearray(0x50)
    for i in attributes:
        if stage == 'vs': sph[0x36 + i // 2] |= 15 << (i % 2 * 4)
        else: sph[0x18 + i] = 0xaa
    return (split.GFX_MAGIC + bytes(0x2c) if header else b'') + bytes(sph) + bytes(0x30)


def keys(*rows, source='/a#FOUND@0'):
    return {name: (source, st, b'', code(st, attrs, header), (0, None)) for name, st, attrs, header in rows}


class FittingPairs(unittest.TestCase):
    def test_reads_the_outputs_with_and_without_a_header(self):
        for header in (True, False): self.assertEqual(split.vs_outputs(code('vs', {0, 3, 31}, header)), {0, 3, 31})

    def test_pairs_only_what_the_vertex_shader_writes(self):
        k = keys(('v1', 'vs', {0, 1}, True), ('v2', 'vs', {0}, False), ('p0', 'ps', set(), True), ('p1', 'ps', {0}, True), ('p2', 'ps', {0, 1}, False), ('p3', 'ps', {2}, True))
        self.assertEqual(split.fitting_pairs(k), {('v1', 'p0'), ('v1', 'p1'), ('v1', 'p2'), ('v2', 'p0'), ('v2', 'p1')})

    def test_a_program_of_several_stages_is_left_to_its_own_pairs(self):
        k = keys(('v', 'vs', {0}, True), ('p', 'ps', {0}, True), source='/a#FOUND@0#var1')
        self.assertEqual(split.fitting_pairs(k), set())

    def test_a_cut_off_shader_is_left_out(self):
        k = keys(('v', 'vs', {0}, True), ('p', 'ps', {0}, True)); k['v'] = (*k['v'][:3], k['v'][3][:0x40], k['v'][4])
        self.assertEqual(split.fitting_pairs(k), set())

    def test_the_limit_keeps_the_closest_pairs_whole(self):
        k = keys(('v', 'vs', {0, 1}, True), ('exact', 'ps', {0, 1}, True), ('one', 'ps', {0}, True), ('two', 'ps', {1}, True))
        self.assertEqual(split.fitting_pairs(k, limit=2), {('v', 'exact')})
        self.assertEqual(split.fitting_pairs(k, limit=0), set())


if __name__ == '__main__':
    unittest.main()
