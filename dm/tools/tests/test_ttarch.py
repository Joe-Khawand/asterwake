"""Telltale's .ttarch2 effect packs (dm/gfx/tools/ttarch.py, shader_split.py scan_file). Made-up archives and programs only."""
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_split_generic as g
import ttarch
ss = g.ss
NAME = b'4ATT\0\0\0\0BM_nx_Shaders_mem.t3fxpack\0'


def deflate(b): c = zlib.compressobj(9, zlib.DEFLATED, -15); return c.compress(b) + c.flush()


def block(data, chunk=0x10000):
    parts = [deflate(data[i:i + chunk]) for i in range(0, len(data), chunk)]
    offs = [12 + 8 * (len(parts) + 1)]
    for p in parts: offs.append(offs[-1] + len(p))
    return b'ZCTT' + struct.pack(f'<II{len(offs)}Q', 0x10000, len(parts), *offs) + b''.join(parts)


def rec(prog): ctl, code = prog; return code + struct.pack('<I', len(ctl)) + ctl


class Ttarch(unittest.TestCase):
    PROGS = [g.nvn1('vs', 1), g.nvn1('ps', 2, n=0x340), g.nvn1('cs', 3), g.nvn1('ps', 4)]

    def scan(self, d):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / 'a.ttarch2'; p.write_bytes(d)
            return ss.scan_file((str(p), p.name))

    def pack(self): return NAME + g.junk(5) + b''.join(rec(p) + g.junk(3, i) for i, p in enumerate(self.PROGS))   # records at any byte

    def test_records_in_both_wrappers(self):
        for d in (block(self.pack(), 700), b'NCTT' + bytes(8) + NAME + block(b'other'), b'NCTT' + bytes(12) + block(self.pack())):
            with self.subTest(d[:4]):
                _, keys, _, extra = self.scan(d if len(d) > 2000 else d + block(self.pack()))
                self.assertEqual(set(keys), g.keys(self.PROGS)); self.assertEqual(extra, {})
                self.assertEqual({v[1] for v in keys.values()}, {'vs', 'ps', 'cs'})
        with mock.patch.object(ss, 'pixel_input_cover', lambda ps: sorted(ps)[:1]): self.assertEqual(len(ss.separable_pairs(keys)[0]), 1)   # a vertex program names no pixel program: it is paired with a cover

    def test_stored_and_packed_entries_in_one_archive(self):
        d = b'NCTT' + bytes(8) + NAME + b''.join(rec(p) + g.junk(3, i) for i, p in enumerate(self.PROGS[1:])) + block(NAME + rec(self.PROGS[0]))
        self.assertEqual(set(self.scan(d)[1]), g.keys(self.PROGS))
        packed = block(NAME + rec(self.PROGS[0])); d = b'NCTT' + bytes(8) + packed + b'one' + packed + b'three'
        self.assertEqual([(a, b''.join(p)) for a, p in ttarch.stored(d, ttarch.packs(d))], [(0, d[:12]), (12 + len(packed), b'one'), (15 + 2 * len(packed), b'three')])

    def test_a_chunk_too_long_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'longer'): list(ttarch.chunks(None, 0, (0, ttarch.CHUNK_MAX + 1)))

    def test_the_general_finder_does_not_reach_them(self):   # why the reader is needed
        self.assertEqual(ss.generic_programs(block(self.pack()), '/a')[0], [])

    def test_records_across_the_search_steps(self):
        data = self.pack() + b''.join(g.junk(5000, i) + rec(g.nvn1('ps', 100 + i, n=0x900)) for i in range(40))
        whole = [(c, ctl, code) for c, ctl, code in ttarch.records([data])]
        self.assertEqual(len(whole), 44)
        with mock.patch.multiple(ttarch, STEP=1000, KEEP=0x1400):
            self.assertEqual([*ttarch.records(data[i:i + 611] for i in range(0, len(data), 611))], whole)

    def test_other_archives_and_damage(self):
        self.assertEqual(self.scan(block(b'4ATT wall.d3dtx' + self.pack()[len(NAME):]))[1:], ({}, set(), {}))   # textures: not read further
        bad = bytearray(self.pack()); c = bad.find(ss.CTL_MAGIC); bad[c - 4] ^= 1
        self.assertEqual(len(self.scan(block(bytes(bad)))[1]), 3)   # a length that disagrees
        d = block(self.pack(), 700)
        for cut in (d[:-20], d[:16], d[:len(d) - 300] + bytes(300)): self.assertEqual(self.scan(cut)[3][0], 'unreadable')
        self.assertEqual(self.scan(block(NAME + g.junk(4000)))[3][0], 'unreadable')   # a pack in another form says so


if __name__ == '__main__': unittest.main()
