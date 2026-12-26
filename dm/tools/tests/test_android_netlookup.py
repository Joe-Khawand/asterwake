"""A game's missing picture and name from the internet (NetLookup) on the JVM, against a server on this computer: what is sent, kept, refused and asked for again.
Also a source check: the game's own files come first, and the addresses are in NetLookup alone. Skipped without a JDK (the JVM part)."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/NetLookupJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class NetLookupJvm(unittest.TestCase):
    def test_lookup(self):
        with tempfile.TemporaryDirectory(prefix='netlookup_') as tmp:
            r = subprocess.run(['javac', '-d', tmp, *(str(SRC / f'{c}.java') for c in ('NetLookup', 'Nacp', 'GameNames')), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run(['java', '-cp', tmp, 'dev.nxnative.android.NetLookupJvmTest', tmp], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


class NetLookupSource(unittest.TestCase):
    def test_own_files_first(self):
        meta = (SRC / 'GameMeta.java').read_text()
        self.assertIn('m != null && m.title != null ? null : NetIcons.name(', meta)
        self.assertIn('m != null && m.icon != null ? null : NetIcons.get(', meta)
        self.assertIn('getBoolean("online_details", true)', (SRC / 'Prefs.java').read_text())

    def test_a_game_being_prepared_shows_its_cards_picture(self):
        card = (SRC.parents[4] / 'ondevice/java/dev/nxnative/android/Ondevice.java').read_text()
        home = (SRC / 'MainActivity.java').read_text()
        for text in (card, home[home.index('private View prepTile()'):home.index('private void workTile(')]):
            self.assertIn('Covers.show(tile, g)', text)
            self.assertRegex(text, r'GameMeta\.loadControl\(.*g\.titleId, null, m ->')   # with a title ID: the kept or online picture too
        self.assertNotIn('GameMeta.load(job.dump()', card)

    def test_a_missing_picture_is_looked_for_again_on_return(self):
        home = (SRC / 'MainActivity.java').read_text()
        self.assertRegex(home[home.index('void onResume()'):], r'^[^}]*?\{[\s\S]{0,1500}?NetIcons\.due\(\)\)\) refresh\(\);')

    def test_one_place_for_the_sources(self):
        for host in ('tinfoil.media', 'nlib.cc', 'igdb.com'):
            self.assertEqual(['NetLookup.java'], [f.name for f in SRC.glob('*.java') if host in f.read_text()])


if __name__ == '__main__':
    unittest.main()
