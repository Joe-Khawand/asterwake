"""The axes of a gamepad's own motion sensors on Android (PadAxes.java with android/app/src/jvmtest's PadAxesJvmTest). The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
MAIN = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/PadAxesJvmTest.java'


class Wiring(unittest.TestCase):
    def test_both_sensors_are_turned(self):
        t = (MAIN / 'PadMotion.java').read_text()
        self.assertEqual(t.count('PadAxes.toHost(vendor, product, joys.paired(id), e.values)'), 2)   # acceleration and rotation alike
        self.assertNotIn('e.values[', t)   # no raw axis reaches the host


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class PadAxesJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            c = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(MAIN / 'PadAxes.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run(['java', '-cp', d, 'dev.nxnative.android.PadAxesJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
