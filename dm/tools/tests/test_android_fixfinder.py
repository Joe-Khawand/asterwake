"""The launcher's fix finder (FixFinder.java with android/app/src/jvmtest's FixFinderJvmTest; FixOffer.java puts it on the exit notice): dm/tools/advanced_fix.tsv parsed by the
app's own parser, the pick (the first row of the end's rule that is still Auto for the game, settable, and not offered before), the texts, and the wiring (the APK takes the table,
the exit notice and its What it means page show the offer). The JVM part is skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
import sys as _sys
from pathlib import Path as _Path
import launcher_src
_sys.path.insert(0, str(_Path(__file__).resolve().parent))   # the tests folder, for javatext (unittest by file name does not add it)
import javatext  # noqa: E402
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
JAVA = launcher_src.APP / 'main/java/dev/nxnative/android'
TEST = launcher_src.APP / 'jvmtest/java/dev/nxnative/android/FixFinderJvmTest.java'


class Wiring(unittest.TestCase):
    def test_apk_copies_the_table(self):
        g = (REPO / 'android/app/build.gradle').read_text(encoding='utf-8')
        i = g.index("def nxAdvanced")
        self.assertIn("include 'advanced_fix.tsv'", g[i:g.index('}\n', g.index('into', i))])

    def test_exit_notice_offers_it(self):
        s = (JAVA / 'ExitWatch.java').read_text(encoding='utf-8')
        self.assertIn('FixOffer.find(a, v, rec)', s)
        self.assertIn('FixOffer.add(a, b, fix, rec)', s)    # the notice
        self.assertIn('FixOffer.add(a, mb, fix, rec)', s)   # What it means
        self.assertIn('FixOffer.memoryTip(a, id)', s)

    def test_fix_offer_sets_the_game_row(self):
        s = (JAVA / 'FixOffer.java').read_text(encoding='utf-8')
        self.assertIn('AdvancedSettings.set(c, f.name, target, set[0] ? f.value : null)', s)
        self.assertIn('"Undo"', s)

    def test_launch_overrides_reach_both_dialogs(self):
        act = (JAVA / 'GameActivity.java').read_text(encoding='utf-8')
        watch = (JAVA / 'ExitWatch.java').read_text(encoding='utf-8')
        offer = (JAVA / 'FixOffer.java').read_text(encoding='utf-8')
        settings = (JAVA / 'GameEnv.java').read_text(encoding='utf-8')
        self.assertLess(act.index('launch.applyOverrides(controls)'), act.index('int r = Native.start('))
        launch = settings[settings.index('env.addAll(user)'):settings.index('void tagRun()')]
        self.assertLess(launch.index('readBack(controls);'), launch.index('private void readBack('))
        self.assertIn('Prefs.texDetail(id, runSaver, runSoft, runLevels)', launch)
        self.assertIn('if (runDetail > 0) ExitWatch.softTextures()', launch)
        self.assertIn('if (owned) append(recordFile, "soft_textures=1', watch)
        self.assertIn('Prefs.softOfferBlocked(id, Prefs.ramSaverLevel(a, id), RendererEnv.lines(a, id))', watch)
        self.assertIn('"1".equals(rec.get("soft_textures")) || "1".equals(rec.get("soft_blocked"))', offer)
        self.assertIn('FixFinder.applicable(state(c, rec), f, id)', offer)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Finder(unittest.TestCase):
    def test_finder_on_the_jvm(self):
        with tempfile.TemporaryDirectory(prefix='fixfinder_') as t:
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(JAVA / 'AdvancedTable.java'), str(JAVA / 'FixFinder.java'), str(TEST)],
                           check=True, capture_output=True, text=True)
            r = subprocess.run(['java', '-cp', t, 'dev.nxnative.android.FixFinderJvmTest', str(REPO / 'docs/advanced_settings.tsv'), str(REPO / 'dm/tools/advanced_fix.tsv')],
                               capture_output=True, text=True)
            self.assertEqual(r.stdout.strip(), 'ok', r.stdout + r.stderr)


def setUpModule():
    javatext.install()   # the launcher text is in strings.xml: this module reads the Java source with its English


def tearDownModule():
    javatext.uninstall()


if __name__ == '__main__':
    unittest.main()
