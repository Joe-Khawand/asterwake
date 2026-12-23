"""A value read from memory the shader also writes is the one from before the write, even when it is only used after it."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_dmsh_ampere_rules as rules
import test_dmsh_maxwell_run as run

fixture, inst = run.fixture, rules.inst
mov = lambda d, value: inst(0x802, d, 0, [(32, 32, value), (72, 4, 15)])
lds = lambda d, offset: inst(0x984, d, 0xff, [(40, 24, offset), (73, 3, 4)])
sts = lambda offset, s: inst(0x388, 0, 0xff, [(40, 24, offset), (32, 8, s), (73, 3, 4)])


@unittest.skipUnless(fixture.XLATE and fixture.VAL and fixture.DIS, 'requires dmsh_xlate and SPIR-V Tools')
class ReadOrder(unittest.TestCase):
    def test_two_words_of_shared_memory_swap(self):
        code = b''.join([mov(0, 0x111), mov(1, 0x222), sts(0, 0), sts(4, 1), lds(2, 0), lds(3, 4), sts(0, 3), sts(4, 2), rules.EXIT])
        [(mod, _)], _ = run.translate([code], 'cs', arch='sm86')
        self.assertEqual(run.execute(mod, {})[0], {0: 0x222, 1: 0x111})


if __name__ == '__main__': unittest.main()
