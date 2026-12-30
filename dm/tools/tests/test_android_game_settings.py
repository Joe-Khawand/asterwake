"""The launcher's game page (android/app GameSettings.java with GameFilesPage.gameTab, Ui.java: ⋯ on a card opens it; tabs Performance, Saves, Storage): every per-game setting still has its row and its
picker or switch, rows keep their titles short enough for one line on a phone, and the page's parts (Recommended / Custom, the sections, the wide window's rail)
are there. The texture controls also run on the JVM. The look is checked on the phone (android/README.md, The launcher)."""
import re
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
SRC = launcher_src.APP / 'main/java/dev/nxnative/android'

# A row's title, one line at the normal font scale on a 1080-wide phone (about 22 characters with a switch at its end)
MAX_TITLE = 25   # the game page's controller row shares Settings' "Controller: in-game panel"


def titles(src):
    return re.findall(r'new Ui\.Setting\((?:a|this), "[^"]+", "([^"]+)"', src)


class GameSettingsPage(unittest.TestCase):
    def setUp(self):
        self.gs = (SRC / 'GameSettings.java').read_text(encoding='utf-8')

    def test_every_setting_reachable(self):
        for call in ('presets(a, g, again)', 'resolution(a, g, again)', 'scene(a, g, again)', 'upscaler(a, g, again)', 'sharpness(a, g, again)', 'dlssMode(a, g, again)',
                     'clarity(a, g, again)', 'dlssSharp(a, g, again)', 'display(a, g, again)', 'aspect(a, g, again)', 'cap(a, g, again)', 'drs(a, g, again)',
                     'driver(a, g, again)', 'gpuTiming(a, g, again)', 'ramSaver(a, g, again)', 'language(a, g, again)', 'consoleMode(a, g, again)', 'xbox(a, g, again)', 'PadMapUi.forGame(a, g, again)', 'env(a, g, again)',
                     'Prefs.resetGame(a, id)', 'Prefs.backToRecommended(a, id)'):
            self.assertIn(call, self.gs, f'{call}: its row is gone')
        for setter in ('fullVegetation', 'skipLayers', 'hold60', 'decouple', 'instancedDraws', 'classicPasses', 'keepGpuUp', 'psoAsync', 'pauseOnReturn', 'pinThreads'):
            self.assertIn(f'Prefs.{setter}(a, id, on)', self.gs, f'{setter}: its switch is gone')
        self.assertIn('Prefs.rumbleOwn(a, id, ', self.gs)
        self.assertIn('Prefs.gameOption(a, id, opt.env, checked)', self.gs, "the profile's options")

    def test_reset_clears_every_choice(self):   # a new per-game setting is in GAME_SETTINGS, or here because it is no choice in the game's settings
        prefs = (SRC / 'Prefs.java').read_text(encoding='utf-8')
        cleared = set(re.findall(r'"(\w+)"', prefs.split('GAME_SETTINGS = {')[1].split('};')[0]))
        kept = {'env', 'lp_mode', 'opt_', 'ndsr_seen', 'layer_build', 'layer_explained', 'big_pages', 'save_migrated', 'shader_update_dismissed',   # reset by a line of its own, or a note of the app's
                'save_initialized', 'companion_screen', 'own_rate', 'cheats_on', 'mods_off', 'edition_program1', 'lp_', 'mode'}
        self.assertEqual(sorted(set(re.findall(r'gameKey\("(\w+)"', prefs)) - cleared - kept), [])
        self.assertIn('TouchMode.mode(c, titleId, null);', prefs.split('static void resetGame')[1].split('\n    }')[0])

    def test_gpu_diagnostics(self):
        prefs = (SRC / 'Prefs.java').read_text(encoding='utf-8')
        self.assertIn('getBoolean(gameKey("gpu_diagnostics", titleId), false)', prefs)
        self.assertRegex(prefs, r'GAME_SETTINGS = \{[^}]*"gpu_diagnostics"', 'Reset to defaults clears it')
        self.assertIn('.toggle(a, Prefs.gpuDiagnostics(a, id), (b, on) -> Prefs.gpuDiagnostics(a, id, on))', self.gs)
        act = (SRC / 'GameEnv.java').read_text(encoding='utf-8')
        before_user = act.split('env.addAll(user);')[0]
        block = before_user.split('if (Prefs.gpuDiagnostics(act, id)) {')[1].split('}')[0]
        self.assertIn('env.add("DM_VK_CRUMBS=2")', block)
        self.assertIn('if (ThorProfile.OOT.equals(id)) env.add("DM_VK_GRID_TRACE=2")', block)
        self.assertIn('!Prefs.debugLogs(act) && user.stream().noneMatch(kv -> kv.startsWith("DM_LOG="))', block)
        self.assertIn('env.add("DM_LOG=perf,draw,sync,shader,tex,present")', block)

    def test_keep_gpu_clock_up(self):   # honors the player's setting and the profile, with off as the default for games without a recommendation
        prefs = (SRC / 'Prefs.java').read_text(encoding='utf-8')
        self.assertIn('getBoolean(gameKey("vk_adpf_span_any", titleId), Recommend.bool(rec(c, titleId, Recommend.KEEP_GPU_UP), false))', prefs)
        self.assertRegex(prefs, r'GAME_SETTINGS = \{[^}]*"vk_adpf_span_any"', 'Reset to defaults clears it')
        act = (SRC / 'GameActivity.java').read_text(encoding='utf-8') + (SRC / 'GameEnv.java').read_text(encoding='utf-8')
        self.assertIn('if (Prefs.keepGpuUp(act, id)) env.add("DM_VK_ADPF_SPAN_ANY=1");', act, 'only the switch on passes the env line')
        self.assertNotIn('DM_VK_ADPF_SPAN=', act, 'the launcher never sets the share itself')
        self.assertRegex(self.gs, r'speed\.add\(track\(recRows, Recommend\.KEEP_GPU_UP, new Ui\.Setting\(a, "[^"]+", "Keep the chip awake", null\)\s*\.toggle\(a, Prefs\.keepGpuUp\(a, id\)', 'a Speed row with a recommendation on the Performance tab')
        self.assertIn('the phone runs warmer', self.gs, 'the row says the cost')

    def test_ram_saver_and_texture_detail(self):   # RAM saver is one switch; Texture detail (soft textures) is its own Picture row; old Strong moves to both, once
        prefs = (SRC / 'Prefs.java').read_text(encoding='utf-8')
        self.assertIn('if (p.contains(gameKey("ram_saver2", titleId))) return p.getBoolean(gameKey("ram_saver2", titleId), false) ? 1 : 0;', prefs, 'a stored switch is On or Off, never Strong')
        self.assertIn('Profile.switch2(titleId), memoryNote(c, titleId), m.totalMem);', prefs, 'never set: by the device and what the game needs, no profile (test_android_exitnotice.py test_ram_saver_start)')
        self.assertRegex(prefs, r'static int ramSaverLevel\(.*\n(.*\n){2}.*"ram_saver_level".*\n.*"ram_saver2".*\n.*return ramSaverDefault', 'the player\'s own choice comes first')
        self.assertIn('memoryFile(c, titleId).delete();', prefs, 'Reset to defaults forgets what was measured')
        self.assertIn('if (strong && !ownTexDetail(c, titleId)) editTexDetail(e, titleId, 2);', prefs, 'Strong starts Texture detail at Softest')
        self.assertRegex(prefs, r'GAME_SETTINGS = \{[^}]*"ram_saver_strong", "ram_saver2", "ram_saver_level"', 'Reset to defaults clears the old and new keys')
        act = (SRC / 'GameActivity.java').read_text(encoding='utf-8') + (SRC / 'GameEnv.java').read_text(encoding='utf-8')
        self.assertIn('if (Prefs.ramSaver(act, id) || Prefs.ownRamSaver(act, id)) env.add("DM_VK_RAM_SAVER=" + Prefs.ramSaverLevel(act, id));', act, 'On passes 1, Strong 2, a chosen Off 0')
        self.assertNotIn('env.add("DM_VK_TEX_SOFT', act, 'Texture detail is the Advanced rows: they come with the Advanced lines, once')
        self.assertIn('editTexDetail(e, titleId, null);   // (kept in its Advanced rows', prefs, 'Reset to defaults resets Texture detail')
        self.assertIn('picture.add(new Ui.Setting(a, "🧶", "Texture detail", v -> texDetail(a, g, again))', self.gs, 'a Picture row for every game')
        self.assertIn('return p != null && p.texSoft ? 1 : 0;', prefs, 'the default is Full unless the profile says tex_soft on')
        self.assertIn('return ownTexDetail(c, titleId) ? v + 1 : 0;', prefs, 'nothing chosen shows as Automatic, the first choice')
        self.assertIn('v == null || v == 0 ? null : v - 1', self.gs, 'Automatic clears the stored choice')
        for g in (REPO / 'dm/games').glob('*/game.tsv'):
            self.assertNotRegex(g.read_text(encoding='utf-8'), r'(?m)^tex_soft\s+on', f'{g}: no game needs softer textures set for it')

    @unittest.skipUnless(shutil.which('java'), 'no JDK')
    def test_texture_and_reset_at_first_commit(self):
        """End each action at its first durable edit. Texture settings must agree and a reset must clear this game's picture choices together."""
        p = (SRC / 'Prefs.java').read_text()
        a = (SRC / 'AdvancedSettings.java').read_text()
        code = '''import java.util.*;
class Prefs {
    static class Context {}
    static class Profile {
        boolean texSoft; static Profile of(String id) { return null; }
        static class Option { String env; } Option[] options;
    }
    static class TouchMode { static void mode(Context c, String id, String v) {} }
    static java.io.File memoryFile(Context c, String id) { return new java.io.File("note"); }
    static String gameKey(String k, String id) { return k + "@" + id; }
    static final SharedPreferences prefs = new SharedPreferences();
    static SharedPreferences of(Context c) { return prefs; }
    static int saver;
    static int ramSaverLevel(Context c, String id) { strongMoved(c, id); return saver; }
    static final Error stop = new Error();
    static class SharedPreferences {
        Map<String,Object> disk = new HashMap<>();
        String getString(String k, String d) { return (String)disk.getOrDefault(k, d); }
        boolean getBoolean(String k, boolean d) { return (boolean)disk.getOrDefault(k, d); }
        boolean contains(String k) { return disk.containsKey(k); }
        Editor edit() { return new Editor(); }
        class Editor {
            Map<String,Object> next = new HashMap<>(disk);
            Editor putString(String k, String v) { next.put(k, v); return this; }
            Editor putBoolean(String k, boolean v) { next.put(k, v); return this; }
            Editor remove(String k) { next.remove(k); return this; }
            boolean commit() { disk = next; throw stop; }
        }
    }
    static class AdvancedSettings {
        private static final String PREFIX = "adv:";
        @advanced@
    }
    @texture@
    @reset@
    static void cut(Runnable action, String on, String levels) {
        try { action.run(); throw new AssertionError("no commit"); }
        catch (Error e) { if (e != stop) throw e; }
        if (!Objects.equals(on, AdvancedSettings.own(null, "DM_VK_TEX_SOFT", "g"))
                || !Objects.equals(levels, AdvancedSettings.own(null, "DM_VK_TEX_SOFT_LEVELS", "g")))
            throw new AssertionError("partial texture choice " + prefs.disk);
    }
    static void advice(int recommended, boolean changeSaver, boolean changeDetail, String... extra) {
        Map<String,Object> before = new HashMap<>(prefs.disk);
        MemoryDefaults tip = memoryDefaults(null, "g", recommended, List.of(extra));
        if ((tip != null) != (changeSaver || changeDetail)
                || tip != null && (tip.saver != changeSaver || tip.detail != changeDetail) || !prefs.disk.equals(before))
            throw new AssertionError("memory advice " + saver + " " + recommended + " " + before);
    }
    public static void main(String[] args) {
        if (texDetail(null, "g") != 0) throw new AssertionError("automatic full");
        saver = 2;
        if (texDetail(null, "g") != 2 || ownTexDetail(null, "g")) throw new AssertionError("automatic Strong");
        advice(2, false, false);
        if (texDetail("g", 2, "0", null) != 0 || texDetail("g", 2, null, "1") != 1 ||
                texDetail("g", 2, "1", null) != 2 || texDetail("g", 1, null, "2") != 0 ||
                texDetail("g", 1, "0.0", null) != 0 || texDetail("g", 2, null, "1.0") != 1 ||
                texDetail("g", textureNumber("2 # strong"), null, null) != 2 ||
                texDetail("g", 0, "", "") != 0 || texDetail("g", 2, "", "0") != 1)
            throw new AssertionError("run overrides");
        if (!softOfferBlocked("g", 1, List.of("DM_VK_TEX_SOFT=0")) ||
                !softOfferBlocked("g", 0, List.of("DM_VK_RAM_SAVER=2")) ||
                softOfferBlocked("g", 2, List.of("DM_VK_RAM_SAVER=2", "DM_VK_RAM_SAVER=1")))
            throw new AssertionError("next launch overrides");
        saver = 1;
        if (texDetail(null, "g") != 0) throw new AssertionError("ordinary saver");
        advice(1, false, false);
        advice(2, true, false);
        advice(2, false, false, "DM_VK_RAM_SAVER=1");
        cut(() -> texDetail(null, "g", 0), "0", null);
        advice(2, true, true);
        advice(1, false, false);
        advice(2, false, false, "DM_VK_TEX_SOFT=0");
        prefs.disk.put("adv:DM_VK_TEX_SOFT", "0");
        advice(2, false, false);
        prefs.disk.remove("adv:DM_VK_TEX_SOFT");
        saver = 2;
        advice(2, false, true);
        cut(() -> texDetail(null, "g", 1), "1", "1");
        advice(2, false, true);
        saver = 1;
        cut(() -> texDetail(null, "g", 2), "1", "2");
        advice(2, true, false);
        cut(() -> texDetail(null, "g", null), null, null);
        prefs.disk.put("ram_saver_strong@g", true);
        cut(() -> strongMoved(null, "g"), "1", "2");
        if (prefs.contains("ram_saver_strong@g") || !prefs.getBoolean("ram_saver2@g", false)) throw new AssertionError("migration");
        advice(2, true, false);
        for (int hold : new int[]{0, 1}) {
            prefs.disk.put("scene_hold@g", hold);
            prefs.disk.put("scene_hold@other", 1 - hold);
            prefs.disk.put("op_mode@g", hold + 1);
            prefs.disk.put("dlss_mode@g", 2);
            cut(() -> resetGame(null, "g"), null, null);
            if (prefs.contains("scene_hold@g") || prefs.contains("op_mode@g") || prefs.contains("dlss_mode@g") ||
                    !Objects.equals(prefs.disk.get("scene_hold@other"), 1 - hold))
                throw new AssertionError("picture after reset " + prefs.disk);
        }
        if (prefs.contains("ram_saver2@g")) throw new AssertionError("reset");
        cut(() -> texDetail(null, "g", 0), "0", null);
        saver = 2;
        if (texDetail(null, "g") != 0) throw new AssertionError("explicit full on Strong");
        prefs.disk.put("ram_saver_strong@g", true);
        cut(() -> strongMoved(null, "g"), "0", null);
    }
}'''
        code = code.replace('@advanced@', a[a.index('private static String key('):a.index('/** Auto again')])
        code = code.replace('@texture@', p[p.index('private static void strongMoved('):p.index("/** The dialog's choices: Automatic")])
        code = code.replace('@reset@', p[p.index('static final String[] GAME_SETTINGS'):p.index('// ---- Recommended settings')])
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'Prefs.java').write_text(code)
            subprocess.run(['java', 'Prefs.java'], cwd=d, check=True)

    @unittest.skipUnless(shutil.which('java'), 'no JDK')
    def test_switches_when_stopped_before_the_background_write(self):
        p = (SRC / 'Prefs.java').read_text()
        setter = p[p.index('static void fpsLocker('):p.index('static int fpsCap(Context c)')]
        lower = self.gs.split('String lowerKey = ', 1)[1].split('.says(', 1)[0]
        code = '''import java.util.*;
class Prefs {
    static class Context {}
    static String gameKey(String k, String id) { return k + "@" + id; }
    static Prefs of(Context c) { return new Prefs(); }
    static Map<String,Boolean> disk = new HashMap<>(), memory = new HashMap<>();
    Prefs edit() { return this; }
    Prefs putBoolean(String k, boolean v) { memory.put(k, v); return this; }
    void apply() {}   // the queued write has not run yet
    boolean commit() { disk.putAll(memory); return true; }
    @setter@
    public static void main(String[] args) {
        Context a = new Context();
        String id = "g", lowerKey = @key@;
        boolean on = false;
        @toggle@;
        memory.clear();   // launcher stopped
        fpsLocker(a, id, true);
        memory.clear();
        if (!disk.equals(Map.of("quiet_lower_screen@g", false, "fps_locker@g", true)))
            throw new AssertionError("saved switches " + disk);
    }
}'''
        code = code.replace('@setter@', setter).replace('@key@', lower.split(';')[0])
        code = code.replace('@toggle@', lower.split('(b, on) -> ')[1].rstrip()[:-1])
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'Prefs.java').write_text(code)
            subprocess.run(['java', 'Prefs.java'], cwd=d, check=True)

    def test_step_slider_default_locks(self):   # Default ticked: the slider can't move (a move was dropped at OK); unticked: OK keeps where the slider is
        ss = (SRC / 'StepSlider.java').read_text(encoding='utf-8')
        self.assertIn('sb.setEnabled(!on);', ss, 'Default ticked locks the slider')
        self.assertIn('if (on && di >= 0) sb.setProgress(di);', ss, 'Default ticked shows the default step')
        self.assertIn('set.accept(d != null && d.isChecked() ? null : sb.getProgress());', ss, 'OK saves the slider position')

    def test_short_titles(self):
        t = titles(self.gs)
        self.assertGreater(len(t), 25)
        for s in t: self.assertLessEqual(len(s), MAX_TITLE, f'"{s}" does not fit on one line')
        self.assertIn('Skip hidden layers', t)
        self.assertIn('\n            hid.badge("Experimental")', self.gs, 'layer skipping stays experimental even when off is recommended')

    def test_sections(self):
        for key, label in (('picture', 'Picture'), ('speed', 'Speed'), ('options', 'Game options'), ('controls', 'Controls'), ('advanced', 'Advanced')):
            self.assertIn(f'"{key}", ', self.gs); self.assertIn(f'"{label}")', self.gs)
        self.assertIn('new Ui.Segmented(a, new String[] {"Recommended", "Custom"}', self.gs)
        self.assertIn('screenWidthDp >= 600', self.gs, 'a wide window gets the left column')
        self.assertIn('Ui.navItem(a, e, labels[k]', self.gs, 'the left column lists the tabs'); self.assertIn('column(a, content, all, reset)', self.gs)
        self.assertNotIn('Ui.sheet(a, "Game settings', self.gs, 'a page, not a dialog')

    def test_ui_helpers(self):
        ui = (SRC / 'Ui.java').read_text(encoding='utf-8')
        for h in ('static final class Segmented', 'static TextView navItem(', 'static TextView statusChip(', 'Setting says(CharSequence on, CharSequence off)', 'static LinearLayout tabs(',
                  'Setting badge(CharSequence s)', 'Setting sub()'):
            self.assertIn(h, ui)

    def test_one_page(self):   # ⋯ opens the game's page: Performance (the settings), Saves, Storage under tabs, Play in its header
        ma = (SRC / 'MainActivity.java').read_text(encoding='utf-8')
        self.assertIn('void manage(Game g) { GameSettings.open(this, g); }', ma, 'no floating menu')
        self.assertNotIn('Ui.sheet(this, null, box)', ma)
        self.assertIn('{"Performance", "Game", "Saves", "Files and mods"}', self.gs)
        self.assertIn('Ui.tabs(a, labels, t, ', self.gs)
        bar = self.gs.split('private static void topBar(')[1].split('\n    }\n')[0]
        self.assertIn('v -> a.launch(g)', bar, 'Play in the top bar (a round button on a narrow window, the left column has it on a wide one)')
        self.assertIn('name.setMaxLines(play ? 2 : 1)', bar, 'a long name wraps on a narrow window')
        files = (SRC / 'GameFilesPage.java').read_text()
        self.assertNotIn('Ui.sheet(a, null, box)', files)
        self.assertIn('GameFilesPage.gameTab(a, content, g, tab.equals(SAVES))', self.gs)
        m = files.split('void gameTab(MainActivity a, LinearLayout content, Game g, boolean savesTab) {')[1].split('\n    }\n')[0]
        for s in titles(m): self.assertLessEqual(len(s), MAX_TITLE, s)
        for call in ('SaveUi.backup(a, g)', 'SaveUi.restoreList(a, g)', 'SaveUi.importPick(a, g)', 'Ondevice.prepare(a, new File(g.gameDir), true)',
                     'Ondevice.manageJob(a)', 'PackUi.exportPick(a, g)', 'PackUi.importPick(a, g)', 'Folders.dialog(a, g)', 'Shortcuts.pin(a, g)', 'a.shareLog(g.titleId)', 'a.addGames.confirmRemove(g)'):
            self.assertIn(call, m, f'{call}: the page lost it')
        self.assertIn('void gameSettings(Game g)', ma)
        self.assertIn('out.putString("game_settings", settingsGame.gameDir)', ma, 'a fold or unfold keeps the page')

    def test_switch_lines_follow_the_switch(self):   # a switch's second line says what its state does, never the opposite state
        self.assertIn('says(); });   // the value line follows the switch', (SRC / 'Ui.java').read_text(encoding='utf-8'))
        for name in ('hold', 'full', 'vegetation', 'hid'): self.assertRegex(self.gs, name + r'(\.badge\("Experimental"\))?\.says\(', name)
        self.assertNotIn('Off: drops to 30', self.gs)
        self.assertNotIn('Long-press', self.gs, 'no row has a long press')
        self.assertNotIn('.help(', self.gs)

    def test_rows_say_what_they_do(self):   # seen on the folded 1080 px screen: tags squeezing the text, "Needs Prepare again (Pr…" in place of the description
        ui = (SRC / 'Ui.java').read_text(encoding='utf-8')
        row = ui.split('static final class Setting {')[1].split('private void line()')[0]
        self.assertIn('value.setMaxLines(8);', row, 'a description wraps instead of being cut')
        self.assertLess(row.index('col.addView(value'), row.index('col.addView(tags'), 'the tags on their own line, under the text')
        self.assertIn('Setting status(CharSequence s)', ui)
        self.assertIn('s.value(opt.description);', self.gs, "an option's row always says what it does")
        self.assertIn("Needs Prepare again: patches the game's code", self.gs, 'and why it needs Prepare again: code, not shaders')
        self.assertNotIn('Needs Prepare again (Storage', self.gs)
        self.assertIn('optionIcon(opt.env)', self.gs)
        for env, icon in (('DM_OOT_MAX_RESOLUTION', '🔭'), ('DM_OOT_TEXTURE_POOL_X2', '🧠'), ('DM_OOT_FPS_UNLOCK', '⏩')): self.assertIn(icon, self.gs, env)
        self.assertNotIn('"Default · "', (SRC / 'PadMapUi.java').read_text(encoding='utf-8'), 'Button mapping never reads Default · Default')

    def test_upscaler_for_every_game(self):   # a game with Resolution presets (Ocarina of Time) has the Upscaler too, not only testers (Prefs.simpleRes hides the resolution rows alone)
        code = lambda s: re.sub(r'//.*', '', s)
        rows = self.gs.split('renderRows(a, g, prof, picture, again);')[1].split('v -> display(a, g, again)')[0]
        self.assertIn('Recommend.UPSCALER', rows)
        self.assertNotRegex(code(rows), r'\bsimple\b', 'Game settings: the Upscaler rows hang on simpleRes again')
        sp = (SRC / 'SidePanel.java').read_text(encoding='utf-8')
        for call in ('GameUpscaler.rows(act, game(), box, this::restyle);', 'GameUpscaler.screenRows(act, game(), box, gameScaler);'):
            self.assertIn(call, sp)
            gate = code(sp.split(call)[0].rstrip().rsplit('\n', 1)[1])
            self.assertNotRegex(gate, r'\bsimple|simpleRes', f'the in-game panel: {call} hangs on simpleRes again')

    def test_option_descriptions_for_players(self):   # game.tsv option rows: plain sentences for the player, no developer wording
        rows = [l.split('\t') for p in sorted((REPO / 'dm/games').glob('*/game.tsv')) for l in p.read_text(encoding='utf-8').splitlines() if l.startswith('option\t')]
        self.assertGreater(len(rows), 2)
        for r in rows:
            d = r[3]
            self.assertGreater(len(d), 40, r[2]); self.assertLess(len(d), 260, r[2])
            for word in ('guest memory', 'allocation', 'update step', 'capped at', ';', '|'): self.assertNotIn(word, d, f'{r[2]}: {word}')


def setUpModule():
    javatext.install()   # the launcher text is in strings.xml: this module reads the Java source with its English


def tearDownModule():
    javatext.uninstall()


if __name__ == '__main__':
    unittest.main()
