"""The game's task (android/README.md, "The game's task"; docs/reference/threads.md, "Two game instances"): GameActivity has a task affinity of its own and leaves
Recents when it finishes, its screen's finish ends the :game process, a screen for another game while one runs says "stop it first" (RunGuard, on the JVM with
android/app/src/jvmtest's RunGuardJvmTest), and Stop goes through the activity's own end. The JVM part is skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import launcher_src

REPO = Path(__file__).resolve().parents[3]
SRC = launcher_src.APP / 'main/java/dev/nxnative/android'
TEST = launcher_src.APP / 'jvmtest/java/dev/nxnative/android/RunGuardJvmTest.java'
MANIFEST = launcher_src.APP / 'main/AndroidManifest.xml'


class Manifest(unittest.TestCase):
    def test_game_has_its_own_task(self):
        act = re.search(r'<activity\s[^>]*android:name="\.GameActivity"[^>]*>', MANIFEST.read_text())
        self.assertIsNotNone(act)
        a = act.group(0)
        self.assertIn('android:launchMode="singleTask"', a)
        self.assertIn('android:process=":game"', a)
        self.assertIn('android:taskAffinity="${applicationId}.game"', a)   # never Home's task: the icon cannot close the game's screen
        self.assertIn('android:autoRemoveFromRecents="true"', a)   # no empty card left once the game ends
        self.assertNotIn('excludeFromRecents', a)   # the game's card is the one Recents keeps

    def test_wait_does_not_join_a_background_home(self):
        m = MANIFEST.read_text()
        wait = re.search(r'<activity\s[^>]*android:name="\.ProgramLaunch"[^>]*>', m).group(0)
        self.assertIn('android:taskAffinity=""', wait)
        self.assertIn('android:excludeFromRecents="true"', wait)


class Wiring(unittest.TestCase):
    def test_start_order(self):
        def ordered(source, *steps):
            positions = [source.index(step) for step in steps]
            self.assertEqual(positions, sorted(positions), steps)

        game = (SRC / 'GameActivity.java').read_text()
        start = game.split('    void start() {', 1)[1].split('\n    }', 1)[0]
        ordered(start, 'gpu.takeGpuCache(', 'readiness.readinessHold(', 'gpu.prepareLayer(', 'PickedNup.detachedFd(',
                'launch.readOverrides()', 'saves.saveDir(', 'launch.folders()', 'hud.openLog(', 'WebPage.of(',
                'launch.configure(', 'pinStart()', 'showPreparation(', 'launch.applyOverrides(', 'launch.tagRun()',
                'gpu.startingHost()', 'Native.start(', 'pauseAfterReturn()', 'devices.startRumble(', 'runNx = nx;',
                '\n            nx = null;', 'hostRunning = true;', 'launch.log(', 'devices.hostInput()', 'started = true;', 'hostSetup();')
        settings = (SRC / 'GameEnv.java').read_text()
        configure = settings.split('    void configure(', 1)[1].split('\n        }', 1)[0]
        ordered(configure, 'fonts();', 'settingsEnv(', 'cheatsEnv(', 'scene();')
        overrides = settings.split('    void applyOverrides(', 1)[1].split('\n        }', 1)[0]
        ordered(overrides, 'env.addAll(user);', 'GpuDriver.queryWaitEnv(', 'readBack(controls);')

    def test_screen_end_ends_process(self):
        g = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        self.assertIn('RunGuard.endsProcess(isFinishing(), isChangingConfigurations())', g)
        self.assertIn('RunGuard.otherRunning(hostRunning', g)
        self.assertIn('finishAndRemoveTask()', g)
        self.assertIn('GameReturn.homeInRecents(this, false)', g)
        self.assertIn('GameReturn.homeInRecents(this, true)', (SRC / 'MainActivity.java').read_text(encoding='utf-8'))
        # Stop ends the screen and its task first (a bare kill left an empty card in Recents that started the game again)
        p = (SRC / 'SidePanel.java').read_text(encoding='utf-8')
        self.assertIn('((GameActivity) act).stop()', p)

    def test_stop_shows_home_by_name(self):
        # A game Home started ends on Home's screen, started by name before the game's task goes: the task order does not say so where a second screen takes the
        # focus at the game's start (the Thor: its lower screen brings the game's task forward as Recents does, which puts the phone's home screen between the
        # two tasks; aw39 to aw41 ended a game there). A frontend's game ends on Home by default
        g = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        end = g[g.index('    void end() {'):g.index('    void stop() {')]
        self.assertLess(end.index('backToHome();'), end.index('finishAndRemoveTask();'))
        home = g[g.index('    void backToHome() {'):]; home = home[:home.index('\n    }\n')]
        self.assertNotIn('getBooleanExtra("frontend"', home)
        self.assertIn('new Intent(this, ProgramLaunch.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK', home)
        app = (SRC / 'App.java').read_text(encoding='utf-8')
        self.assertIn('static final String HOME = "dev.nxnative.android.MainActivity";', app)
        self.assertIn('static Intent home(Context c) { return new Intent().setClassName(c, HOME); }', app)
        self.assertIn('App.home(this).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)', (SRC / 'ProgramLaunch.java').read_text(encoding='utf-8'))

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_frontend_stop(self):
        """Follow a direct start through the game and the wait. Android chooses which task the wait uncovers."""
        def method(name, signature):
            src = (SRC / (name + '.java')).read_text()
            i = src.index(signature)
            return src[i:src.index('\n    }', i) + 6]

        program = (SRC / 'ProgramLaunch.java').read_text()
        self.assertIn('static final String RETURN_TO_FRONTEND = "return_to_frontend";', program)
        game = (SRC / 'GameActivity.java').read_text()
        attach = game[game.index('if (hostRunning) {'):game.index('hud.progress(id);')]
        src = """
