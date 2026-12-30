"""Home's words about a game's update and its "Getting ready" page agree (PRAGMATA, 2026-12-24: "Updating in the background" on its card, and not on the page). HomeWork on
the JVM, with the job's states read from Ondevice, and a source check that the page and the words both ask it. Skipped without a JDK (the JVM part)."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import launcher_src

APP = launcher_src.APP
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
            r = subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', tmp, str(stub), str(SRC / 'HomeWork.java'), str(SRC / 'SkyPace.java'), str(test)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run(['java', '-cp', tmp, 'dev.nxnative.android.HomeWorkJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_home_uses_it_for_both(self):
        home = (SRC / 'GroupsHome.java').read_text()
        self.assertRegex(home, r'if \(i\.ready && updating\(ti, i\.turn\)\) \{ waiting\.add\(i\.copy\(\)\)')
        self.assertIn('return HomeWork.lists(', home)
        self.assertIn('HomeWork.pages(all.size()', home)
        self.assertIn('return HomeWork.opens(pages, openKey,', home)
        self.assertIn('HomeWork.says(Ondevice.tileState(), ready, asks)', home)
        self.assertIn('boolean asks = buildsFirst(this, g);', (SRC / 'MainActivity.java').read_text())

    def test_an_update_offered_or_paused_can_be_tapped(self):
        """Metroid Prime 4 on 821: paused by the player, then another game's job; its line read "You can play now · Update available" and a tap did nothing"""
        check = (SRC / 'MainActivity.java').read_text().split('private void check(Game card', 1)[1].split('/** The game\'s Manage sheet', 1)[0]
        for words in ('state_offer', 'home_ready_shaders_need_one_update', 'state_update_paused', 'state_tap'):
            for m in re.finditer(r'state\(st, [^\n]*R\.string\.%s\b[^\n]*\n((?:[^\n]*\n){2})' % words, check):
                self.assertIn('st.setOnClickListener(', m.group(1), words)
        self.assertIn('state_update_paused, Tx.percent(part)', check)   # its last step has its own count: every step before it is done, so overall() said 100 %
        self.assertLess(check.index('state_update_paused'), check.index('autoCodeUpdate'))   # the automatic update leaves a paused job alone: it must not say that it goes on soon

        home = (SRC / 'GroupsHome.java').read_text()
        self.assertIn('go(i, shown != null ? shown : ', home)   # the "Getting ready" card opens at the game it shows, not at an update listed before it
        self.assertIn('(i.ti.st.hasOnClickListeners() || a.updating(i.ti.st))) line.setOnClickListener(', home)   # said before the tap is set
        self.assertIn('paused(i) ? Tx.s(R.string.prepare_resume)', home)

    def test_a_card_in_work_opens_its_page(self):
        """Dan on 846: a tap on a card of "Getting ready" did what the large button does, so it started a game being updated, and it paused a new one"""
        home = (SRC / 'GroupsHome.java').read_text()
        tap = home.split('private Cover cover(Item i, float room)', 1)[1].split('setOnLongClickListener', 1)[0]
        first = tap.index('if (leads(i, room >= 0)) { if (now != i) choose(i, true); details(i); }')
        for press in ('main.performClick()', 'i.ti.st.performClick()'):
            self.assertLess(first, tap.index('else ' + press if 'main' in press else press))
        self.assertIn('return inWork(i) && (row || !i.ready);', home)   # a game that can be played still starts from its place among the others

    def test_every_language_says_the_same_things(self):
        keys = ['state_play', 'state_update_paused', 'state_soon', 'state_after_game', 'state_tap', 'state_offer']
        files = [f for f in (APP / 'main/res').glob('values*/strings.xml')]
        self.assertGreater(len(files), 16)
        for f in files:
            text = f.read_text(encoding='utf-8')
            have = {k: re.search(r'<string name="%s">(.+?)</string>' % k, text) for k in keys}
            self.assertEqual([k for k in keys if not have[k]], [], f)
            self.assertIn('%1$s', have['state_update_paused'].group(1), f)
            older = re.search(r'<string name="prepare_ready_u00b7_older_shaders">(.+?)</string>', text).group(1)
            self.assertTrue(older.startswith(have['state_play'].group(1) + ' '), f)   # a state that is one whole text begins with the same words


if __name__ == '__main__':
    unittest.main()
