"""The launcher's Settings > Storage (StorageScan.java with android/app/src/jvmtest's StorageScanJvmTest; StorageUi shows it on the phone): the save guard, what the
scan lists and keeps, Remove game data, and a deletion that leaves every save as it was. Also checks that the file names StorageScan repeats still match the classes
that write them. The JVM part is skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
WORDS = REPO / 'android/app/src/main/java/dev/nxnative/android/Words.java'   # the pure classes' text (Words), compiled with them
SRC = REPO / 'android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/StorageScanJvmTest.java'


class StorageNames(unittest.TestCase):
    def test_names_match(self):
        scan = (SRC / 'StorageScan.java').read_text()

        def const(text, name):
            m = re.search(r'\b' + name + r'\s*=\s*"([^"]*)"', text)
            self.assertIsNotNone(m, name)
            return m.group(1)
        pz, dz, lp = (SRC / 'PackZip.java').read_text(), (SRC / 'DriverZip.java').read_text(), (SRC / 'LogProvider.java').read_text()
        self.assertEqual(const(scan, 'PACK_PARTIAL'), const(pz, 'PARTIAL'))
        self.assertEqual(const(scan, 'PACK_REPLACED'), const(pz, 'REPLACED'))
        self.assertEqual(const(scan, 'DRIVER_INSTALLING'), const(dz, 'INSTALLING'))
        self.assertEqual(const(scan, 'DRIVER_REPLACED'), const(dz, 'REPLACED'))
        self.assertEqual(const(scan, 'DIGEST'), const(lp, 'DIGEST'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class StorageScanJvm(unittest.TestCase):
    def test_remove_copy(self):
        # Exercise Delete the copy after the card has left the list.
        copy = (SRC / 'GameCopy.java').read_text()
        usable = copy[copy.index('    private static File usable('):copy.index('    private static int boots(')]
        code = usable + copy[copy.index('    static boolean deleteCopy('):].replace('android.content.Context', 'Context')
        stub = '''package dev.nxnative.android;
import java.io.File;
import java.nio.file.Files;
import java.util.List;
class RemoveCopy {
    static File root;
    static StorageScan.Roots paths;
    static class Context {}
    static class AppStorage { static File root(Context c) { return root; } }
    static class Game { static List<Game> load(Context c) { return List.of(); } }
    static class StorageUi { static StorageScan.Roots roots(Context c, List<Game> games) { return paths; } }
    public static void main(String[] args) throws Exception {
        root = new File(args[0]);
        File copy = new File(root, "games/game"), picked = new File(copy, "saves/name");
        File slot = new File(picked, "progress");
        picked.mkdirs();
        Files.writeString(slot.toPath(), "player");
        paths = new StorageScan.Roots(root, null, null, null).save(picked);
        if (deleteCopy(new Context(), copy) || !slot.isFile() || !Files.readString(slot.toPath()).equals("player"))
            throw new AssertionError("removed a picked save inside the game copy");
        paths = new StorageScan.Roots(root, null, null, null).save(new File(root, "games/GAME/saves/name"));
        if (deleteCopy(new Context(), copy) || !slot.isFile()) throw new AssertionError("different case");
        paths = new StorageScan.Roots(root, null, null, null).save(new File(root, "games/game"));
        if (deleteCopy(new Context(), copy) || !slot.isFile()) throw new AssertionError("same folder");
        File other = new File(root, "games/other");
        other.mkdirs();
        if (!deleteCopy(new Context(), other) || other.exists()) throw new AssertionError("ordinary copy kept");
        if (!deleteCopy(new Context(), other)) throw new AssertionError("copy already removed");
    }
'''
        with tempfile.TemporaryDirectory() as temp:
            d = Path(temp)
            src = d/'RemoveCopy.java'
            src.write_text(stub+code)
            subprocess.run(['javac', '-encoding', 'UTF-8', '-d', d, WORDS, SRC/'StorageScan.java', SRC/'CopyPlan.java', SRC/'Pace.java', src], check=True)
            r = subprocess.run(['java', '-cp', d, 'dev.nxnative.android.RemoveCopy', d/'app'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_paused_copy_with_no_card(self):
        """A paused job can outlive its service. Repeat the real scan and confirmation with a job appearing while the dialog is up."""
        ui = (SRC / 'StorageUi.java').read_text()
        roots = ui[ui.index('static StorageScan.Roots roots('):ui.index('static List<StorageScan.Listed> listed(')]
        scan = ui[ui.index('StorageScan.Roots r = roots(app, games);'):ui.index('List<StorageScan.Item> items = StorageScan.scan')]
        remove = ui[ui.index('new Thread(() -> {', ui.index('private static void confirm(')):].split('-> {', 1)[1].split('a.runOnUiThread', 1)[0]
        probe = '''package dev.nxnative.android;
import java.io.*;
import java.util.*;
import java.nio.file.Files;
class Check {
    static File ext, dump, pack, update, job;
    static String id = "0100000000001000";
    static class Context {
        File getFilesDir() { return new File(ext,"files"); }
        File getCacheDir() { return new File(ext,"cache"); }
        File getNoBackupFilesDir() { return new File(ext,"private"); }
        Context getApplicationContext() { return this; }
    }
    static class Game { String titleId, gameDir, packDir; }
    static class GameCopy { static File unfinished(Context c) { return null; } }
    static class Profile { String titleId; static List<Profile> all() { return List.of(); } }
    static class Prefs {
        static Prefs of(Context c) { return new Prefs(); }
        java.util.Map<String, ?> getAll() { return java.util.Map.of("folder_save_gone", new File(ext,"games/gone/progress").getPath()); }
        static File oldSaveDefault(File f, String t) { return null; } static String folder(Context c, String k) { return null; } }
    static class Folders { static File save(Context c, Game g) { return null; } }
    static class AppStorage { static File root(Context c) { return ext; } static File save(Context c, String t) { return null; } }
    static class Nup { File file = update; static List<Nup> companions(File f) { return f.equals(dump) ? List.of(new Nup()) : List.of(); } }
    static class PackService { static List<String> queued(Context c) { return List.of(); } static String active(Context c) { return null; } }
    static class Ondevice { static List<File> jobsOf(Game g) { return List.of(); } }
    static class Job {
        static File remembered(Context c) { return null; } static List<String> receipts(Context c) { return List.of(); }
        static File fileOf(File w) { return new File(w, "ondevice/job.json"); }
        static Job read(File f) throws IOException { if (!f.equals(job) || !f.isFile()) throw new IOException(); return new Job(); }
        String state() { return "paused"; } String titleId() { return id; }
        File dump() { return dump; } File pack() { return pack; } File work() { return job.getParentFile().getParentFile(); }
    }
    ''' + roots + '''
    static StorageScan.Roots before(Context app, List<Game> games) {
        ''' + scan + '''
        return r;
    }
    static StorageScan.Result after(Context a, List<Game> current, StorageScan.Roots r, List<StorageScan.Item> l) {
        ''' + remove + '''
        return res;
    }
    static File put(File f) throws IOException { f.getParentFile().mkdirs(); Files.writeString(f.toPath(), "keep"); return f; }
    public static void main(String[] args) throws IOException {
        Context c = new Context();
        for (String build : List.of("", "65536-abc")) {
            ext = new File(args[0], "root" + build);
            dump = put(new File(ext, "games/game.nup")); update = put(new File(ext, "games/update.nup"));
            pack = put(new File(ext, "packs/" + id + "/main.patched.bin")).getParentFile();
            File orphan = put(new File(ext, "games/unused.nup"));
            StorageScan.Roots old = before(c, List.of());
            if (StorageScan.refuse(old, new File(ext, "games/gone")) == null) throw new AssertionError("lost a removed game's save");
            List<StorageScan.Item> stale = StorageScan.scan(old, List.of(), "", null);
            assert stale.size() == 4 : stale;
            File work = new File(ext, "games/" + id + "-work");
            job = put(Job.fileOf(new File(work, build)));
            File own = put(new File(work, "notes.txt"));
            StorageScan.Roots plain = new StorageScan.Roots(ext, null, null, null);
            assert StorageScan.refuse(plain, new File(work, "../" + work.getName())) != null : "work stays without a readable job";
            List<StorageScan.Item> now = StorageScan.scan(before(c, List.of()), List.of(), "", null);
            stale.add(new StorageScan.Item(StorageScan.Kind.UNUSED_COPIES, work, "work", 0));
            StorageScan.Result removed = after(c, List.of(), old, stale);
            assert now.size() == 1 && now.get(0).file.equals(orphan) && !orphan.exists() && removed.problems.size() == 4
                && job.isFile() && own.isFile() && dump.isFile() && update.isFile() && pack.isDirectory()
                : now + " after cleanup: job=" + job.exists() + " input=" + dump.exists() + " pack=" + pack.exists();
        }
    }
}
'''
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / 'Check.java'
            src.write_text(probe)
            subprocess.run(['javac', '-d', d, WORDS, SRC / 'StorageScan.java', SRC / 'CopyPlan.java', SRC / 'Pace.java', src], check=True)
            subprocess.run(['java', '-ea', '-cp', d, 'dev.nxnative.android.Check', d], check=True)

    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            r = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(d / 'classes'), str(WORDS), str(SRC / 'StorageScan.java'), str(SRC / 'CopyPlan.java'), str(SRC / 'Pace.java'),
                                str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            (d / 'run').mkdir()
            r = subprocess.run(['java', '-cp', str(d / 'classes'), 'dev.nxnative.android.StorageScanJvmTest', str(d / 'run')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
