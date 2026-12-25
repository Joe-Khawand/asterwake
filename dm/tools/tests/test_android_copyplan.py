"""The launcher's Copy into the app (CopyPlan.java with android/app/src/jvmtest's CopyPlanJvmTest; GameCopy does the copying on the phone): where a copy goes,
which provider names are refused, and the free-space check. The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android/CopyPlan.java'
PACE = SRC.with_name('Pace.java')
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/CopyPlanJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class CopyPlanJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(SRC), str(PACE), str(TEST)], check=True, capture_output=True, text=True)
            r = subprocess.run(['java', '-cp', d, 'dev.nxnative.android.CopyPlanJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')

    def test_a_copy_goes_on_where_it_stopped(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(SRC), str(PACE), str(TEST)], check=True, capture_output=True, text=True)
            source, out = Path(d) / 'source', Path(d) / 'out'
            data = bytes(i * 7 % 251 for i in range(50000)); source.write_bytes(data)

            def copy(known=1, same_start=1, end=-1, drop=0):
                return subprocess.run(['java', '-cp', d, 'dev.nxnative.android.CopyPlanJvmTest', 'copy', str(source), str(out), str(known), str(same_start), str(end), str(drop)],
                                      capture_output=True, text=True)
            for known in (1, 0):
                for same_start in (1, 0):
                    with self.subTest(known=known, same_start=same_start):
                        out.unlink(missing_ok=True)
                        self.assertEqual(copy(known, end=20).returncode, 9)
                        self.assertTrue(10000 < out.stat().st_size < 40000)
                        r = copy(known, same_start); self.assertEqual(r.returncode, 0, r.stderr)
                        self.assertEqual(out.read_bytes(), data)
            changed = data[:100] + b'x' + data[101:]
            out.write_bytes(changed[:30000]); copy()
            self.assertEqual(out.read_bytes(), changed)          # the phone has not restarted: what is there is not made again
            for lost in changed[:30000], data[:20000] + bytes(10000), bytes(50000), data + b'more':   # it has: a file can keep its length and lose its bytes
                out.write_bytes(lost); copy(same_start=0)
                self.assertEqual(out.read_bytes(), data)
            out.unlink()
            r = copy(drop=20000); self.assertEqual(r.returncode, 0, r.stderr)   # a provider that ends the file early, again and again
            self.assertEqual(out.read_bytes(), data)


if __name__ == '__main__':
    unittest.main()
