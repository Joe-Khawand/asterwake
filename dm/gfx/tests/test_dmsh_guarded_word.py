"""Only the zero-valued join may disappear from a guarded load."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import vk_android_spv as spv
from test_dmsh_ampere_bindless import fixture, pixel, evaluate, contents


@unittest.skipUnless(fixture.XLATE and fixture.VAL and fixture.DIS, 'requires translator and shader tools')
class GuardedWord(unittest.TestCase):
    def translate(self, *args, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            src = p / 'ps.bin'
            src.write_bytes(pixel(*args, **kwargs))
            j = dict(key='ps', stage='ps', arch='sm86', code=str(src), tex={}, img={},
                     attr={}, fout={}, debug=False, ssbo_align=64)
            jobs = p / 'jobs.json'
            jobs.write_text(json.dumps([j]))
            subprocess.run([fixture.XLATE, jobs, p], check=True, capture_output=True)
            m = spv.Module((p / 'ps.spv').read_bytes())
        return m

    def validated(self, module):
        data = module.data()
        subprocess.run([fixture.VAL, '--target-env', 'vulkan1.3', '-'], input=data, check=True)
        return subprocess.check_output([fixture.DIS, '-'], input=data).decode()

    def test_bounds(self):
        base = 0x1abcdfffffff0
        for kind, offset, dynamic in [('mov', 0, False), ('uldc', 12, False), ('ldc', 16, False),
                                      ('ldc', -4, True), ('ldc', 32764, True)]:
            with self.subTest(kind=kind, offset=offset):
                m = self.translate(kind, offset, indexed=dynamic)
                original = self.validated(m)
                spv.promote_locals(m)
                result = self.validated(m)
                entry = result.split('OpFunctionEnd')[0]
                self.assertEqual(entry.count('OpPhi'), 1)
                self.assertEqual(entry.count('OpBranchConditional'), 1)
                if not dynamic:
                    self.assertNotIn('OpShiftRightLogical %int', entry.split('OpBranchConditional')[0])
                for length in (0, 16, 32, 0x400000, 0x7ffff0):
                    for i in ((0, 4, 20, -4, 0x80000000, 0xffffffff, length-4-offset, length-offset) if dynamic else [0]):
                        addr = (i+offset) & 0xfffffffc
                        want = (contents(addr), [base+addr]) if addr < length else (0, [])
                        self.assertEqual(evaluate(original, base, length, i), want)
                        self.assertEqual(evaluate(result, base, length, i), want)

    def test_reject_other_control_flow(self):
        raw = self.translate('ldc', 16).data()
        for case in ('earlier use', 'third store', 'volatile', 'nonzero', 'address used', 'other branch'):
            with self.subTest(case=case):
                m = spv.Module(raw)
                i = next(i for i, x in enumerate(m.ins) if x[0] & 0xffff == spv.OP_STORE)
                store = m.ins[i]
                ptr = store[1]
                ty = m.consts[store[2]][0]
                if case == 'earlier use':
                    m.ins.insert(i+1, [4 << 16 | spv.OP_LOAD, ty, m.new_id(), ptr])
                elif case == 'third store':
                    m.ins.insert(i+1, list(store))
                elif case == 'volatile':
                    store[:] = [4 << 16 | spv.OP_STORE, ptr, store[2], 1]
                elif case == 'nonzero':
                    store[2] = next(v for v, (t, words) in m.consts.items() if t == ty and words == [1])
                elif case == 'address used':
                    m.ins.insert(i+1, [4 << 16 | spv.OP_COPY_OBJECT, m.vars[ptr][0], m.new_id(), ptr])
                else:
                    branch = next(x for x in m.ins if x[0] & 0xffff == spv.OP_BRANCH_CONDITIONAL)
                    branch[2], branch[3] = branch[3], branch[2]
                self.validated(m)
                spv.promote_locals(m)
                self.assertIn(ptr, m.vars)
                self.assertNotIn('OpPhi', self.validated(m).split('OpFunctionEnd')[0])

    def test_packed_offset(self):
        # Vary both address bits adjacent to the size and word offsets at the wrap point.
        for offset in (-32768, -4, 0, 12, 16, 32764):
            m = self.translate('ldc', offset)
            spv.promote_locals(m)
            asm = self.validated(m)
            for base in (0x10, 0x1ffff00000000, 0x1fffffffffff0):
                for size in (0, 16, 32, 32752, 32768, 0x400000, 0x7ffff0):
                    want = (contents(offset), [base+offset]) if 0 <= offset < size else (0, [])
                    self.assertEqual(evaluate(asm, base, size), want)

    def test_crossing_pair(self):
        base = 0x1234567890
        m = self.translate('uldc', 12, size=5, pair=True)
        spv.promote_locals(m)
        asm = self.validated(m)
        self.assertEqual(asm.split('OpFunctionEnd')[0].count('OpPhi'), 2)
        self.assertEqual(evaluate(asm, base, 0), ((0, 0), []))
        self.assertEqual(evaluate(asm, base, 16), ((contents(12), 0), [base+12]))
        self.assertEqual(evaluate(asm, base, 32), ((contents(12), contents(16)), [base+12, base+16]))


if __name__ == '__main__':
    unittest.main()
