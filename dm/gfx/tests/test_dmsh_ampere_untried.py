#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Ampere forms no captured game has yet, run on values: VABSDIFF, PLOP3.SIGN, every source of I2I, IDP and F2IP, HFMA2.MMA, images through a uniform register, SURED's memory orders,
more than 256 deferred writes at once, and tessellation factors written by index."""
import itertools
import math
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_dmsh_ampere_image_rules as images
import test_dmsh_ampere_rules as rules
from test_dmsh_ampere_rules import EXIT, F, INTS, MASK, PT, RZ, SINGLES, alu, cbuf, inst, load, predicate, run, signed, spirv

NONE = (81, 3, PT)
IMM = 0x85f37f09
B = {1: 5, 4: IMM, 5: 1, 6: 5}   # the B operand of each form: R5, the immediate, c3[1], UR5
TO_UNIFORM = rules.load_uniform()
EDGES = [(a & MASK, b & MASK, c & MASK, 0) for a, b, c in ((0, 0, 0), (-1, 1, 2), (1 << 31, -1, 5), (1 << 31, (1 << 31) - 1, -1), (127, 128, 0), (-128, -129, 0), (0x7fff, 0x8000, 0), (-0x8000, -0x8001, 7), (300, -300, 9))] + INTS


def b_of(w, form): return IMM if form == 4 else w[1]
def lane(v, at, bits, sign): return signed(v >> at, bits) if sign else v >> at & (1 << bits) - 1


class Values(rules.Checks):
    def forms(self, op, *fields, a=4, c=6):
        return [(form, TO_UNIFORM + [alu(op, 0, a, B[form], c, *fields, form=form)]) for form in B]

    def test_vabsdiff(self):
        cases = [(code, (form, s)) for s in (0, 1) for form, code in self.forms(0x014, NONE, (73, 1, s))]

        def reference(w, form, s):
            a, b = (signed(v, 32) if s else v for v in (w[0], b_of(w, form)))
            return abs(a - b) + w[2]

        self.check(cases, reference, EDGES)

    def test_i2i(self):
        cases = [(TO_UNIFORM + [alu(0x038, 0, 0, B[form], 0, (76, 2, m), form=form)], (form, m)) for form in B for m in range(4)]
        limits = (0, 255), (-128, 127), (0, 65535), (-32768, 32767)
        self.check(cases, lambda w, form, m: min(max(signed(b_of(w, form), 32), limits[m][0]), limits[m][1]), EDGES)

    def test_idp(self):
        cases = [(code, (form, sa, sb, two, h)) for sa, sb, (two, h) in itertools.product((0, 1), (0, 1), ((0, 0), (1, 0), (1, 1)))
                 for form, code in self.forms(0x026, (73, 1, sa), (74, 1, sb), (76, 1, two), (77, 1, h))]

        def reference(w, form, sa, sb, two, h):
            n = 16 if two else 8
            return w[2] + sum(lane(w[0], i * n, n, sa) * lane(b_of(w, form), 16 * h + 8 * i, 8, sb) for i in range(32 // n))

        self.check(cases, reference, EDGES)

    def test_f2ip(self):
        cases = [(TO_UNIFORM + [alu(0x043, 0, 4, F(-3.5) if form == 4 else B[form], RZ, (74, 1, 1), (76, 1, s), (78, 2, r), form=form)], (form, s, r)) for form in B for s in (0, 1) for r in range(4)]

        def byte(bits, s, r):
            v = spirv.b2f(bits)
            if math.isnan(v): return 0
            v = min(max(v, -128.0 if s else 0.0), 127.0 if s else 255.0)
            return (round, math.floor, math.ceil, math.trunc)[r](v) & 255

        words = [F(v) for v in (0.0, 0.5, 1.5, 2.5, -0.5, -1.5, -2.5, 126.5, 127.5, -127.5, -128.5, 254.5, 255.5, 1e9, -1e9, math.inf, -math.inf)] + [0x7fc00000]
        self.check(cases, lambda w, form, s, r: byte(w[0], s, r) << 8 | byte(F(-3.5) if form == 4 else w[1], s, r), [(a, b, 0, 0) for a, b in zip(words, words[5:] + words[:5])])

    def test_plop3_sign(self):
        cases = [([alu(0x01f, 0, 4, 5, 6, (72, 8, lut), (81, 3, 1), (84, 3, PT)), predicate(1, 0)], (lut,)) for lut in (0x42, 0x24, 0x80, 0xfe, 0x01, 0x96)]
        words = [tuple(0x80000000 | i if v else 0x7fffffff - i for i, v in enumerate(p)) + (0,) for p in itertools.product((0, 1), repeat=3)]
        self.check(cases, lambda w, lut: lut >> ((w[0] >> 31) * 4 + (w[1] >> 31) * 2 + (w[2] >> 31)) & 1, words)

    def test_deferred_writes(self):
        # 200 guarded moves behind write barriers nothing waits for before the last instruction: two shadow registers each, the value and its guard
        def ctrl(op, guard=PT, barrier=7, wait=0):
            v = int.from_bytes(op, 'little') & ~(15 << 12 | 7 << 110 | 63 << 116)
            return (v | guard << 12 | barrier << 110 | wait << 116).to_bytes(16, 'little')

        code = [images.mov32(20 + i, 5) for i in range(200)] + [alu(0x0c, 0, 4, 100, RZ, (76, 3, 6), (68, 3, PT), (81, 3, 1), (84, 3, PT), (87, 3, PT), form=4)]   # P1 = R4 >= 100
        code += [ctrl(images.mov32(20 + i, 3 * i + 7), 1, i % 6) for i in range(200)]
        code += [ctrl(inst(0x202, k, 0, [(32, 8, r), (72, 4, 15)]), wait=63) for k, r in enumerate((20, 150, 219))]
        self.check([(code, ())], lambda w: [7, 397, 604] if w[0] >= 100 else [5, 5, 5], [(0, 0, 0, 0), (100, 0, 0, 0), (5000, 0, 0, 0)])


class Same(unittest.TestCase):
    @unittest.skipUnless(rules.fixture.XLATE, 'requires dmsh_xlate')
    def test_hfma2_mma(self):
        """HFMA2.MMA gives the module HFMA2 gives"""
        fields = [(), ((74, 2, 2), (60, 2, 3)), ((86, 1, 1),), ((77, 1, 1),)]
        for f, form in itertools.product(fields, (1, 5, 6)):
            store = [images.shared_store(0, run.SINK), EXIT]
            (a, b), _ = run.translate([b''.join(load() + TO_UNIFORM + [alu(op, 0, 4, B[form], 6, *f, form=form)] + store) for op in (0x031, 0x035)], arch='sm86')
            self.assertEqual(a[1], b[1])

    def test_tessellation_factor_by_index(self):
        header = bytearray(128)
        struct.pack_into('<III', header, 0, 1 | 4 << 5 | 2 << 10, 0, 4 << 24)
        for size, base in ((0, 0), (0, 0x10), (1, 0x10), (3, 0)):
            code = [inst(0x919, 4, 0, [(72, 8, 17)]), alu(0x019, 5, 4, 2, RZ, (75, 1, 0), (73, 2, 3), form=4), inst(0x322, 0, 5, [(32, 8, 8), (40, 10, base), (64, 8, RZ), (74, 2, size), (76, 1, 1)]), EXIT]
            (module,), log = run.translate([bytes(header) + b''.join(code)], 'tcs', arch='sm86')
            self.assertIn('TessLevelOuter', module[1])
            self.assertIn('TessLevelInner', module[1])
            self.assertNotRegex(log, 'nvalid|not implemented')


@unittest.skipUnless(rules.fixture.XLATE and rules.fixture.VAL and rules.fixture.DIS, 'requires dmsh_xlate and SPIR-V Tools')
class UniformHandle(images.Surfaces):
    """SULD and SUST with the handle in UR12, and SURED with its other orders and eviction priorities"""
    UNIFORM = {0x998: 0xf97, 0x99a: 0xf99, 0x99c: 0xf9b, 0x99e: 0xf9d}

    def surface(self, ops, bound, *fields):
        if bound or ops[1] not in self.UNIFORM: return super().surface(ops, bound, *fields)
        return inst(self.UNIFORM[ops[1]], 0, 4, [(32, 8, 8), (40, 6, 12), NONE, *fields])

    def reduce(self, dim, op, bound):
        return inst(0x59f if bound else 0x3a0, 0, 4, [(32, 8, 8), (77, 4, 10 if bound else 5), (84, 3, 2 * bound), *(((40, 14, run.IMAGE), (54, 5, 2)) if bound else ((64, 8, 12),)), (61, 3, dim), (87, 4, op)])

    def program(self, code): return inst(0xab9, 12, 0, [(38, 16, 4 * run.IMAGE), (54, 5, 2), (73, 3, 4)]) + super().program(code)


if __name__ == '__main__': unittest.main()
