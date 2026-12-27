"""The copy and preparation boundaries, with temporary files and independently full volumes."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[3] / 'android/app/src'
MAIN = APP / 'main/java/dev/nxnative/android'
OD = APP / 'ondevice/java/dev/nxnative/android'


def part(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


@unittest.skipUnless(shutil.which('java') and shutil.which('javac'), 'no JDK')
class Storage(unittest.TestCase):
    def run_java(self, body, *sources):
        with tempfile.TemporaryDirectory() as d:
            test = Path(d) / 'Check.java'
            test.write_text('package dev.nxnative.android;\nimport java.io.*;\nimport java.nio.file.*;\nimport java.util.*;\n' + body)
            for cmd in (['javac', '-d', d, str(test), *map(str, sources)], ['java', '-ea', '-cp', d, 'dev.nxnative.android.Check', d]):
                r = subprocess.run(cmd, text=True, capture_output=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_copy(self):
        s = (MAIN / 'GameCopy.java').read_text()
        self.run_java('''
class Check {
    static class R { static class string { static int prepare_copying_progress = 1, prepare_copy_into_the_app; } }
    static class Tx { static String s(int key, Object... args) { return key == 1 ? args[3] + "%" : "Copy"; } }
    static class Uri {}
    ''' + part(s, 'private static final class Item', 'private static void start(') + part(s, 'private static String progress(', '/** The tree') + '''
    static String label(File games, long done, long... sizes) throws IOException {
        List<Item> items = new ArrayList<>();
        for (long n : sizes) items.add(new Item(null, "" + items.size(), n, 0));
        File part = new File(games, "partial");
        boolean tree = true;
        ''' + part(s, 'long total =', 'if (Files.isSymbolicLink(games') + part(s, 'long there =', 'for (Item i : items) {\n                    File out') + '''
        return progress("game", done, all, "file");
    }
    static class Volume extends File {
        long room;
        Volume(File root, String name, long bytes) { super(root, name); room = bytes; }
        public long getUsableSpace() { return CopyPlan.RESERVE + room - length(); }
    }
    public static void main(String[] args) throws Exception {
        File root = new File(args[0]);
        List<String> bad = new ArrayList<>();
        String mixed = label(root, 150, 100, 0), unknown = label(root, 50, 0), longer = label(root, 101, 100);
        assert label(root, 50, 100).equals("50%");
        for (String s : List.of(mixed, unknown, longer)) if (s.contains("%")) bad.add(s);
        if (CopyPlan.fits(Long.MAX_VALUE, CopyPlan.RESERVE) == null) bad.add("size overflow");
        int chunk = 1 << 20;
        byte[] data = new byte[chunk + 1];
        for (long size : new long[]{0, data.length}) {
            Volume f = new Volume(root, "game-" + size, chunk);
            try { CopyPlan.copy(() -> new ByteArrayInputStream(data), f, size, true, () -> false, n -> {}); bad.add("copied " + size); }
            catch (IOException expected) { assert expected.getMessage().contains("space"); }
            if (f.length() != chunk) bad.add("at reserve wrote " + f.length());
            f.room++;
            long n = CopyPlan.copy(() -> new ByteArrayInputStream(data), f, size, true, () -> false, wrote -> {});
            assert n == data.length && Arrays.equals(data, Files.readAllBytes(f.toPath()));
        }
        assert bad.isEmpty() : bad;
    }
}
''', MAIN / 'CopyPlan.java', MAIN / 'Pace.java')


    def test_each_destination(self):
        d = (OD / 'DumpCheck.java').read_text()
        o = (OD / 'Ondevice.java').read_text()
        s = (OD / 'PackService.java').read_text()
        self.run_java('''
class Check {
    static File root, low;
    static class StatFs {
        File path;
        StatFs(String p) { path = new File(p); }
        long getAvailableBytes() {
            return low != null && path.toPath().startsWith(low.toPath()) ? (2L << 30) - 1 : path.getName().equals("cache") ? 3L << 30 : 5L << 30;
        }
    }
    static class DumpCheck {
        ''' + part(d, 'static final long NEED_BYTES', 'private DumpCheck()') + part(d, 'private static String space(', '/** An NSO') + '''
        static Result check(File dump, boolean needFree, boolean any, int program) {
            Result r = new Result(); r.titleId = "game"; r.work = new File(root, "work"); r.dump = dump;
            r.error = space(r, needFree);
            return r;
        }
    }
    static class Profile { static void back(String id) {} }
    static class AppStorage {
        static File root(Check a) { return new File(root, "external"); }
        static File pack(Check a, File dump, String title) { return new File(root, "pack/new/title"); }
    }
    static class Found { DumpCheck.Result r; Object existing, pack; }
    File getCacheDir() { return new File(root, "cache"); }
    File getNoBackupFilesDir() { return new File(root, "private"); }
    DumpCheck.Result picked(File packOverride) {
        Check a = this;
        Found f = new Found();
        boolean any = false; int program = 0; File dump = root;
        ''' + part(o, 'f.r = DumpCheck.check(dump,', 'if (f.r.ok() && f.r.buildKey') + '''
        ''' + part(o, '// no usable pack: the whole job', 'h.post(() -> {').split('\n                }\n', 1)[1] + '''
        return f.r;
    }
    static class Job {
        File dir() { return new File(root, "work/ondevice"); }
        File pack() { return new File(root, "pack/new/title"); }
        String state = "running", detail = "";
        int next; boolean code;
        int next() { return next; } boolean codeOnly() { return code; }
        void state(String s, String reason, String error) { state = s; }
        void reasonDetail(String text, boolean go) { detail = text; }
    }
    boolean started, saved;
    void save(Job j, boolean force) { saved = force; }
    void resume(Job j) {
        ''' + part(s, 'if (ownsPython) PackLock.beginJob();', 'recordPackProcess(j);').split('try {', 1)[1] + '''
        started = true;
    }
    public static void main(String[] args) {
        root = new File(args[0]);
        for (String dir : List.of("work", "pack", "external", "private", "cache", "override")) assert new File(root, dir).mkdir();
        List<String> bad = new ArrayList<>();
        for (String dir : List.of("work", "pack", "external", "private", "cache", "override")) {
            Check c = new Check(); low = new File(root, dir);
            DumpCheck.Result r = c.picked(dir.equals("override") ? new File(low, "game") : null);
            if (r.ok() || !r.error.contains(dir)) bad.add("pick " + dir);
            if (dir.equals("override")) continue;
            Job j = new Job(); c.resume(j);
            if (c.started || !c.saved || !"paused".equals(j.state) || !j.detail.contains(dir)) bad.add("resume " + dir);
            for (int under = 0; under < 2; under++) {   // under way, or the code alone: goes on in less room
                c = new Check(); j = new Job(); j.next = 1 - under; j.code = under == 1; c.resume(j);
                if (!c.started || !"running".equals(j.state)) bad.add("stopped under way " + dir);
            }
        }
        Check c = new Check(); low = null;
        DumpCheck.Result r = c.picked(null);
        assert r.ok();
        if (r.free != 3L << 30) bad.add("sheet shows " + (r.free >> 30));
        c.resume(new Job());
        assert c.started && bad.isEmpty() : bad;
    }
}
''')


    def test_failed_writes(self):
        s = (OD / 'PackService.java').read_text()
        j = (OD / 'Job.java').read_text()
        # The real writers fail opening their .tmp files. Both previous checkpoints must remain readable.
        self.run_java('''
import java.nio.charset.StandardCharsets;
class Check {
    static final int START_NOT_STICKY = 2, STOP_FOREGROUND_REMOVE = 1, STOP_FOREGROUND_DETACH = 2, NOTE = 1;
    static final String TAG = "";
    static File root;
    static class SystemClock { static long elapsedRealtime() { return 3000; } }
    static class Log { static void e(Object... args) {} static void w(Object... args) {} }
    static class R { static class string { static int err_could_not_save_job; } }
    static class Tx { static String s(int key, Object... detail) { return "write failed " + detail[0]; } }
    static class Toast {
        static int LENGTH_LONG, shown;
        static Toast makeText(Object... args) { return new Toast(); } void show() { shown++; }
    }
    static class Job {
        File file = new File(root, "job.json");
        int progress;
        String state = "running", detail = "";
        void state(String s, String why, String error) { state = s; }
        String state() { return state; }
        String reason() { return ""; }
        void reasonDetail(String s, boolean go) { detail = s; }
        static void rememberCompleted(Check c, Job j) {}
        static class JSONException extends RuntimeException {}
        Job o = this;
        void put(String k, long v) {}
        String toString(int n) { return queuedJob ? state + "-" + progress : "" + progress; }
        boolean queuedJob;
        boolean apkChanged() { return false; }
        boolean needsPublishedGpuPass(Check c) { return false; }
        void resumeGpuByUser() {} void endedAll() {}
        void notAnotherApps(File f, Job o) {}
        void saveProgress(Check c, boolean force) throws IOException { save(); }
        ''' + part(j, 'synchronized void save()', 'synchronized String json()') + '''
    }
    static Job readJob(String path) {
        Job j = new Job();
        try {
            String text = Files.readString(Path.of(path));
            int pos = text.indexOf('-');
            if (pos >= 0) {
                j.queuedJob = true; j.file = new File(path);
                j.state = text.substring(0, pos);
            }
            j.progress = Integer.parseInt(text.substring(pos + 1));
            return j;
        }
        catch (IOException e) { return null; }
    }
    static class Thread {
        static Thread current;
        static Thread currentThread() { return current; }
        boolean started;
        void start() { started = true; }
        boolean isAlive() { return started; }
    }
    Job job = new Job();
    Thread worker;
    Check main = this, nm = this, recheckReply;
    String stopReason;
    int runs, next;
    long lastSave;
    List<String> messages = new ArrayList<>();
    List<String> programs = new ArrayList<>();
    void post(Runnable r) { r.run(); }
    void send(int n, Object o) {}
    void stopSelf(int... id) {} void leaveJob() {} void stopForeground(int n) {}
    static class Process { static int myPid() { return 1; } static void killProcess(int id) {} }
    static class ChargingPrepare { static void schedule(Check c) { c.scheduled = true; } }
    final Object lock = new Object();
    Check engine = this;
    boolean scheduled, inTool;
    Runnable timeout;
    void postDelayed(Runnable r, long delay) { timeout = r; }
    void stepLog(Job j, String s) {} String readings() { return ""; }
    void stopDecoder() {} void interrupt() {}
    ''' + part(s, 'private void requestStop(', '// ---- Battery') + part(s, 'public void onTimeout(', '/** ChargingPrepare') + '''
    boolean startForeground(Job j) { return true; }
    int restartWithQueue() { return 1; }
    void prepareWorker(Job j, boolean user, boolean receipt, Check reply) { runs++; worker = new Thread(); }
    boolean startNext() { next++; return true; }
    void policy() {} void settleKept(Job j) {}
    void publish(Job j, boolean force) { messages.add(note(j)); }
    String note(Job j) { return j == null ? "unavailable" : j.state + "-" + j.progress; }
    void notify(int id, String text) { messages.add(text); }
    static File queueFile(Check c) { return new File(root, "queue"); }
    static String active(Check c) { return c.job.file.getPath(); }
    static List<String> queued(Check c) { return new ArrayList<>(List.of(new File(root, "waiting").getPath())); }
    ''' + part(s, 'private boolean storeQueue(', 'private static Job readJob(').replace('android.widget.Toast', 'Toast') + '''
    ''' + part(s, 'private boolean startNext()', '// A waiting queue').replace('startNext()', 'promoteNext()') + '''
    ''' + part(s, '// ---- State out:', 'private void publish(').replace('android.widget.Toast', 'Toast') + '''
    ''' + part(s, 'private void finished(Thread completed)', '/** Ends this process') + '''
    int activate() {
        class Intent { boolean hasExtra(String name) { return false; } }
        Intent intent = new Intent(); String EXTRA_RESUME_REPLY = "reply";
        boolean receiptOnly = false, manual = true, died = false;
        Job j = job;
        int startId = 1;
        List<String> waiting = queued(this);
        Check reply = null;
        ''' + part(s, 'if (!startForeground(receiptOnly ? null : j))', 'private static android.os.ResultReceiver') + '''
    public static void main(String[] args) throws Exception {
        root = new File(args[0]);
        List<String> bad = new ArrayList<>();
        Check a = new Check();
        a.job.progress = 2; a.job.save();
        assert a.storeQueue(queued(a), active(a));
        assert new File(root, "job.json.tmp").mkdir();
        for (boolean forced : new boolean[]{true, false}) {
            Check c = new Check(); c.job.progress = 9;
            c.worker = new Thread();
            Thread.current = forced ? c.worker : new Thread();
            Toast.shown = 0;
            boolean continued = false;
            try {
                c.save(c.job, forced);
                continued = forced || c.stopReason == null;
            } catch (RuntimeException e) { if (!forced || c.stopReason == null) throw e; }
            c.finished(c.worker);
            if (continued || c.next != 0 || c.messages.contains("running-9") || !c.messages.contains("paused-2") || Toast.shown == 0)
                bad.add("checkpoint " + forced + " continued=" + continued + " next=" + c.next + " published=" + c.messages);
            assert Files.readString(c.job.file.toPath()).equals("2");
        }
        // A service timeout and a tool that ignored the stop both update the notification directly.
        for (boolean limit : new boolean[]{true, false}) {
            Check c = new Check(); c.job.progress = 9;
            c.worker = new Thread(); c.worker.start();
            Thread.current = new Thread();
            if (limit) c.onTimeout(1, 0);
            else { c.requestStop("user"); c.timeout.run(); }
            if (!c.messages.contains("unavailable") || c.messages.contains("paused-9") || c.scheduled)
                bad.add("timeout " + limit + " published=" + c.messages + " scheduled=" + c.scheduled);
        }
        // The volume disappears before the pause can reopen the last checkpoint. No figures from unsaved memory.
        Check gone = new Check(); gone.worker = Thread.current = new Thread();
        gone.job.progress = 9; gone.job.file = new File(root, "away");
        assert new File(root, "away.tmp").mkdir();
        Toast.shown = 0;
        try { gone.save(gone.job, true); } catch (RuntimeException e) { if (gone.stopReason == null) throw e; }
        gone.finished(gone.worker);
        if (gone.messages.contains("paused-9") || gone.messages.contains("running-9") || !gone.messages.contains("unavailable") || Toast.shown == 0)
            bad.add("unreadable checkpoint published=" + gone.messages);
        assert new File(root, "queue.tmp").mkdir();
        List<String> before = PrepareQueue.read(queueFile(a));
        Toast.shown = 0;
        int mode = a.activate();
        if (a.runs > 0 || mode != START_NOT_STICKY || Toast.shown == 0 || !a.messages.contains("paused-2"))
            bad.add("queue started " + a.runs + " published=" + a.messages);
        Check busy = new Check();
        busy.worker = new Thread();
        busy.job.progress = 9;
        assert !busy.storeQueue(queued(busy), active(busy));
        busy.finished(busy.worker);
        if (busy.next != 0 || !busy.messages.contains("paused-2")) bad.add("lost active job");

        assert PrepareQueue.read(queueFile(a)).equals(before);
        assert new File(root, "job.json.tmp").delete();
        // Queue promotion records running before it replaces the queue. A failed replacement cannot leave a phantom running job.
        Check promote = new Check();
        String path = queued(promote).get(0);
        Files.writeString(Path.of(path), "pending-2");
        if (promote.promoteNext() || promote.runs > 0 || !Files.readString(Path.of(path)).equals("paused-2")
                || !promote.messages.contains("paused-2")) bad.add("queued job " + Files.readString(Path.of(path)) + " " + promote.messages);
        assert PrepareQueue.read(queueFile(a)).equals(before);
        assert new File(root, "queue.tmp").delete();
        Check ok = new Check();
        assert ok.activate() == 1 && ok.runs == 1;
        ok.job.progress = 3; ok.save(ok.job, true);
        assert ok.messages.contains("running-3") && Files.readString(ok.job.file.toPath()).equals("3");
        ok.onTimeout(1, 0);
        assert ok.messages.contains("paused-3") && ok.scheduled;
        assert bad.isEmpty() : bad;
    }
}
''', OD / 'PrepareQueue.java', MAIN / 'Streams.java')


if __name__ == '__main__':
    unittest.main()
