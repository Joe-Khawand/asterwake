"""Exercise the Home queue callbacks and service decisions on a host JVM."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

APP = Path(__file__).resolve().parents[3] / 'android/app/src'
HOME = APP / 'main/java/dev/nxnative/android'
PACK = APP / 'ondevice/java/dev/nxnative/android'


def method(source, signature):
    start = source.index(signature)
    return source[start:source.index('\n    }', start) + 6]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Actions(unittest.TestCase):
    def run_java(self, source, *files):
        with tempfile.TemporaryDirectory() as tmp:
            java = Path(tmp) / 'Check.java'
            java.write_text('package dev.nxnative.android;\nimport java.io.*;\nimport java.util.*;\n' + source)
            for command in (['javac', '-d', tmp, java, *files], ['java', '-ea', '-cp', tmp, 'dev.nxnative.android.Check']):
                result = subprocess.run(command, cwd=tmp, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_pause_keeps_the_selected_row_during_refresh(self):
        home = (HOME / 'GroupsHome.java').read_text()
        self.run_java('''
class Ondevice {
    static final int TILE_RUNNING = 0, TILE_QUEUED = 1, TILE_PAUSED = 2, TILE_FAILED = 3, TILE_DONE = 4;
    static int state;
    static int tileState() { return state; }
    static TextView go = new TextView();
    static TextView goButton(Object job) { return go; }
}
class TextView {
    int state, clicks;
    void performClick() { clicks++; }
}
class MainActivity {
    static final int ST_PAUSED = 1, ST_UPDATE = 2;
    static class TileInfo {
        Game g;
        boolean work;
        Object workJob;
        Boolean prep;
        TextView st = new TextView();
        String id;
    }
    static int kindOf(TextView st) { return st.state; }
    boolean updating(TextView st) { return (kindOf(st) & ST_UPDATE) != 0; }
}
class Game {
    String titleId, id;
    Game(String titleId, String id) { this.titleId = titleId; this.id = id; }
    String orderId() { return id; }
}
class Check {
    static class Job { String titleId() { return "game"; } }
    static class Item {
        String id;
        Game g;
        Job queued;
        int turn = -1;
        MainActivity.TileInfo ti = new MainActivity.TileInfo();
        Item(String copy) { ti.id = id = copy; ti.g = g = new Game("game", copy); }
    }
    record Group(String key, List<Item> items) {}
    MainActivity a = new MainActivity();
    MainActivity.TileInfo checking;
    List<Group> groups = new ArrayList<>();
    static Map<String, Boolean> PREP = new HashMap<>();
    String openKey = HomeWork.READY, chosen = "b", coming;
    Item item(Group group, String id) {
        for (Item i : group.items) if (i.id.equals(id)) return i;
        return null;
    }
    boolean tapUpdates(Item i) { return false; }
    void doFirst(Item i) { throw new AssertionError(); }
    %s
    %s
    %s
    %s
    %s
    void refresh(Item target, String expected, String stage) {
        Item other = new Item("a");
        List<Item> rows = new ArrayList<>(List.of(other));
        if (waiting(target) || updating(target.ti, target.turn)) rows.add(target);
        groups = List.of(new Group(HomeWork.RECENT, List.of(other)),
                         new Group(HomeWork.READY, rows),
                         new Group(HomeWork.ALL, List.of(other, target)));
        Group opened = groups.get(home());
        openKey = opened.key;
        assert openKey.equals(expected) : stage + " opened " + openKey;
        assert item(opened, chosen) == target : stage + " selected another copy";
    }
    public static void main(String[] args) {
        Check home = new Check();
        Item target = new Item("b");
        target.ti.work = true;
        target.ti.prep = false;
        home.refresh(target, HomeWork.READY, "running");
        home.work(target);
        assert Ondevice.go.clicks == 1;
        home.refresh(target, HomeWork.READY, "pause tapped");
        Ondevice.state = Ondevice.TILE_PAUSED;
        home.refresh(target, HomeWork.READY, "stopping");
        home.refresh(target, HomeWork.READY, "idle");
        target = new Item("b");
        home.refresh(target, HomeWork.READY, "next worker, checking the card");
        target.ti.prep = false;
        target.ti.st.state = MainActivity.ST_PAUSED | MainActivity.ST_UPDATE;
        home.refresh(target, HomeWork.READY, "checked");
        assert paused(target);
        home.work(target);
        assert target.ti.st.clicks == 1 && Ondevice.go.clicks == 1 : "Resume operated another game";
        home.openKey = HomeWork.ALL;
        home.refresh(target, HomeWork.ALL, "manual navigation");
        home.openKey = HomeWork.READY;
        target.ti.st.state = 0;
        home.refresh(target, HomeWork.ALL, "finished");
    }
}
''' % (method(home, 'private boolean updating('), method(home, 'private static boolean waiting('),
       method(home, 'private int home('), method(home, 'private void work('),
       next(line for line in home.splitlines() if 'private static boolean paused(' in line)), HOME / 'HomeWork.java')

    def test_handover_keeps_controls_with_their_game(self):
        home = (HOME / 'GroupsHome.java').read_text()
        page = (HOME / 'GroupsWork.java').read_text()
        panel = (PACK / 'Ondevice.java').read_text()
        self.run_java('''
class Check {
    static class Job {
        String state = "running", reason = "";
        boolean sameRequest(Job j) { return this == j; }
        String state() { return state; }
        String reason() { return reason; }
        boolean outdated() { return false; }
    }
    static class TextView {
        int taps;
        void performClick() { taps++; }
        int getVisibility() { return 0; }
        boolean isEnabled() { return true; }
    }
    static class View { static final int VISIBLE = 0; }
    static class Ondevice {
        static Ondevice panel = new Ondevice();
        Job job, finished;
        String placedFor;
        long oldAt;
        boolean open;
        void closeSheet() { open = false; }
        void show(String key, boolean was) {
            %s
            }
        }
        TextView go = new TextView(), view = new TextView();
        boolean alive() { return true; }
        static final int TILE_RUNNING = 0, TILE_QUEUED = 1, TILE_PAUSED = 2, TILE_FAILED = 3, TILE_DONE = 4;
        %s
        %s
        %s
    }
    static class Tile {
        boolean work = true;
        Job workJob;
        TextView st = new TextView();
    }
    static class Item { Tile ti = new Tile(); Job queued; }
    boolean paused(Item i) { return false; }
    boolean tapUpdates(Item i) { return false; }
    void doFirst(Item i) { throw new AssertionError(); }
    %s
    static class Page {
        Job shown;
        boolean done, left;
        int exits, updates;
        Runnable options = () -> exits++;
        void post(Runnable r) { r.run(); }
        void tick() {
            %s
            updates++;
        }
        %s
    }
    public static void main(String[] args) {
        Ondevice p = Ondevice.panel;
        Page page = new Page();
        Check home = new Check();
        Item i = new Item();
        p.show("a", false);
        p.open = true;
        p.oldAt = 100;
        p.show("a", true);
        assert p.open && p.oldAt == 100;
        page.shown = i.ti.workJob = p.job = new Job();
        home.work(i); page.press();
        assert p.go.taps == 2;
        page.tick();
        p.finished = p.job;
        p.job = new Job();
        p.show("b", true);
        assert !p.open && p.oldAt == 0 : "a sheet changed games while open";
        home.work(i); page.press();
        assert p.go.taps == 2 : "the previous game operated the next job";
        page.tick();
        assert page.done && page.exits == 0 : "finished game lost its Play action";
        page = new Page(); page.shown = new Job();
        page.tick(); page.tick();
        assert !page.done && page.exits == 1 && page.updates == 0 : "removed game displayed the next job";
        i.ti.workJob = p.job; home.work(i);
        assert p.go.taps == 3;
        p.job.state = "paused";
        for (String reason : List.of("thermal", "battery", "user", "storage", "timeout")) {
            p.job.reason = reason;
            assert Ondevice.tileState() == Ondevice.TILE_PAUSED : reason;
        }
    }
}
''' % (panel[panel.index('if (!was || !key.equals(placedFor))'):panel.index('a.refresh();', panel.index('if (!was || !key.equals(placedFor))'))],
       method(panel, 'static int tileState('),
       panel[panel.index('    static Job currentJob('):panel.index("    /** The card's button")],
       next(line for line in panel.splitlines() if 'static TextView goButton(' in line),
       method(home, 'private void work('),
       page[page.index('        if (!done)', page.index('@Override void tick()')):page.index('        super.tick();')],
       method(page, 'private void press(')))

    def test_choose_one_of_two_copies(self):
        home = (HOME / 'GroupsHome.java').read_text()
        panel = (PACK / 'Ondevice.java').read_text()
        self.run_java('''
class Check {
    static class Context {
        void startService(Intent i) { Ondevice.taps.add(i.action + i.path); }
    }
    static class Intent {
        String action, path;
        Intent(Context c, Class<?> cls) {}
        Intent setAction(String s) { action = s; return this; }
        Intent putExtra(String k, String v) { path = v; return this; }
    }
    static class R { static class string {
        static String groups_next="next", groups_waiting="waiting", common_close="close", common_remove="remove",
            groups_first="first", prepare_resume="resume", prepare_cancel_queued_name="remove?";
    }}
    static class Tx { static String s(String text, Object... args) { return text; } }
    interface Click { void click(int d, int w); }
    static class PadFocus {
        static Builder dialog;
        static class Builder {
            String title, message, action;
            Click positive, remove;
            Builder(Context a) {}
            Builder setTitle(String s) { title = s; return this; }
            Builder setMessage(String s) { message = s; return this; }
            Builder setNegativeButton(String s, Click c) { return this; }
            void setNeutralButton(String s, Click c) { remove = c; }
            void setPositiveButton(String s, Click c) { positive = c; action = s; }
            void show() { dialog = this; }
        }
    }
    Context a = new Context();
    static class Job {
        static Map<String, Job> jobs = new HashMap<>();
        File file;
        Job(String path) { file = new File(path); jobs.put(path, this); }
        String titleId() { return "same game"; }
        String name() { return titleId(); }
        File dump() { return file; }
        static Job queued(File file, String json) throws IOException { return jobs.get(file.getPath()); }
        boolean sameRequest(Job j) { return this == j; }
    }
    record Game(String titleId, String gameDir) {}
    static class GameList { static boolean samePath(String a, String b) { return a.equals(b); } }
    static class Tile { Game g; Job workJob; boolean work; }
    static class GameSettings { static void openWork(Context a, Game g) { throw new AssertionError(); } }
    static class Item {
        Game g;
        Tile ti = new Tile();
        String id = "chosen";
        Job queued;
        int turn = -1;
        boolean first;
    }
    static class PackService {
        static List<String> paths = new ArrayList<>(List.of("/a", "/b"));
        static List<String> queued(Context c) { return paths; }
        static String active(Context c) { return null; }
        static String ACTION_QUEUE_FIRST = "first", ACTION_CANCEL_QUEUED = "remove", EXTRA_JOB = "job";
    }
    static class Log { static void w(String tag, String text, Exception e) {} }
    static class Ondevice {
        static List<String> taps = new ArrayList<>();
        static boolean current(Job j) { return false; }
        static Game jobGame() { return null; }
        Context a;
        Runnable confirmed;
        void confirm(String title, String body, String yes, Runnable action) { confirmed = action; }
        void resumeQueue() { taps.add("resume"); }
        void refreshQueue() {}
        boolean alive() { return false; }
        static Map<File, Job> gpuQueue = new LinkedHashMap<>();
        static Ondevice panel = new Ondevice();
        String activeSeen;
        %s
        %s
        %s
    }
    %s
    %s
    static Item waiting(String dump, boolean work) {
        List<String> paths = PackService.paths;
        List<Job> queue = Ondevice.line(paths);
        Item i = new Item();
        Tile ti = i.ti;
        ti.work = work;
        ti.g = i.g = new Game("same game", dump);
        %s
        return i;
    }
    public static void main(String[] args) {
        Check home = new Check();
        Ondevice.panel.a = home.a;
        Job a = new Job("/a"), b = new Job("/b"), c = new Job("/c");
        Item item = waiting("/b", false);
        assert item.queued == b && item.first && item.turn == 1;
        assert waiting("/a", false).queued == a && !waiting("/a", false).first;
        assert waiting("/c", false).queued == null;
        assert waiting("/b", true).queued == null;
        home.details(item);
        PadFocus.Builder dialog = PadFocus.dialog;
        assert dialog.title.equals(b.name()) && dialog.message.equals("waiting  2 / 2\\n\\n/b");
        dialog.positive.click(0,0);
        assert Ondevice.taps.equals(List.of("first/b"));
        Ondevice.taps.clear();
        home.doFirst(item);
        assert Ondevice.taps.equals(List.of("first/b")) : Ondevice.taps;
        dialog.remove.click(0,0);
        assert Ondevice.taps.size() == 1;
        Ondevice.panel.confirmed.run();
        assert Ondevice.taps.equals(List.of("first/b", "remove/b"));
        Ondevice.taps.clear();
        Ondevice.gpuQueue.put(b.file, b);
        Ondevice.gpuQueue.put(c.file, c);
        assert Ondevice.line(PackService.queued(home.a)).equals(List.of(a, b, c));
        Ondevice.panel.activeSeen = c.file.getPath();
        assert Ondevice.line(PackService.queued(home.a)).equals(List.of(a, b)) : "active also appeared in the waiting list";
        Ondevice.panel.activeSeen = null;
        new Job("/b");   // a different request replaced the one on screen
        home.doFirst(item);
        dialog.positive.click(0,0); Ondevice.panel.confirmed.run();
        assert Ondevice.taps.isEmpty();
        item.queued = c;
        home.details(item);
        assert PadFocus.dialog.remove == null && PadFocus.dialog.positive == null;
        item.queued = a;
        home.details(item);
        assert PadFocus.dialog.action.equals("resume");
        PadFocus.dialog.positive.click(0,0);
        assert Ondevice.taps.equals(List.of("resume"));
        PackService.paths.remove("/a");  // the game was promoted since the dialog opened
        PadFocus.dialog.positive.click(0,0);
        assert Ondevice.taps.equals(List.of("resume"));
    }
}
''' % (method(panel, 'static List<Job> line(').replace('android.util.Log', 'Log'),
       panel[panel.index('    static int queuedTurn('):panel.index('    private static final class Panel ')].replace('android.util.Log', 'Log').replace('MainActivity', 'Context'),
       panel[panel.index('        void showQueued('):panel.index('        private void resumeQueue()')],
       method(home, 'private void doFirst('),
       method(home, 'private void details('),
       home[home.index('if (ti.g != null && !ti.work) for'):home.index('i.ready = !waiting(i)')]),
                      PACK / 'PrepareQueue.java', HOME / 'Streams.java')

    def test_repeated_resume_and_pause(self):
        panel = (PACK / 'Ondevice.java').read_text()
        self.run_java('''
class Check {
    static class Job {
        String state = "paused", reason = "user";
        String state() { return state; }
        String reason() { return reason; }
        String titleId() { return ""; } String name() { return ""; }
        File dump() { return new File("/dump"); }
        boolean sameRequest(Job j) { return this == j; }
    }
    static class Profile { static String missing(String id, String name) { return null; } }
    static class SystemClock { static long now; static long elapsedRealtime() { return now; } }
    boolean alive() { return job.state.equals("running"); }
    boolean needAccess(File f) { return false; }
    void error(String s) { throw new AssertionError(); }
    Job job = new Job();
    Check a = this;
    int starts, pauses;
    void startService(Job j) { starts++; }
    void pauseJob(String from) { pauses++; }
    %s
    public static void main(String[] args) {
        Check p = new Check();
        p.goOrPause(); SystemClock.now += 80; p.goOrPause();
        assert p.starts == 1 : "a repeated tap started the job twice";
        p.job.state = "running"; p.goOrPause();
        assert p.pauses == 0 : "a repeated tap undid Resume";
        SystemClock.now += 1000; p.goOrPause(); p.goOrPause();
        assert p.pauses == 1;
        p.job = new Job(); p.goOrPause();
        assert p.starts == 2 : "the second game must still respond";
    }
}
''' % panel[panel.index('        private Job tapped;'):panel.index('        void play() {', panel.index('        void goOrPause()'))])

    def test_resume_after_storage_wait_keeps_its_place(self):
        service = (PACK / 'PackService.java').read_text()
        start = service.index('        File resuming =')
        self.run_java('''
class Check {
    static class Job {
        static File remembered(Check c) { return new File("/a"); }
        String reason = "storage", state = "paused";
        String reason() { return reason; }
        String state() { return state; }
    }
    Job job = new Job();
    Job readJob(String path) { return job; }
    boolean reply;
    boolean hasExtra(String k) { return reply; }
    String EXTRA_RESUME_REPLY = "reply";
    String remembered;
    Object worker;
    List<String> waiting = List.of("/b", "/c");
    boolean waits(String path) {
        Check intent = this;
        boolean manual = true;
        %s
            return true;
        }
        return false;
    }
    public static void main(String[] args) {
        Check p = new Check();
        assert !p.waits("/a") : "Resume after storage sent the stopped game to the back";
        assert p.waits("/d");
        p.worker = new Object();
        assert p.waits("/a");
        p.worker = null;
        p.job.reason = "timeout"; p.reply = true;
        assert !p.waits("/a") && p.waits("/d");
        p.reply = false; p.job.state = "done";
        assert p.waits("/a");
        p.remembered = "/a";
        assert !p.waits("/a") && p.waits("/d");
    }
}
''' % service[start:service.index('            if ((worker == null', start)], PACK / 'PackPolicy.java')

    def test_controller_uses_visible_row_once(self):
        home = (HOME / 'GroupsHome.java').read_text()
        self.run_java('''
class Check {
    record KeyEvent(int code, int repeat) {
        static final int KEYCODE_DPAD_LEFT=1, KEYCODE_DPAD_RIGHT=2, KEYCODE_DPAD_UP=3, KEYCODE_DPAD_DOWN=4,
            KEYCODE_BUTTON_X=5, KEYCODE_BUTTON_Y=6, KEYCODE_BUTTON_START=7, KEYCODE_BUTTON_SELECT=8, ACTION_DOWN=0;
        int getKeyCode() { return code; } int getAction() { return ACTION_DOWN; } int getRepeatCount() { return repeat; }
    }
    static class Item { boolean ready=true, first; int turn=-1; String id="a"; }
    Item now = new Item();
    int taps, HOLD_MS, VISIBLE=0, visibility=VISIBLE;
    Check a=this, main=this, s=this, more=this, settings=this;
    boolean held, rtl;
    Runnable hold;
    Map<String, Check> touch = Map.of("a", this);
    int getVisibility() { return visibility; }
    boolean hasFocus() { return true; }
    void focus(String target) {} void sideways(int by) {} void vertical(int by) {} void addGame() {}
    void postDelayed(Runnable r, int t) {} void removeCallbacks(Runnable r) {}
    void performClick() { throw new AssertionError("Play instead of the update"); }
    void work(Item i) { taps++; }
    void doFirst(Item i) { taps++; }
    %s
    public static void main(String[] args) {
        Check p = new Check();
        KeyEvent y = new KeyEvent(KeyEvent.KEYCODE_BUTTON_Y, 0);
        assert p.key(y) : "no controller action for the playable game's update";
        assert p.key(new KeyEvent(y.code(), 1));
        assert p.taps == 1;
        p.visibility = 8;
        p.now.first = true;
        assert !p.key(y);
        p.now.ready = false; p.now.turn = 2; p.now.first = true;
        assert p.key(y) && p.taps == 2;
        p.now.first = false;
        assert !p.key(y) && p.taps == 2;
    }
}
''' % method(home, 'boolean key('))
