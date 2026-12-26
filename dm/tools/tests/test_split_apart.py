"""The general program finder on NVN programs whose code area lies apart from the control section (gen_apart). Made-up programs only, in the shapes of known formats."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_split_generic as g
ss = g.ss


class Apart(unittest.TestCase):
    VS, PS, CS = g.nvn1('vs', 1), g.nvn1('ps', 2, n=0x740), g.nvn1('cs', 3, n=0x300)

    def found(self, d): return g.found_keys(ss.generic_programs(d, '/a.bin')[0])

    def test_a_word_or_padding_between(self):
        for gap in (b'\x80\x08\0\0', bytes(20), g.junk(200)):
            with self.subTest(len(gap)):
                d = g.junk(37) + b''.join(k + gap + c + g.junk(11, i) for i, (c, k) in enumerate((self.VS, self.PS, self.CS, g.nvn1('vs', 4), g.nvn1('vs', 5))))
                self.assertEqual(self.found(d), g.keys((self.VS, self.PS, self.CS, g.nvn1('vs', 4), g.nvn1('vs', 5))))   # equal lengths too
                d = g.junk(37) + b''.join(c + gap + k for c, k in (self.VS, self.PS, g.nvn1('ps', 6)))
                self.assertEqual(self.found(d), g.keys((self.VS, self.PS, g.nvn1('ps', 6))))

    def test_controls_first_and_codes_later(self):   # sead's NVN primitive drawer
        (vc, vk), (pc, pk) = self.VS, self.PS
        pad = lambda b: b + bytes(-len(b) % 256)
        d = pad(bytes(16) + vc + bytes(40) + pc) + bytes(512) + pad(vk) + pad(pk)
        self.assertEqual(self.found(d), g.keys((self.VS, self.PS)))

    def test_no_pair_is_guessed(self):
        a, b = g.nvn1('vs', 1), g.nvn1('vs', 2)   # equal lengths, nothing says which code is whose
        d = a[0] + bytes(600) + b[0] + bytes(600) + a[1] + b[1]
        self.assertEqual(self.found(d), set())
        self.assertEqual(self.found(self.VS[0] + bytes(600) + g.nvn1('vs', 1, n=0x500)[1]), set())   # another length
        self.assertEqual(self.found(self.VS[0] + g.junk(1 << 20)), set())


if __name__ == '__main__': unittest.main()
