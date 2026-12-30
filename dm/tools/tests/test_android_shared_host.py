"""The phone check and the graphics test load the shared host: the APK's first game can be one that starts without its profile here (Profile.GENERAL),
and asking for it then failed on every new install."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import launcher_src

REPO = Path(__file__).resolve().parents[3]
SRC = launcher_src.APP / 'main/java/dev/nxnative/android'

TEST = r'''
class Profile { boolean generated; static Profile of(String id) { return null; } static String missing(String id, String n) { return "This app version does not include this game"; } }
class System2 { static java.util.List<String> libs = new java.util.ArrayList<>(); static void loadLibrary(String n) { libs.add(n); } }
class Test {
    static class Native {
        NATIVE_LOADING
    }
    static class GameHost {
        GAME_LOADING
    }
    public static void main(String[] a) {
        try { GameHost.load("040077201BE50000"); throw new AssertionError("a game without a host was loaded"); } catch (IllegalStateException e) { }
        Native.loadShared(); Native.loadShared();
        if (!System2.libs.equals(java.util.List.of("nxhost_generic", "nxlaunch_generic"))) throw new AssertionError(System2.libs);
    }
}
'''


class SharedHost(unittest.TestCase):
    def test_screens_without_a_game_name_none(self):
        for name in ('ReadinessActivity', 'SelftestActivity'):
            text = (SRC / f'{name}.java').read_text()
            self.assertIn('Native.loadShared();', text)
            self.assertNotIn('GameHost.load(', text)

    def test_every_app_has_it(self):
        self.assertRegex((REPO / 'android/app/src/main/cpp/CMakeLists.txt').read_text(), r'foreach\(g generic ')

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_it_loads_where_the_first_game_does_not(self):
        text = (SRC / 'Native.java').read_text()
        host = (SRC / 'GameHost.java').read_text()
        game = host[host.index('    static void load('):host.index('    /** Validates')]
        fields = text[text.index('    static final String GENERIC'):text.index('    private Native()')]
        load = text[text.index('    static synchronized void load('):text.index('    static String host()')]
        with tempfile.TemporaryDirectory() as d:
            native = fields + re.sub(r'\bSystem\.', 'System2.', load)
            (Path(d) / 'Test.java').write_text(TEST.replace('GAME_LOADING', game).replace('NATIVE_LOADING', native))
            subprocess.run(['javac', '-d', d, f'{d}/Test.java'], check=True)
            r = subprocess.run(['java', '-cp', d, 'Test'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
