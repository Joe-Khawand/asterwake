"""Home's words about a game's update and its "Getting ready" page agree (PRAGMATA, 2026-12-24: "Updating in the background" on its card, and not on the page). HomeWork on
the JVM, with the job's states read from Ondevice, and a source check that the page and the words both ask it. Skipped without a JDK (the JVM part)."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[3] / 'android/app/src'
SRC = APP / 'main/java/dev/nxnative/android'
STATES = re.compile(r'static final int TILE_RUNNING = [^;]*;')


class HomeWork(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_words_and_page_agree(self):
        states = STATES.search((APP / 'ondevice/java/dev/nxnative/android/Ondevice.java').read_text()).group(0)
        with tempfile.TemporaryDirectory(prefix='homework_') as tmp:
            stub = Path(tmp) / 'Ondevice.java'
            stub.write_text('package dev.nxnative.android;\nfinal class Ondevice { %s }\n' % states)
            test = APP / 'jvmtest/java/dev/nxnative/android/HomeWorkJvmTest.java'
            r = subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', tmp, str(stub), str(SRC / 'HomeWork.java'), str(test)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run(['java', '-cp', tmp, 'dev.nxnative.android.HomeWorkJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_home_uses_it_for_both(self):
        home = (SRC / 'GroupsHome.java').read_text()
        self.assertRegex(home, r'if \(i\.ready && updating\(ti, i\.turn\)\) \{ waiting\.add\(i\.copy\(\)\)')
        self.assertIn('return HomeWork.lists(', home)
        self.assertIn('HomeWork.says(Ondevice.tileState(), ready, asks)', home)
        self.assertIn('boolean asks = buildsFirst(this, g);', (SRC / 'MainActivity.java').read_text())


if __name__ == '__main__':
    unittest.main()
