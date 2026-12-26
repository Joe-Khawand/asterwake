"""The general program finder in LZ4 blocks without a frame and deflate streams without a header (gen_lz4_blocks, gen_deflate_blocks). Made-up programs only."""
import random
import struct
import sys
import time
import unittest
import zlib
from pathlib import Path

import lz4.block

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_split_generic as g
ss = g.ss


def body(n, seed):   # bytes that pack about as well as shader code does
    r = random.Random(seed); words = [r.randbytes(8) for _ in range(300)]
    return b''.join(r.choice(words) for _ in range(n // 8))


def prog(st, tag, nvn=g.nvn1, n=0x900):
    ctl, code = nvn(st, tag, n=n); k = 0x80
    return ctl, code[:k] + body(n - k - 8, tag) + code[-8:]


def pack(b, **k): return lz4.block.compress(b, store_size=False, **k)


def raw_deflate(b): c = zlib.compressobj(9, zlib.DEFLATED, -15); return c.compress(b) + c.flush()


class Unmarked(unittest.TestCase):
    ONE = [prog('vs', 1), prog('ps', 2)]
    TWO = [prog('vs', 3, g.nvn2), prog('ps', 4, g.nvn2)]

    def found(self, d): return g.found_keys(ss.generic_programs(d, '/a.bin')[0])

    def test_blocks_behind_their_length(self):
        for p in (self.ONE, self.TWO):
            raw = g.record(p); z = pack(raw)
            for name, head in (('stored', struct.pack('<I', len(z))), ('big-endian', struct.pack('>I', len(z))), ('raw, stored', struct.pack('<II', len(raw), len(z))),
                               ('stored, raw', struct.pack('<II', len(z), len(raw))), ('four words', struct.pack('<4I', len(z), len(raw), 7, 0))):
                with self.subTest(name): self.assertEqual(self.found(g.junk(900) + head + z + g.junk(700, 2)), g.keys(p))

    def test_many_members(self):
        progs = [[prog('vs', 10 + 2 * i), prog('ps', 11 + 2 * i)] for i in range(60)]
        d = g.junk(64)
        for p in progs: z = pack(g.record(p)); d += struct.pack('<II', len(z), 1) + z + g.junk(40, len(z))
        self.assertEqual(self.found(d), set().union(*map(g.keys, progs)))

    def test_a_chain_of_dependent_blocks(self):   # 64 KB blocks that refer back to the ones before, the program across two of them
        raw = body(0xf800, 5) + g.record(self.ONE) + body(0x9000, 6); d = b''; c = 0x10000
        for i in range(0, len(raw), c):
            z = pack(raw[i:i + c], dict=raw[max(0, i - 0x10000):i]); d += struct.pack('<I', len(z)) + z
        self.assertEqual(self.found(g.junk(80) + d), g.keys(self.ONE))

    def test_deflate_named_by_the_header(self):
        z = raw_deflate(g.record(self.ONE))
        self.assertEqual(self.found(b'#EMZ' + bytes(4) + struct.pack('<II', 9, 0x20) + bytes(16) + z), g.keys(self.ONE))
        self.assertEqual(self.found(z), g.keys(self.ONE))

    def test_random_and_damaged_bytes_give_nothing(self):
        r = random.Random(9); d = bytearray(r.randbytes(4 << 20))
        for _ in range(400): d[(i := r.randrange(len(d) - 8)):i + 4] = r.choice((ss.CTL_MAGIC, ss.GFX_MAGIC, ss.CS_MAGIC))   # markers with no program behind them
        for _ in range(4000): d[(i := r.randrange(len(d) - 8)):i + 4] = struct.pack('<I', r.randrange(16, 0x20000))   # and what read as lengths
        t = time.time(); progs, short = ss.generic_programs(bytes(d), '/r.bin')
        self.assertEqual(progs, []); print(f'random 4 MB: {time.time() - t:.2f} s')
        z = pack(g.record(self.ONE)); self.assertEqual(self.found(struct.pack('<I', len(z)) + z[:-9]), set())   # a block cut short
        z = raw_deflate(g.record(self.ONE)); self.assertEqual(self.found(z[:-9]), set())


if __name__ == '__main__': unittest.main()