import java.util.HashMap;
class Screen {
    static class Bundle extends HashMap<String,Object> {}
    static class Intent {
        static int FLAG_ACTIVITY_NEW_TASK, FLAG_ACTIVITY_NO_ANIMATION;
        Bundle extras = new Bundle();
        Bundle getExtras() { return extras; }
        String component;
        Intent(Screen s, Class<?> c) {}
        Intent addFlags(int flags) { return this; }
        Intent putExtra(String k, Object v) { extras.put(k, v); return this; }
        String getStringExtra(String k) { return extras.get(k) instanceof String ? (String)extras.get(k) : null; }
        boolean getBooleanExtra(String k, boolean d) { return Boolean.TRUE.equals(extras.get(k)); }
        Intent getComponent() { return this; }
        String getClassName() { return component; }
    }
    static class Game { String titleId, name, gameDir, packDir; }
    static class GameReturn { static void remember(Screen s, String... args) {} }
    static class Programs { static String OLD_PID = "pid"; }
    static class LowerEnd { static boolean closed; static void close() { closed = true; } }
    Intent input = new Intent(this, null), output;
    Intent getIntent() { return input; }
    String getPackageName() { return "test"; }
    void startActivity(Intent i) { output = i; }
    boolean finished;
    void finish() { finished = true; }
    static class FrontendLaunch extends Screen {
        """ + method('FrontendLaunch', 'private void play(Game g)') + """
    }
    static class GameActivity extends Screen {
        boolean stopping, hostRunning;
        Intent runIntent;
        void attachScreen() {
            """ + attach + """
            }
        }
        """ + method('GameActivity', 'void backToHome()').replace('android.os.Process.myPid()', '42').replace('android.util.Log.w', 'System.err.printf') + """
    }
    static class ProgramLaunch extends Screen {
        static String END = "game_end", RETURN_TO_FRONTEND = "return_to_frontend";
        boolean showedHome;
        void home() { showedHome = true; LowerEnd.close(); finish(); }
        void resolve() { throw new AssertionError(); }
        """ + method('ProgramLaunch', 'void ended()') + """
    }
    static String failures = "";
    static void check(String alias, Object extra, boolean stop, boolean home, boolean... replacement) {
        FrontendLaunch f = new FrontendLaunch();
        f.input.component = "test." + alias;
        f.input.putExtra("return_to_frontend", extra);
        f.play(new Game());
        GameActivity g = new GameActivity();
        g.input = f.output;
        if (replacement.length > 0) {
            g.hostRunning = true;
            g.runIntent = g.input;
            g.input = new Intent(g, null).putExtra("return_to_frontend", replacement[0]);
            g.attachScreen();
        }
        g.stopping = stop;
        g.backToHome();
        ProgramLaunch p = new ProgramLaunch();
        p.input = g.output;
        LowerEnd.closed = false;
        p.ended();
        if (!p.finished || !LowerEnd.closed || p.showedHome != home)
            failures += alias + " " + extra + " " + stop + " replacement=" + java.util.Arrays.toString(replacement) + ", ";
    }
    public static void main(String[] args) {
        check("Launch", null, true, true);
        check("Launch", "false", true, true);
        check("Launch", "true", false, true);
        for (String alias : new String[]{"RecentGame", "Open", "FrontendLaunch"}) check(alias, "true", true, true);
        check("Launch", "true", true, false);
        check("Launch", "true", true, false, false);  // a replacement screen resumes the original run
        check("Launch", null, true, true, true);
        check("Launch", true, true, false);
        check("Launch", false, true, true);
        check("Launch", 1, true, true);
        check("Open", true, true, true);
        check("Launch", null, true, true);
        assert failures.isEmpty() : failures;
    }
}
"""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'Screen.java'
            path.write_text(src)
            subprocess.run(['javac', '-d', d, str(path)], check=True)
            subprocess.run(['java', '-ea', '-cp', d, 'Screen'], check=True)

    def test_wait_timeout_still_returns_home(self):
        src = (SRC / 'ProgramLaunch.java').read_text()
        wait = src[src.index('private void waitForEnd()'):src.index('private boolean memoryBack()')]
        self.assertRegex(wait, r'if \(waited > GIVE_UP_MS\) \{[^}]*home\(\); return;')
        self.assertNotIn('RETURN_TO_FRONTEND', wait)

    def test_home_stays_behind_a_game_started_meanwhile(self):
        # Android sends the wait's onStop only once the next game's screen has drawn: Home came over a game started 3 s after Stop (Dev 820, 2026-12-25)
        self.assertIn('if (!end || visible && !GameReturn.gameNext(this)) startActivity(to);', (SRC / 'ProgramLaunch.java').read_text(encoding='utf-8'))
        g = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        after = g[g.index('    private void startAfterEnd() {'):]
        self.assertIn('FLAG_ACTIVITY_MULTIPLE_TASK', after[:after.index('\n    }\n')])   # beside the Stop's own wait
        leave = g[g.index('    private void leave() {'):]
        self.assertLess(leave.index('finishing = true'), leave.index('finishAndRemoveTask()'))   # a start in the process that ends waits for a new one

    def test_memory_is_back_before_another_screen_shows(self):
        # Home, or the Thor's lower-screen home app, shown while the game still held 8 to 10 GB made Android close apps (Cocoon, 2026-12-23): both screens stay
        # covered from the launcher's process, the lower one first (the last start gets the keys), and only then does the game's own cover go
        g = (SRC / 'GameActivity.java').read_text(encoding='utf-8')
        for start, stop, call in (('    void end() {', '    void stop() {', 'backToHome();'), ('    boolean handOver(', '    private void leave() {', 'startActivity(next);')):
            part = g[g.index(start):]; part = part[:part.index(stop)]
            order = [part.index(x) for x in ('ThorLowerScreen.coverEnd(this);', call, 'ThorLowerScreen.release(this);', 'leave();')]
            self.assertEqual(order, sorted(order), start)
        m = MANIFEST.read_text()
        for name in ('ProgramLaunch', 'LowerEnd'):
            act = re.search(r'<activity\s[^>]*android:name="\.%s"[^>]*>' % name, m).group(0)
            self.assertNotIn('android:process', act)   # outlives the game's process
            self.assertIn('android:excludeFromRecents="true"', act)
        # the lower screen's own call stays the one that gives the game's screen the focus back: moveTaskToFront left the lower screen focused with no window (aw42)
        self.assertIn('.moveToFront()', (SRC / 'ThorLowerScreen.java').read_text(encoding='utf-8'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ResumedBeforeStart(unittest.TestCase):
    # onResume returns before Native.lifecycle(3) while the game has not started (the readiness check of a first start after an install comes first). The host then never
    # learned the screen was resumed, and the first Pause > Continue left the game OutOfFocus for good (input_android.c suspend_apply: InFocus only when resumed):
    # Ocarina of Time stopped its frames at a loading screen and waited for focus that never came. hostSetup, which every start and attach runs, sends it
    def test_host_setup_tells_the_host_it_is_resumed(self):
        t = (SRC / 'GameActivity.java').read_text()
        on_resume = t[t.index('protected void onResume()'):]
        self.assertLess(on_resume.index('if (!started) return;'), on_resume.index('Native.lifecycle(3)'), 'onResume no longer returns before lifecycle(3): this test is out of date')
        setup = t[t.index('private void hostSetup()'):]
        setup = setup[:setup.index('\n    }\n')]
        self.assertIn('if (resumedNow) Native.lifecycle(3);', setup)
        self.assertLess(setup.index('if (resumedNow) Native.lifecycle(3);'), setup.index('Native.motionStart()'))

    def test_leave_during_shader_check(self):
        """Complete the shader callback on either side of the return. Count native starts and audio setup at their call sites."""
        g = (SRC / 'GameActivity.java').read_text()
        setup = (SRC / 'GpuSetup.java').read_text()
        callback = setup[setup.index('layerReady = true;'):setup.index('});', setup.index('layerReady = true;'))]
        start = g[g.index('void start() {'):g.index('String id = getIntent()', g.index('void start() {'))]
        launched = g[g.index('\n', g.index('if (r != 0) throw', g.index('int r = Native.start('))):g.index('devices.startRumble(id);')]
        ready = g[g.index('started = true;', g.index('int r = Native.start(')):g.index('hostSetup();', g.index('int r = Native.start('))]
        audio = (SRC / 'GameAudio.java').read_text()
        focus = audio[audio.index('    void resumeFocus()'):audio.index('    void release()')]
        events = g[g.index('@Override protected void onStart()'):g.index('@Override public void onConfigurationChanged(')]
        src = '''
class Activity {
    protected void onStart() {} protected void onStop() {} protected void onPause() {} protected void onResume() {}
}
class Screen extends Activity {
    boolean started, stopped, paused, hostInBackground, layerReady, startPending, awaitingHelper, destroyed, changing, finishing, noPause;
    Screen act = this, gpu = this;
    boolean layerReady() { return layerReady; }
    boolean awaitingHelper() { return awaitingHelper; }
    int starts, audioSetups, lastWindowPresent;
    Object focus, audioMode;
    Screen controls = this, pausedView = this, audio, devices = this, sound = this;
    AudioFocus focusState = new AudioFocus();
    static class Native {
        static String events = "";
        static void lifecycle(int n) { events += n; }
        static void motionStart() {} static void motionStop() {} static void audioVolume(int g) {}
        static void motionRotation(int r) {} static void audioInterrupt(boolean b) {} static void note(String s) {}
    }
    static class Prefs {
        static boolean pause;
        static boolean pauseOnReturn(Screen a, String id) { return pause; }
        static int volume(Screen a, String id) { return 0; }
    }
    static class AppVolume { static int gain(int n) { return n; } }
    static class GameHold { static void start(Screen s) {} static void stop() {} }
    static class GameReturn { static void homeInRecents(Screen s, boolean b) {} }
    static class GameUpscaler { static void shown(Screen s, String id) {} }
    static class ThorLowerScreen { static void release(Screen s) {} }
    static class WebPage { static void running(boolean b) {} }
    static class View { static int VISIBLE = 1; }
    boolean isDestroyed() { return destroyed; } boolean isFinishing() { return finishing; }
    boolean isChangingConfigurations() { return changing; } boolean editing() { return false; }
    boolean getBooleanExtra(String k, boolean d) { return noPause; }
    Screen getDisplay() { return this; } int getRotation() { return 0; } Screen getIntent() { return this; }
    boolean requestFocus() { Native.events += "focus"; focusState.requested(true); return true; } int getMode() { return 0; }
    String titleId() { return ""; } void trackPlayTime(boolean b) {} void updatePlayTime() {}
    void lowerScreen() { Native.events += "cover"; }
    void resumeMotion() {} void pauseMotion() {} void setVisibility(int n) { Native.events += "view"; }
    void hostSetup() { audioSetups++; if (resumedNow) Native.lifecycle(3); }
    void complete() {
        ''' + callback + '''
    }
    ''' + start + '''
        starts++;
        ''' + launched + ready + '''
        hostSetup();
    }
    ''' + focus + events + '''
    void show() { onStart(); onResume(); }
    void leave() { onPause(); onStop(); }
    public static void main(String[] args) {
        Screen normal = new Screen(); normal.show(); normal.complete();
        assert normal.starts == 1 && normal.audioSetups == 1 && !normal.paused;
        normal.audio = normal; normal.focus = normal;
        normal.leave();
        assert normal.focusState.changed(AudioFocus.LOSS, false);
        Native.events = ""; normal.show();
        assert Native.events.equals("focuscover23") : Native.events;
        normal.leave(); Native.events = ""; normal.show();
        assert Native.events.equals("cover23") : Native.events;
        Native.events = ""; normal.onPause(); normal.onResume();
        assert Native.events.equals("03") : Native.events;
        for (int mode = 0; mode < 4; mode++) for (boolean early : new boolean[]{true, false}) {
            Screen s = new Screen(); Prefs.pause = mode != 1; s.noPause = mode == 2; s.changing = mode == 3;
            Native.events = "";
            s.show(); s.leave();
            if (early) s.complete();
            assert s.starts == 0 && s.audioSetups == 0 : "while stopped: starts=" + s.starts + " audio=" + s.audioSetups;
            s.show();
            if (!early) s.complete();
            assert s.starts == 1 && s.audioSetups == 1;
            assert Native.events.equals(mode == 0 ? "4view3" : "3") && s.paused == (mode == 0) : Native.events;
            s.leave(); s.show(); assert s.starts == 1;
        }
        Screen shade = new Screen(); Prefs.pause = true; shade.show(); shade.onPause(); shade.complete();
        assert shade.starts == 0; shade.onResume(); assert shade.starts == 1 && !shade.paused;
        Screen gone = new Screen(); gone.show(); gone.leave(); gone.complete(); gone.finishing = true; gone.show();
        assert gone.starts == 0;
    }
}
'''
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'Screen.java'
            p.write_text('package dev.nxnative.android;\n' + src)
            subprocess.run(['javac', '-d', d, p, SRC / 'AudioFocus.java'], check=True)
            subprocess.run(['java', '-ea', '-cp', d, 'dev.nxnative.android.Screen'], check=True)

    def test_continue_gives_focus_only_when_resumed(self):   # the host rule the fix relies on
        t = (REPO / 'dm/host/android/input_android.c').read_text()
        self.assertIn('if (g_resumed) dm_focus_set(1);', t)
        self.assertIn('case 3: g_resumed = 1;', t)


class Guard(unittest.TestCase):
    def test_run_guard(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-d', d, str(SRC / 'RunGuard.java'), str(TEST)], check=True, capture_output=True, text=True)
            r = subprocess.run(['java', '-cp', d, 'dev.nxnative.android.RunGuardJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)


if __name__ == '__main__':
    unittest.main()
