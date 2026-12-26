"""The order actually opened by Home, and the actions and picture choices its rows describe."""
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

APP = Path(__file__).resolve().parents[3] / 'android/app/src'
SRC = APP / 'main/java/dev/nxnative/android'
RES = APP / 'main/res'
JDK = shutil.which('javac') and shutil.which('java')


def between(s, start, stop):
    a = s.index(start)
    return s[a:s.index(stop, a)]


def words(path):
    return {s.get('name'): s.text for s in ET.parse(path).findall('string')}


class HomeActions(unittest.TestCase):
    def run_java(self, body, *sources):
        with tempfile.TemporaryDirectory() as tmp:
            java = Path(tmp) / 'Check.java'
            java.write_text('package dev.nxnative.android;\nimport java.util.*;\nimport java.io.File;\n'
                            'import java.text.Collator;\n' + body)
            for cmd in (['javac', '-d', tmp, java, *[SRC / s for s in sources]],
                        ['java', '-cp', tmp, 'dev.nxnative.android.Check']):
                r = subprocess.run(cmd, cwd=tmp, text=True, capture_output=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(JDK, 'no JDK')
    def test_sort_the_page_that_exists(self):
        # Run the real menu callback, comparators and page construction, with one
        # queued file (no Game) and with the Android resource locale fixed.
        home = (SRC / 'GroupsHome.java').read_text()
        states = (APP / 'ondevice/java/dev/nxnative/android/Ondevice.java').read_text()
        make = between(home, 'waiting.sort(', '\n    }')
        self.run_java('''
class Ondevice { %s }
class Check {
    %s
    %s
    static final Map<String,String> LAST = new HashMap<>();
    static class R { static class string { static int groups_yours, groups_recent, groups_new, groups_ready, groups_all; } }
    static class Prefs { static long playedMs(Object a, String id) { return Long.parseLong(id); } }
    record Game(String titleId, String gameDir, long used) {}
    static class Info { boolean work; }
    record Item(Game g, String id, String name, Info ti, int turn) { Item copy() { return this; } }
    record Group(String key, int label, List<Item> items) {}
    Object a;
    String made;
    List<Group> groups;
    List<Item> all = new ArrayList<>(), waiting = new ArrayList<>();
    List<Group> sorted() {
        List<Item> recent = new ArrayList<>(all), fresh = new ArrayList<>();
        %s
    }
    %s
    void arrange() { groups = sorted(); }
    void pick(int w) { %s }
    public static void main(String[] args) throws Exception {
        StringBuilder wrong = new StringBuilder();
        for (int count : new int[]{2, 6, 7}) {
            Check p = new Check();
            String page = count <= 6 ? "yours" : "all";
            for (int i = 0; i < count; ++i) {
                String id = String.valueOf(i);
                File f = new File(id);
                f.createNewFile();
                if (!f.setLastModified(1000000000L + 5000L * (i == 1 ? 20 : i))) throw new AssertionError();
                p.all.add(new Item(new Game(id, id, i == 0 ? 20 : i), id, "ZABCDXY".substring(i, i+1), null, -1));
            }
            p.waiting.add(new Item(null, "queue", "first", null, 0));
            p.arrange();
            for (int w : new int[]{NAME, MOST_PLAYED, LAST_PLAYED, NEWEST}) {
                LAST.put(page, "0");
                chosen = "0";
                p.pick(w);
                List<Item> sorted = p.groups.stream().filter(g -> g.key.equals(page)).findFirst().orElseThrow().items;
                int first = w == NAME || w == NEWEST ? 1 : w == MOST_PLAYED ? count-1 : 0;
                if (!Integer.toString(first).equals(sorted.get(0).id) || !page.equals(openKey)
                        || LAST.containsKey(page) || chosen != null || sorted.size() != count + (count <= 6 ? 1 : 0)
                        || count <= 6 && sorted.get(count).g != null || p.waiting.get(0).g != null)
                    wrong.append(count + " games, order " + w + " opened " + openKey + ", first " + sorted.get(0).id + ", wanted " + first + "\\n");
            }
        }
        if (wrong.length() != 0) throw new AssertionError(wrong);
    }
}''' % (re.search(r'static final int TILE_RUNNING = [^;]*;', states)[0],
         between(home, 'private static final int RECENT_MAX', 'private static final long HOLD_MS'),
         between(home, 'private static final int NAME', '/** Whether a game still'),
         make.replace('getResources().getConfiguration().getLocales().get(0)', 'Locale.ROOT'),
         between(home, 'private Comparator<Item> by(', '/** Whether a game that can be played'),
         between(home, 'order = w;', '}).setNegativeButton')), 'HomeWork.java')

    def test_default_routes(self):
        home = (SRC / 'GroupsHome.java').read_text()
        main = (SRC / 'MainActivity.java').read_text()
        settings = (SRC / 'GroupsSettings.java').read_text()
        rows = re.findall(r'\{(R.string.[^}]+)\}', between(settings, 'int[][] ROWS', '};'))
        pages = re.findall(r'part\(R.string.(\w+),', between(settings, 'List<GroupsPage.Part> parts', 'GroupsPage page ='))
        self.assertRegex(home, r'line_sliders, .*a.page\(true\)')
        for page, label, action in [('groups_saves_files', 'home_import_keys_file', 'pickNspKeys(null)'),
                                    ('common_help', 'common_check_for_updates', 'Updater.checkNow(this)')]:
            self.assertIn('R.string.' + label, rows[pages.index(page)])
            self.assertIn('R.string.' + label + '), v -> ' + action, main)
        self.assertRegex(home, r'groups_options .*\n.*a.manage\(i.g\)')
        self.assertIn('case GameSettings.SAVES -> part(R.string.game_saves', (SRC / 'GroupsGame.java').read_text())
        self.assertIn('R.string.home_back_up_saves), v -> SaveUi.backup(this, g)', main)

    def test_tap_names_the_action(self):
        check = between((SRC / 'MainActivity.java').read_text(), 'private void check(Game card', '// an untested build: the tile')
        for start, tap in [('if (gpu != null && held', 'Ondevice.prepare('), ('else if (offer)', 'updateShaders(g)')]:
            offer = check[check.index(start):].split('st.setOnClickListener', 1)
            with self.subTest(tap=tap):
                self.assertIn('GroupsHome.playNow(Tx.s(R.string.game_update_shaders))', offer[0])
                self.assertIn(tap, offer[1].splitlines()[0])
        self.assertIn('GroupsHome.playNow(gameOffer)', check[check.index('// A newer version is there'):])
        self.assertRegex(check, r'playNow\(gameOffer\).*\n.*st.setOnClickListener\(v -> prepareNewer\(g\)\)')
        self.assertLess(check.index('DumpLayout.updateOffer('), check.index('runOnUiThread('))
        for path in RES.glob('values*/strings.xml'):
            w = words(path)
            self.assertNotEqual(w['state_offer'], w['game_update_shaders'], path)
            self.assertIn('%1$s', w['state_game_update_version'], path)

    def test_picture_stages(self):
        w = words(RES / 'values/strings.xml')
        self.assertEqual(w['common_upscaler'], 'Game image')
        self.assertEqual(w['common_screen_scaling'], 'Final screen scaling')
        self.assertEqual(w['game_same_as_game'], 'Same as game')
        for path in RES.glob('values*/strings.xml'):
            w = words(path)
            for key in ('common_upscaler', 'common_screen_scaling', 'game_same_as_game'):
                self.assertTrue(w[key], path)
        self.assertIn('GameUpscaler.screenDefaultLabel(a, g.titleId)', (SRC / 'GameSettings.java').read_text())
        self.assertIn('i < 0 ? screenDefaultLabel(c, titleId)', (SRC / 'GameUpscaler.java').read_text())

    @unittest.skipUnless(JDK, 'no JDK')
    def test_inherited_and_selected_values_differ(self):
        gs = (SRC / 'GameSettings.java').read_text()
        up = (SRC / 'GameUpscaler.java').read_text()
        row = next(l for l in gs.splitlines() if 'common_screen_scaling' in l and 'picture.add' in l)
        self.run_java('''
class Check {
    static class Context {}
    static class Prefs { static boolean dlssGame(String id) { return id.equals("dlss"); } }
    static class R {
        static class array { static int arr_screen_scale; }
        static class string { static String game_same_as_game = "same", game_default_value = "Default (%%1$s)"; }
    }
    static class Tx {
        static String s(String key, Object... args) { return String.format(key, args); }
        static String[] arr(int key) { return DlssTune.SCREEN_NAMES; }
    }
    static int mode;
    static Integer stored;
    static class GameUpscaler {
        %s
        static int liveMode(Context c, String id) { return mode; }
        static boolean ownScreen(Context c, String id) { return stored != null; }
        static Integer storedScreen(Context c, String id) { return stored; }
        %s
    }
    %s
    %s
    static void check(int m, Integer choice, String id, String expected) {
        Context a = new Context();
        stored = choice;
        mode = m;
        int sc = GameUpscaler.screen(a, id);
        String value = %s;
        if (!value.equals(expected)) throw new AssertionError(value + " instead of " + expected);
    }
    public static void main(String[] args) {
        for (int m : new int[]{0, 1, 2, 4}) check(m, null, "game", "same");
        check(4, 4, "game", "SGSR 1");
        check(4, 1, "game", "Bilinear");
        check(3, null, "game", "Default (Bilinear)");
        check(5, null, "game", "Default (SGSR 1)");
        check(4, null, "dlss", "Default (SGSR 1)");
    }
}''' % (between(up, 'static final int MODE_DEFAULT', '/** RCAS'),
         between(up, 'static int screen(Context', 'static void screen('),
         re.search(r'static String shortName\(.*', gs)[0], re.search(r'static String dflt\(.*', gs)[0],
         row.split('.value(', 1)[1].split(').wrapValue()', 1)[0].split(').chevron(', 1)[0]),
         'DlssTune.java', 'Words.java')

    def test_long_values_can_wrap(self):
        game = (SRC / 'GameSettings.java').read_text()
        for label in ('game_fit_to_screen', 'common_screen_scaling'):
            row = next(l for l in game.splitlines() if label in l and 'picture.add' in l)
            ui = (SRC / 'Ui.java').read_text()
            end = re.search(r'value.setMaxLines\(end \? (\d+)', ui)
            if '.wrapValue()' not in row:
                self.assertGreater(int(end[1]), 1, row)
        self.assertRegex((SRC / 'Ui.java').read_text(), r'Setting wrapValue\(\).*value.setMaxLines\([2-9]\)')

    def test_section_tabs_can_wrap(self):
        self.assertIn('case GameSettings.STORAGE -> part(R.string.groups_files_mods', (SRC / 'GroupsGame.java').read_text())
        self.assertIn('new Tabs(s, names, null,', (SRC / 'GroupsPage.java').read_text())
        tab = between((SRC / 'Tabs.java').read_text(), 'Tab(String name', 'void says(')
        self.assertNotIn('setMaxLines(1)', tab)
        self.assertIn('setMaxLines(count == null ? 2 : 1)', tab)
        self.assertIn('setMaxWidth(', tab)


if __name__ == '__main__':
    unittest.main()
