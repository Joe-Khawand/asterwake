"""Two separate Joy-Con as one player on Android (JoyCons.java with android/app/src/jvmtest's JoyConsJvmTest). The host's side is checked in dm/host/tests/t_hid.c
(t_joy_pair) and t_android_joypair.c. The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android/JoyCons.java'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/JoyConsJvmTest.java'
ACTIVITY = REPO / 'android/app/src/main/java/dev/nxnative/android/GameActivity.java'


class Wiring(unittest.TestCase):
    def test_activity_sends_a_pair_as_one_device(self):
        t = ACTIVITY.read_text(encoding='utf-8')
        for call in ('Native.key(e.getDeviceId()', 'Native.axes(e.getDeviceId()', 'order.plays(e.getDeviceId())'):
            self.assertNotIn(call, t)
        self.assertIn('joyKey(raw, joys.paired(raw.getDeviceId()))', t)

    def test_setting_is_on_by_default(self):
        self.assertIn('getBoolean("joy_pair", true)', ACTIVITY.with_name('Prefs.java').read_text(encoding='utf-8'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class JoyConsJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            c = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(SRC), str(TEST)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run(['java', '-cp', d, 'dev.nxnative.android.JoyConsJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
