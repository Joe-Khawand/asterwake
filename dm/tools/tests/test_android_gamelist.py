"""Home's list and the pack build check of the Android launcher on the JVM: javac compiles BuildCheck, GameList, Frontend, Nup, Zstd, Pack, Profile and ShaderLibs
with a stub BuildConfig and android/app/src/jvmtest's GameListJvmTest (its header). One card per game: the same file by any spelling or link, the same title and
build (a folder and its .nup), an older list's duplicates collapsed to the ready / last played entry. The build check: a pack fits a folder and the .nup made from it,
another build names every module whose build ID differs, a missing update, an unsupported build and a damaged .nup are told apart from it.
The three dump layouts (DumpLayout) and the RomFS check (RomfsCheck, game.tsv romfs_check) on folders and .nup files.
With NX_TEST_DKB_NUP set to a real Donkey Kong Bananza .nup (update 458752), or NX_TEST_DKB_DIR to its folder dump, the checks also run on it (read only); skipped otherwise. Skipped without a JDK."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
WORDS = REPO / 'android/app/src/main/java/dev/nxnative/android/Words.java'   # the pure classes' text (Words), compiled with them
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/GameListJvmTest.java'
FIX_TID = '0100000000AB0000'
FIX2 = '0100000000AC0000'   # a game whose supported build is its base, display version 1.8.0 (as Mario Kart World)
FIX3 = '0100000000AD0000'   # a game with a romfs_check row, as Donkey Kong Bananza's
CHECK = 'System/RegionLangMask.txt|4|main'   # build.gradle romfsChecksOf of dm/games/040074A01BF12000's romfs_check row
FIX4 = '0100000000AE0000'   # a game with a key:<name> romfs_check row, as Fire Emblem Fortune's Weave's
KEYCHECK = 'Fs.bin.zst|key:ReleaseName|002'   # dm/games/04007EF01F8AE000's row
DKB = ('040074A01BF12000', '458752', 'main=e25c90c1c136638885659fd55bf8a03b', 'sdk=18265daea2105b31f25346adfbbd09b5')

GENERAL = re.findall(r'"([0-9A-F]{16})"', re.search(r'List<String> GENERAL = List\.of\((.*?)\);', (SRC / 'Profile.java').read_text(), re.S)[1])   # games that start without their profile


def nso_id(seed):
    return bytes((seed * 31 + i) & 0xff for i in range(16)).hex()


STUB = '''package dev.nxnative.android;
public final class BuildConfig {
    public static final String NX_FPS_PLANS = "", NX_PACK_ENGINE = "real";
    public static final String NX_PROFILES = "%s\\tFixture\\t0\\tunknown\\t65536 main=%s sdk=%s\\n%s\\tDonkey Kong Bananza\\t0\\tunknown\\t%s %s %s\\t\\t\\t\\t\\t\\t%s"
            + "\\n%s\\tFixture Two\\t0\\tunknown\\t0 @1.8.0 main=%s sdk=%s"
            + "\\n%s\\tFixture Three\\t0\\tunknown\\t65536 main=%s sdk=%s\\t\\t\\t\\t\\t\\t%s"
            + "\\n0400000000CA0001\\tFixture Edition\\t0\\tunknown\\t0"
            + "\\n0100000000AF0000\\tTwo builds\\t0\\tunknown\\t0 main=%s sdk=%s;65536 main=%s sdk=%s"
            + "%s"
            + "\\n%s\\tFixture Four\\t0\\tunknown\\t131072 main=%s sdk=%s\\t\\t\\t\\t\\t\\t%s";
    public static final String NX_DMSH_VK_CHAIN = "c0ffee000001", NX_DMSH_VK_ABI = "abc123abc123", NX_DMSH_VK_ABI_COMPAT = "0dd1230dd123";
    public static final String NX_DMSH_VK_ABI_SAME = "";
}
''' % (FIX_TID, nso_id(2), nso_id(3), *DKB, CHECK, FIX2, nso_id(11), nso_id(3), FIX3, nso_id(2), nso_id(3), CHECK, nso_id(2), nso_id(3), nso_id(2), nso_id(4), ''.join(f'\\n{g}\\tGeneral\\t0\\tunknown\\t0' for g in GENERAL), FIX4, nso_id(2), nso_id(3), KEYCHECK)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class GameListJvm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='gamelist_'))
        (cls.tmp / 'stub').mkdir()
        (cls.tmp / 'stub/BuildConfig.java').write_text(STUB)
        (cls.tmp / 'stub/StatFs.java').write_text('package android.os; public class StatFs { public static long free = 1L << 40; public StatFs(String p) {} public long getAvailableBytes() { return free; } }')
        srcs = [REPO / 'android/app/src/ondevice/java/dev/nxnative/android/DumpCheck.java', cls.tmp / 'stub/StatFs.java'] + [SRC / f'{n}.java' for n in ('BuildCheck', 'PartText', 'DumpLayout', 'RomfsCheck', 'GameList', 'Frontend', 'Nup', 'Nsp', 'Pace', 'NspCrypto', 'Nacp', 'Zstd', 'Pack', 'Profile', 'VersionExtras', 'ShaderLibs', 'Streams')]
        r = subprocess.run(['javac', '-Xlint:all,-try', '-Werror', '-d', str(cls.tmp / 'classes'), str(WORDS), *map(str, srcs), str(TEST), str(cls.tmp / 'stub/BuildConfig.java')],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def java(self, *args):
        return subprocess.run(['java', '-cp', str(self.tmp / 'classes'), 'dev.nxnative.android.GameListJvmTest', *map(str, args)], capture_output=True, text=True)

    def test_general_games_are_in_the_app(self):
        games = re.search(r'^nxGames=(.*)$', (REPO / 'android/app/gradle.properties').read_text(), re.M)[1].split(',')
        self.assertTrue(GENERAL and set(GENERAL) <= set(games), GENERAL)

    def test_prepare_update(self):
        """A supported update next to the old build. Run the actual Prepare choice and pack step's final check, with current tools and shaders."""
        java = REPO / 'android/app/src/ondevice/java/dev/nxnative/android'
        panel = (java / 'Ondevice.java').read_text()
        service = (java / 'PackService.java').read_text()
        choose = panel[panel.index('f.build = PackCheck.blocking'):panel.index('if (f.build == null) f.code =')]
        need = panel[panel.index('boolean code = f.build'):panel.index('if (need == ShaderState.Need.NOTHING)')]
        finish = service[service.index('if (generated && s.equals("pack"))'):service.index('long t = j.stepTotal(i);', service.index('if (generated && s.equals("pack"))'))]
        probe = self.tmp / 'Update.java'
        probe.write_text('''package dev.nxnative.android;
import java.io.*;
import static dev.nxnative.android.GameListJvmTest.*;
class Update {
    static class PackCheck { static String blocking(Object a, Pack p, File d) { return BuildCheck.build(p, d).message; } }
    static class Prefs { static String layerEnv(Object a, String t) { return ""; } }
    final String tid = "0100000000AF0000";
    DumpCheck.Result r; String build; Boolean code = true; File pack;
    String titleId() { return tid; } boolean codeOnly() { return false; } int program() { return 0; } long version() { return r.version; }
    void checkPack(String version, int sdk, boolean change) throws Exception {
        Update f = this, a = this; boolean again = false, repair = false, card = false;
        File pd = pack;
        Pack p = pack(pd, tid, version, "main=" + id(2), "sdk=" + id(sdk));
        for (String m : p.modules) write(new File(pd, m + ".android.key"), "key");
        write(new File(pd, "shaders/v-c0ffee000001/dmsh_vk.lib"), library(tid, 3));
        String lp = Pack.libraryProblem(pd, tid), env = "";
        check(lp == null && p.unfinishedModule() == null && BuildCheck.build(p, r.dump).ok(), "old and new both play");
        check(BuildCheck.played(p, r.dump) == (change ? 0 : 65536), "version actually played");
        ''' + choose + need + '''
        String error = finish();
        check(need == (change ? ShaderState.Need.CODE_ONLY : ShaderState.Need.NOTHING) && change == (error != null),
              "sdk " + sdk + ", selected " + r.version + ", played " + BuildCheck.played(p, r.dump) + ", Prepare " + need + ", publication error " + error);
    }
    String finish() throws IOException {
        Update j = this; File dump = r.dump; boolean generated = false; String s = "pack";
        ''' + finish + '''
        return null;
    }
    void run(File root) throws Exception {
        File d = new File(root, "dump"); pack = new File(root, "pack");
        GameListJvmTest.version(new File(d, "base"), tid, 2, true);
        GameListJvmTest.version(new File(d, "updates/65536"), tid, 2, true);
        write(new File(d, "updates/65536/exefs/sdk"), nso(4, 4096));
        r = DumpCheck.check(d, true);
        check(r.ok() && r.buildKey == null && r.version == 65536, "selected supported update " + r.error);
        checkPack("65536", 4, false);
        checkPack("0", 4, false);   // same code under a different version number
        checkPack("0", 3, true);    // old code still present and playable
        checkPack("65536", 3, true);   // a matching number alone is not enough
    }
    public static void main(String[] args) throws Exception { new Update().run(new File(args[0])); }
}
''')
        classes = self.tmp / 'classes'
        subprocess.run(['javac', '-cp', classes, '-d', classes, SRC / 'ShaderState.java', probe], check=True)
        subprocess.run(['java', '-cp', classes, 'dev.nxnative.android.Update', self.tmp / 'update'], check=True)

    def programs(self, case):
        """Run the service's list and the current card's branch on generated program packs. Supply the verdicts, job storage and Android calls."""
        java = REPO / 'android/app/src/ondevice/java/dev/nxnative/android'
        service, panel, job = [(java / name).read_text() for name in ('PackService.java', 'Ondevice.java', 'Job.java')]
        home = (SRC / 'MainActivity.java').read_text()
        programs = service[service.index('private List<String> otherPrograms('):service.index('private void finished(Thread')]
        refresh = panel[panel.index('\n    }', panel.index('static boolean unreadOld(')) + 6:panel.index('private static final java.util.Set<String> lining')]
        checks = home[home.index('static int checks;'):home.index("/** The card's state, checked")]
        end = home.index('}, "nx-pack-check").start();')
        finish = home[home.rindex('runOnUiThread(', 0, end):end]
        verdict = home[home.index('Boolean ok = null;', home.index('private void check(Game card')):home.index('boolean asks = problem != null')]
        card = home[home.index('if (!Boolean.FALSE.equals(code))'):home.index("// The app's own pack whose code")]
        adopt = job[job.index('static Job adopt('):job.index('\n    }', job.index('static Job adopt(')) + 6]
        probe = self.tmp / 'ProgramsCheck.java'
        probe.write_text(r'''package dev.nxnative.android;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import static dev.nxnative.android.GameListJvmTest.*;
class Context {
    static File dump;
    File getCacheDir() { return dump; } File getNoBackupFilesDir() { return dump; }
}
class ProgramsCheck extends Context {
    static String app = "0100000000CB0000";
    static Map<String, Job> saved = new HashMap<>();
    static List<Integer> starts = new ArrayList<>();
    static List<Runnable> work = new ArrayList<>();
    static boolean playing, dismissed, waiting, visible = true;
    static class Log { static void w(String tag, String s) { throw new AssertionError(s); } }
    static class JSONException extends Exception {}
    static class Job {
        static String[] STEPS = {"identify", "rewrite", "split", "shaders", "pack"};
        Map<String,Object> o = new HashMap<>();
        Set<String> done = new HashSet<>();
        DumpCheck.Result r; File file, pack;
        static File fileOf(File w) { return new File(w, "ondevice/job.json"); }
        static Job create(DumpCheck.Result r, File dir) throws JSONException {
            Job j = new Job(); j.r = r; j.pack = dir; j.file = fileOf(r.work); return j;
        }
        String titleId() { return r == null ? app : r.titleId; } File dump() { return dump; }
        int program() { return r == null ? 0 : r.program; } long version() { return r.version; }
        File pack() { return pack; } boolean apkChanged() { return false; }
        String state() { return (String)o.getOrDefault("state", "pending"); }
        static Job read(File f) throws IOException {
            Job j = saved.get(f.getPath()); j.o.put("state", Files.readString(f.toPath())); return j;
        }
        static boolean unfinished(File f) { return f.isFile() && !"done".equals(saved.get(f.getPath()).state()); }
        boolean stopped() { return List.of("failed", "paused").contains(state()); }
        boolean keepsShaders() { return o.containsKey("shader_cache"); }
        boolean gpuComplete() { return true; } String oldBuilt() { return null; } void oldBuilt(String s) {}
        void automatic(boolean b) { o.put("automatic", b); }
        void codeOnly(boolean b) { o.put("code_only", b); }
        void stepState(String s, String v) { if ("done".equals(v)) done.add(s); }
        void save() throws IOException { write(file, state()); saved.put(file.getPath(), this); }
        ''' + adopt + '''
    }
    static class AppStorage {
        static File pack(Context c, File d, String id) { return new File(d, id); }
        static File root(Context c) { return dump; }
    }
    static class Programs {
        static File pack(Context c, File d, String id) { File f = new File(d, id); return f.isDirectory() ? f : null; }
    }
    static class Edition { ''' + next(s for s in (SRC / 'Edition.java').read_text().splitlines() if 'static boolean isEdition(' in s) + ''' }
    static class FrontendLaunch {
        static Pack playable(Context c, File d, String id, File dir) throws IOException {
            Pack p = Pack.read(dir);
            check(p.romfs(d) != null && BuildCheck.build(p, d).ok(), "program pack does not fit " + id);
            return p;
        }
    }
    static class PackCheck {
        static Boolean code(Context c, Pack p, File d) { return p.program == 4 ? null : p.program != 1 && p.program != 6; }
    }
    static class Prefs { static boolean shaderUpdateDismissed(Context c, String id, String chain) { return dismissed; } }
    static class PackService extends Context {
        static Job readJob(String path) throws IOException { return Job.read(new File(path)); }
        static void stepLog(Job j, String s) {}
        static List<String> queue(Context c) { return waiting ? List.of("", "paused") : List.of(""); }
        ''' + programs.replace('org.json.', '') + '''
    }
    static class Game {
        String titleId = app, gameDir = dump.getPath(), packDir = new File(dump, app).getPath();
        boolean onDemand, playable, legacy;
    }
    static class MainActivity extends Context {
        ''' + checks + '''
        boolean homeForeground() { return visible; }
        void runOnUiThread(Runnable r) { r.run(); }
        void open() { checks++; card(); finish(); }
        void finish() { ''' + finish + ''' }
        void card() {
            Game g = new Game(), problem = null; File update = null; Job paused = null;
            boolean inside = false, plays = true;
            ''' + verdict + '''
            ''' + card + '''
        }
    }
    static class Ondevice {
        static MainActivity a = new MainActivity();
        static Ondevice panel = new Ondevice();
        static Set<String> autoTried = new HashSet<>();
        static java.util.concurrent.Executor UPDATE_CHECKS = work::add;
        void startService(Job j, boolean automatic) { check(automatic, "manual start"); starts.add(j.program()); }
        static boolean gameRunning(Context c) { return playing; }
        static boolean ownPack(File d, File p, String id) throws IOException { return Pack.read(p).madeByApp(); }
        static boolean unreadOld(Context c, File d, File p, String id) { return Profile.program(id) == 3; }
        static boolean pairsOld(Context c, File d, File p, String id) { return Profile.program(id) == 2 || Profile.program(id) == 4; }
        ''' + refresh.replace('org.json.', '').replace('android.util.Log', 'Log') + r'''
    }
    static void home() {
        Ondevice.a.open();
        while (!work.isEmpty()) work.remove(0).run();
    }
    public static void main(String[] args) throws Exception {
        dump = new File(args[0], "dump"); Profile.registry = new File(args[0], "registry");
        version(new File(dump, "base"), app, 1, true);
        pack(new File(dump, app), app, "0", "main=" + id(1), "sdk=" + id(3));
        // Old code, old pairs, unread files, unknown code, current, external pack, missing Edition, missing game.
        for (int n = 1; n <= 8; n++) {
            String id = (n == 7 || args[1].equals("edition") && n == 1 ? "04" : "01") + "00000000CB000" + n;
            File dir = new File(dump, "base/program/" + n);
            version(dir, id, n, true);
            byte[] meta = npdm(id); meta[12] = 1; write(new File(dir, "exefs/main.npdm"), meta);
            if (n >= 7) continue;
            DumpCheck.Result r = DumpCheck.check(dump, true, false, n);
            check(r.ok(), r.error);
            File pd = new File(dump, id);
            pack(pd, id, "0", "main=" + id(n), "sdk=" + id(3));
            Files.writeString(new File(pd, "pack.tsv").toPath(), "program\t" + n + "\napplication\t" + app
                    + "\nsource_build\tmain=" + id(n) + "\nsource_build\tsdk=" + id(3) + (n == 6 ? "\n" : "\nmade_by\tapp old\n"), StandardOpenOption.APPEND);
            write(new File(pd, "shaders/v-" + BuildConfig.NX_DMSH_VK_CHAIN + "/dmsh_vk.lib"), "keep");
            Job j = Job.create(r, pd); j.o.put("state", "done"); j.save();
        }
        if (args[1].equals("guards")) {
            playing = true; home(); playing = false; Ondevice.autoTried.clear();
            waiting = true; home(); waiting = false; Ondevice.autoTried.clear();
            dismissed = true; home(); dismissed = false; Ondevice.autoTried.clear();
            android.os.StatFs.free = 0; home(); android.os.StatFs.free = 1L << 40; Ondevice.autoTried.clear();
            Ondevice.a.open(); visible = false; home(); visible = true;
            check(starts.isEmpty() && saved.values().stream().allMatch(j -> j.state().equals("done")), "changed a job without starting " + starts);
            Ondevice.autoTried.clear();
            for (Job j : saved.values()) if (j.program() <= 3) { j.o.put("state", "paused"); j.save(); }
            home();
            check(starts.isEmpty(), "resumed a paused update " + starts);
            return;
        }
        if (args[1].equals("home") || args[1].equals("failure")) {
            MainActivity.checks = 1;
            Ondevice.a.open();
            check(starts.isEmpty() && work.isEmpty(), "started before cards finished");
            Ondevice.a.finish();
            home();
            check(starts.equals(List.of(1, 2, 3)), "current main, Home started " + starts);
            if (args[1].equals("failure")) {
                for (Job j : saved.values()) if (starts.contains(j.program())) { j.o.put("state", "failed"); j.save(); }
                starts.clear(); Ondevice.a.open(); check(work.isEmpty() && starts.isEmpty(), "retried on refresh " + starts);
                for (Job j : saved.values()) j.o.clear();   // only the state on disk survives
                Ondevice.autoTried.clear(); home(); check(starts.isEmpty(), "retried after restart " + starts);
            }
            return;
        }
        for (String path : new PackService().otherPrograms(new Job())) {
            Job j = saved.get(path); int n = j.program(); starts.add(n);
            if (n == 8) continue;
            check(Boolean.TRUE.equals(j.o.get("automatic")) && j.pack().getPath().equals(j.o.get("adopted")), "whole job " + n);
            check(j.done.equals(n == 1 ? Set.of("identify", "split", "shaders") : n == 2 ? Set.of("identify", "rewrite", "shaders")
                    : Set.of("identify", "rewrite")), "steps kept for " + n + ": " + j.done);
        }
        check(starts.equals(List.of(1, 2, 3, 8)), "after main, service queued " + starts);
    }
}
''')
        classes = self.tmp / 'classes'
        subprocess.run(['javac', '-cp', classes, '-d', classes, probe], check=True)
        subprocess.run(['java', '-cp', classes, 'dev.nxnative.android.ProgramsCheck', self.tmp / case, case], check=True)

    def test_playable_programs_after_prepare(self): self.programs('service')

    def test_programs_on_home_with_current_main(self): self.programs('home')

    def test_failed_program_on_reopening_home(self): self.programs('failure')

    def test_only_prepared_edition_is_updated(self): self.programs('edition')

    def test_program_update_guards(self): self.programs('guards')

    def test_edition_saves(self):
        """A program card and its base share Play's folder, including the picked save, every user and the device."""
        def part(name, start, end):
            s = (SRC / (name + '.java')).read_text()
            i = s.index(start)
            return s[i:s.index(end, i)]

        code = r'''
package dev.nxnative.android;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import static dev.nxnative.android.GameListJvmTest.*;
class EditionSave {
    static final String APP = "010015100B514000", EDITION = "040015100B514001";
    static final String OTHER = "2".repeat(32), REMOVED = "3".repeat(32);
    static final File root = new File("app").getAbsoluteFile(), game = new File("dump").getAbsoluteFile();
    static final Map<String,String> prefs = new HashMap<>();
    static class Context {}
    static class MainActivity extends Context {
        boolean needAccess() { return false; }
        void error(String s) {}
    }
    static class Tx { static String s(int key, Object... args) { return ""; } }
    static class R { static class string {
        static int err_cannot_be_read, game_not_restored, err_save_still_working, err_game_running_holds_save;
    } }
    static class Game {
        String titleId, gameDir = game.getPath(), packDir, name = "Edition";
        Game(String id, File pack) { titleId = id; packDir = pack.getPath(); }
        ''' + part('Game', 'private String saveId;', '/** True when the card') + '''
        static List<Game> cards;
        static List<Game> load(Context c) { return cards; }
    }
    static class AppStorage {
        static File root(Context c) { return root; }
        static File save(Context c, String id) { return new File(root, "saves/" + id); }
        static File firstSave(Context c, String id) { return new File(root, "private/" + id); }
    }
    static class Prefs {
        static String folder(Context c, String key) { return prefs.get(key); }
        static String migratedFrom(Context c, String id) { return prefs.get("migrated_" + id); }
        static boolean saveInitialized(Context c, String id) { return migratedFrom(c, id) != null; }
        static File oldSaveDefault(File dir, String id) { return new File(dir.getParent(), "old/" + id); }
        static File backupsDir(File dir, String id) { return new File(dir.getParent(), "save-backups/" + id); }
    }
    static class Environment { static boolean isExternalStorageManager() { return true; } }
    static class Users {
        static final String FIRST = "1".repeat(32);
        static String uid = FIRST;
        static String defaultUid(Context c) { return uid; }
        static class User { String uid; User(String id) { uid = id; } }
        static List<User> list(Context c) { return List.of(new User(FIRST), new User(OTHER)); }
        ''' + part('Users', 'static java.io.File saveDir(', '/** The host\'s lines') + '''
    }
    static class Folders {
        ''' + part('Folders', 'static File save(Context', '/** The default save folder') + '''
        ''' + part('Folders', 'private static boolean isEmpty(', '\n}') + '''
    }
    static class SaveUi {
        static boolean busy(String id) { return false; }
        ''' + part('SaveUi', 'static File backups(', '/** Whether Back up saves') + '''
        ''' + part('SaveUi', 'private static boolean ready(', '/** Runs work') + '''
    }
    static class SaveZip {
        ''' + part('SaveZip', 'static File appBackups(', '/** The zip\'s file name') + '''
    }
    ''' + part('UpdateBackupUi', 'static List<UpdateBackup.Item> items(', 'private static String label(') + '''
    static String play(Pack pack, String id) throws IOException {
        ''' + part('GameActivity', 'String saveId = ', '\n') + '''
        return saveId;
    }
    static String slot(File dir) throws IOException { return Files.readString(new File(dir, "slot").toPath()); }
    public static void main(String[] args) throws Exception {
        MainActivity c = new MainActivity();
        version(new File(game, "base/program/0"), APP, 16, true);
        version(new File(game, "updates/65536/program/1"), EDITION, 17, true);
        File packDir = new File("edition-pack");
        pack(packDir, EDITION, "65536", "main=" + id(17));
        Files.writeString(new File(packDir, "pack.tsv").toPath(), "program\\t1\\napplication\\t" + APP + "\\n", StandardOpenOption.APPEND);
        Game card = new Game(EDITION, packDir), base = new Game(APP, new File("base-pack"));
        File save = AppStorage.save(c, play(Pack.read(packDir), EDITION));
        File earlier = Prefs.oldSaveDefault(game, APP);
        write(new File(Users.saveDir(earlier, OTHER), "slot"), "earlier");
        assert Folders.save(c, card).equals(earlier);
        prefs.put("migrated_" + APP, earlier.getPath());
        assert Folders.save(c, card).equals(save);
        write(new File(save, "slot"), "first");
        write(new File(SaveStore.device(save), "slot"), "shared");
        for (String uid : List.of(OTHER, REMOVED)) write(new File(Users.saveDir(save, uid), "slot"), uid);
        File stale = new File("old-pick").getAbsoluteFile();
        write(new File(stale, "slot"), "unrelated");
        prefs.put("save_" + EDITION, stale.getPath());
        assert save.equals(Folders.save(c, card)) : "Play uses " + save + ", card uses " + Folders.save(c, card);
        File copy = new File("copy").getAbsoluteFile();
        Files.createDirectory(copy.toPath());
        Folders.copyTree(Folders.save(c, card), copy);
        prefs.put("save_" + APP, copy.getPath());
        assert Folders.save(c, card).equals(copy) && Folders.save(c, base).equals(copy);
        assert SaveUi.backups(card).equals(SaveUi.backups(base)) && SaveUi.backups(card).getName().equals(APP);
        assert SaveUi.appBackups(c, card).equals(SaveUi.appBackups(c, base));
        SaveStore.backup(stale, Prefs.backupsDir(game, EDITION), "earlier");
        SaveStore.backup(stale, SaveZip.appBackups(root, EDITION), "local");
        assert SaveUi.copies(c, card).size() == 2 && SaveUi.copies(c, base).isEmpty();
        assert SaveUi.copies(c, card).stream().allMatch(b -> b.source.equals(stale.getPath()));
        Game.cards = List.of(card, base);
        List<UpdateBackup.Item> all = items(c);
        assert all.size() == 2 && all.stream().allMatch(it -> it.lock.equals(copy) && it.titleId.equals(APP));
        SaveStore.Target expected = Folders.userSave(c, card);
        try (SaveStore.Lock lock = SaveStore.lock(copy)) {
            assert UpdateBackup.inUse(all) && !SaveUi.ready(c, card, "restore", expected);
        }
        assert SaveUi.ready(c, card, "restore", expected);
        Users.uid = OTHER;
        assert !SaveUi.ready(c, card, "restore", expected) : "player changed during confirmation";
        Users.uid = Users.FIRST;
        List<UpdateBackup.Result> results = UpdateBackup.run(all, root, "update", null, null);
        assert results.size() == 3 && results.stream().allMatch(r -> r.outcome == UpdateBackup.Outcome.BACKED_UP);
        assert SaveUi.copies(c, card).size() == 5 && SaveUi.copies(c, base).size() == 3;
        assert slot(new File(results.get(0).detail, "device")).equals("shared");
        for (UpdateBackup.Result r : results) {
            assert slot(new File(r.detail, "main")).equals(slot(r.item.save));
            Users.uid = r.item.user.isEmpty() ? Users.FIRST : r.item.user.equals("22222222") ? OTHER : REMOVED;
            SaveStore.Target target = Folders.userSave(c, card);
            assert target.base.equals(copy) && target.main.equals(r.item.save);
            SaveStore.Backup b = SaveStore.backup(target, r.item.backups, "manual");
            assert slot(new File(b.dir, "device")).equals("shared");
            write(new File(target.main, "slot"), "changed");
            write(new File(SaveStore.device(copy), "slot"), "changed");
            SaveStore.restore(b.dir, target, r.item.backups, "undo");
            assert slot(target.main).equals(slot(Users.saveDir(save, Users.uid))) && slot(SaveStore.device(copy)).equals("shared");
        }
        File manifest = new File(packDir, "pack.tsv");
        String rows = Files.readString(manifest.toPath());
        Files.move(manifest.toPath(), new File(packDir, "backup.tsv").toPath());
        assert Folders.save(c, new Game(EDITION, packDir)).equals(copy) : "missing pack";
        for (String bad : List.of(rows.replace(EDITION, "040015100B514002"), rows.replace(APP, "010015100B515000"),
                rows.replace("program\\t1", "program\\t2"))) {
            write(manifest, bad);
            try { play(Pack.read(packDir), EDITION); throw new AssertionError("wrong pack accepted"); }
            catch (IOException rejected) {}
            assert Folders.save(c, new Game(EDITION, packDir)).equals(copy) : "replaced pack";
        }
        Game missing = new Game(EDITION, packDir);
        missing.gameDir = "offline";
        assert Folders.save(c, missing) == null && Folders.userSave(c, missing).main == null;
        Game.cards = List.of(missing, base);
        List<UpdateBackup.Item> mixed = items(c);
        assert !UpdateBackup.inUse(mixed) && UpdateBackup.blocked(mixed, root).isEmpty();
        List<UpdateBackup.Result> attempted = UpdateBackup.run(mixed, root, "mixed", null, null);
        assert attempted.size() == 4 && UpdateBackup.with(attempted, UpdateBackup.Outcome.FAILED).size() == 1;
        assert UpdateBackup.with(attempted, UpdateBackup.Outcome.FAILED).get(0).item.titleId.equals(EDITION);
        write(manifest, rows);
        assert Folders.save(c, missing).equals(copy) : "pack back";
        Pack single = pack(packDir, EDITION, "65536", "main=" + id(17));
        assert play(single, EDITION).equals(EDITION);
        assert Folders.save(c, card) == null : "pack changed while dialog open";
        assert !SaveUi.ready(c, card, "restore", expected);
        Game standalone = new Game(EDITION, packDir);
        standalone.gameDir = "standalone";
        version(new File(standalone.gameDir, "base"), EDITION, 17, true);
        assert Folders.save(c, standalone).equals(stale);
        Files.delete(manifest.toPath());
        assert Folders.save(c, standalone).equals(stale) : "standalone without pack";
        assert Folders.save(c, card).equals(copy) : "program card without pack";
        assert slot(stale).equals("unrelated") && slot(save).equals("first");
    }
}
'''
        run = self.tmp / 'save'
        run.mkdir()
        src = run / 'EditionSave.java'
        src.write_text(code)
        classes = str(self.tmp / 'classes')
        files = [SRC / f'{name}.java' for name in ('SaveStore', 'SaveMigrate', 'UpdateBackup', 'CopyPlan')]
        subprocess.run(['javac', '-cp', classes, '-d', classes, *files, src], check=True)
        r = subprocess.run(['java', '-ea', '-cp', classes, 'dev.nxnative.android.EditionSave'], cwd=run, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_list_and_build_check(self):
        run = self.tmp / 'run'
        run.mkdir()
        r = self.java(REPO, run, sys.executable)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
        self.assertRegex(r.stdout, r'^ok \d+')

    @unittest.skipUnless(os.environ.get('NX_TEST_DKB_NUP') and Path(os.environ.get('NX_TEST_DKB_NUP', '')).is_file(), 'NX_TEST_DKB_NUP: no real .nup')
    def test_real_dkb_nup(self):
        run = self.tmp / 'real'
        run.mkdir()
        r = self.java('real', os.environ['NX_TEST_DKB_NUP'], run, *DKB)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('real ok key=040074A01BF12000:458752:e25c90c1c136638885659fd55bf8a03b', r.stdout)

    @unittest.skipUnless(os.environ.get('NX_TEST_DKB_DIR') and Path(os.environ.get('NX_TEST_DKB_DIR', ''), 'updates/458752').is_dir(), 'NX_TEST_DKB_DIR: no real folder dump')
    def test_real_dkb_folder(self):
        """The real folder dump (base/, updates/458752/): the pack check and the RomFS check (its patched update RomFS's RegionLangMask.txt) pass, read only"""
        run = self.tmp / 'realdir'
        run.mkdir()
        r = self.java('real', os.environ['NX_TEST_DKB_DIR'], run, *DKB)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('real ok key=040074A01BF12000:458752:e25c90c1c136638885659fd55bf8a03b', r.stdout)


class DumpLayouts(unittest.TestCase):
    """scripts/pack_dump.py's side of the three layouts (what pack_android.py packs from, as the launcher's DumpLayout reads them): the base alone, an update alone that
    carries the whole game, both; a version's exefs and romfs its own, else the base's. Each as a folder and as a .nup of it (nup_pack.py --raw)"""

    def test_layouts(self):
        sys.path[:0] = [str(REPO / 'dm/tools'), str(REPO / 'scripts')]
        import pack_dump
        tid = int(FIX2, 16)
        npdm = bytearray(0x100); npdm[:4] = b'META'; npdm[0x70] = 0x80; npdm[0x74] = 0x20; npdm[0x80:0x84] = b'ACI0'; npdm[0x90:0x98] = tid.to_bytes(8, 'little')

        def version(d, code=True, rom=True):
            if code:
                (d / 'exefs').mkdir(parents=True); (d / 'exefs/main').write_bytes(b'NSO0' + bytes(0x200)); (d / 'exefs/main.npdm').write_bytes(bytes(npdm))
            if rom: (d / 'romfs').mkdir(parents=True); (d / 'romfs/a.txt').write_text(d.name)

        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            cases = {'base-only': [('base', True, True)], 'update-only': [('updates/65537', True, True)], 'both': [('base', True, True), ('updates/65537', True, True)],
                     'code-in-update': [('base', True, True), ('updates/65537', True, False)]}
            for name, parts in cases.items():
                folder = t / name
                for sub, code, rom in parts: version(folder / sub, code, rom)
                r = subprocess.run([sys.executable, '-I', str(REPO / 'dm/tools/nup_pack.py'), str(folder), str(t / f'{name}.nup'), '--raw'], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                for d in (folder, t / f'{name}.nup'):
                    with self.subTest(d.name):
                        if d.is_dir(): self.assertTrue(pack_dump.is_dump(d))
                        app, vers, dlc = pack_dump.scan(d)
                        self.assertEqual(app, tid)
                        ver = max(vers, default=0)
                        self.assertEqual(ver, 0 if name == 'base-only' else 65537)
                        exe, rom = pack_dump.version_part(d, vers, ver, 'exefs'), pack_dump.version_part(d, vers, ver, 'romfs')
                        self.assertTrue((exe / 'main.npdm').is_file() and rom.is_dir(), (exe, rom))
                        own = 'base' if name == 'base-only' else 'update/65537' if d.suffix == '.nup' else 'updates/65537'
                        base = 'base'
                        self.assertTrue(str(exe).endswith(f'{own}/exefs'), exe)
                        self.assertTrue(str(rom).endswith(f'{base if name == "code-in-update" else own}/romfs'), rom)



class ProfileRows(unittest.TestCase):
    """The profiles' romfs_check rows, as build.gradle romfsChecksOf gives them; with NX_TEST_MKW_ROMFS set to a Mario Kart World 1.8.0 RomFS folder, its file holds
    the profile's main build ID on that line (read only; skipped otherwise)"""
    def rows(self, game):
        return ['|'.join(c.strip() for c in l.split('\t')[1:4]) for l in (REPO / f'dm/games/{game}/game.tsv').read_text().splitlines() if l.startswith('romfs_check\t')]

    def test_rows(self):
        self.assertEqual(self.rows('040074A01BF12000'), [CHECK])
        self.assertEqual(self.rows('0400C3F00006E000'), [CHECK])
        self.assertEqual(self.rows('04007EF01F8AE000'), [KEYCHECK])   # GameListJvmTest romfsKeyChecks reads this form

    @unittest.skipUnless(os.environ.get('NX_TEST_MKW_ROMFS'), 'NX_TEST_MKW_ROMFS not set')
    def test_mkw_dump(self):
        lines = (Path(os.environ['NX_TEST_MKW_ROMFS']) / 'System/RegionLangMask.txt').read_text().splitlines()
        main = next(c.split('=')[1] for l in (REPO / 'dm/games/0400C3F00006E000/game.tsv').read_text().splitlines() if l.startswith('build\t') for c in l.split('\t') if c.startswith('main='))
        self.assertEqual(lines[3].strip().lower(), main.lower())

if __name__ == '__main__':
    unittest.main()
