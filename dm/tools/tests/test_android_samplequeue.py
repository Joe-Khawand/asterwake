"""The launcher's queue of sampled-keep checks (android/SHADERS.md "Sampled keep"; SampleQueue.java with android/app/src/jvmtest's SampleQueueJvmTest) and how Ondevice, LayerService and
MainActivity use it: one check at a time, a card for each, Play takes the lead, the phone is calm, no check starts in the app's first seconds. The JVM part is skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
import launcher_src

REPO = Path(__file__).resolve().parents[3]
J = launcher_src.APP
SRC = J / 'main/java/dev/nxnative/android/SampleQueue.java'
TEST = J / 'jvmtest/java/dev/nxnative/android/SampleQueueJvmTest.java'


def text(rel): return launcher_src.path(rel).read_text(encoding='utf-8')


class Wiring(unittest.TestCase):
    def test_the_queue_has_no_android_classes(self):
        self.assertNotRegex(SRC.read_text(encoding='utf-8'), r'import android\.')

    def test_ondevice_queues_instead_of_firing_every_card(self):
        o = text('android/app/src/ondevice/java/dev/nxnative/android/Ondevice.java')
        self.assertNotIn('sampleTried', o)                 # the old per-process set that marked a pack tried when the lock was busy
        self.assertIn('SampleQueue', o)
        self.assertIn('SampleQueue.holdReason', o)         # one gate: game, packer, settle time, calm, cooling
        self.assertIn('LayerWatch.checkPause(c, false, false)', o)
        self.assertIn('static void playTakesLead', o)
        self.assertIn('static void sampleSkip', o)
        self.assertIn('EXTRA_STOP', o)

    def test_play_takes_the_lead(self):
        m = text('android/app/src/main/java/dev/nxnative/android/StartGame.java')
        start = m[m.index('private void start(Game g, Game artCard)'):]
        self.assertIn('Ondevice.playTakesLead', start[:400])

    def test_the_service_stops_a_check_and_says_why_it_refused(self):
        s = text('android/app/src/ondevice/java/dev/nxnative/android/LayerService.java')
        self.assertIn('EXTRA_STOP', s)
        self.assertIn('e.interrupt()', s)
        self.assertIn('REFUSED', s)

    def test_the_check_runs_in_the_foreground(self):
        """A plain started service is stopped a minute after the app leaves the screen ("Stopping service due to app idle") and the :pack process is frozen mid-check,
        holding the packer's lock (2026-11-16 phone test): the check is a dataSync foreground service, and a refused start never ends the service under a running thread"""
        o = text('android/app/src/ondevice/java/dev/nxnative/android/Ondevice.java')
        start = o[o.index('private static void startSample'):]
        self.assertIn('c.startForegroundService(i)', start[:1800])
        self.assertNotIn('c.startService(i)', start[:1800])
        m = text('android/app/src/ondevice/AndroidManifest.xml')
        svc = m[m.index('android:name=".LayerService"'):]
        self.assertIn('android:foregroundServiceType="dataSync"', svc[:200])
        s = text('android/app/src/ondevice/java/dev/nxnative/android/LayerService.java')
        self.assertIn('FOREGROUND_SERVICE_TYPE_DATA_SYNC', s)
        self.assertIn('public void onTimeout(int startId, int fgsType)', s)
        on = s[s.index('public int onStartCommand'):s.index('private void end(int startId)')]
        self.assertLess(on.index('foreground()'), on.index('LayerWatch.pauseReason'))   # answered before any refusal
        self.assertNotRegex(on, r'(?<![.\w])stopSelf\(startId\); return START_NOT_STICKY')   # refusals go through end(), which leaves a running thread's service alone
        self.assertIn('stopSelf();   // (not stopSelf(startId)', on)

    def test_the_card_words_name_no_old_library(self):
        for name in ('SampleQueue', 'PrepareText', 'MainActivity', 'GameChecks', 'GameGrid', 'StartGame', 'AddGames',
                     'GameFilesPage', 'SettingsPage', 'HomeDock', 'NxConvertUi'):
            rel = f'android/app/src/main/java/dev/nxnative/android/{name}.java'
            for ln in text(rel).splitlines():
                for lit in re.findall(r'"(?:[^"\\]|\\.)*"', ln.split('//')[0]):   # string literals only, not comments
                    if re.search(r'(older|old) librar', lit): self.fail(f'{rel}: {lit}')

    def test_the_python_side_writes_progress_and_stops_without_a_verdict(self):
        p = text('dm/gfx/tools/shader_sample.py')
        self.assertIn("PROGRESS_FILE = 'progress.json'", p)
        self.assertIn('EXIT_STOPPED', p)

    def test_the_service_rechecks_the_sample_budget(self):
        """The worker rechecks before starting and while a sample runs, even if the launcher goes away."""
        s = text('android/app/src/ondevice/java/dev/nxnative/android/LayerService.java')
        self.assertIn('isSample || idle ? LayerWatch.checkPause(this, idle, false)', s)
        self.assertIn('LayerWatch.checkPause(this, idle, true)', s)
        self.assertIn('watch = watchCheck(idle)', s)
        self.assertNotIn('newWakeLock(', s)

    def test_known_transitions_need_no_check(self):
        """A candidate whose older library's VK chain is a row of vka_known_transitions.tsv for this chain is kept with no check and no card (Ondevice.knownKeep before the line);
        the APK carries the rows for its own chain (NX_KNOWN_FROM)"""
        g = text('android/app/build.gradle')
        self.assertIn("'NX_KNOWN_FROM'", g); self.assertIn('vka_known_transitions.tsv', g)
        o = text('android/app/src/ondevice/java/dev/nxnative/android/Ondevice.java')
        keep = o[o.index('static boolean sampledKeep'):]
        self.assertLess(keep.index('knownKeep(c, packDir, old)'), keep.index('SAMPLES.enqueue(key)'))
        self.assertIn('ShaderLibs.knownKeep(packDir, old, BuildConfig.NX_DMSH_VK_CHAIN, BuildConfig.NX_DMSH_VK_ABI, BuildConfig.NX_DMSH_CHAIN, BuildConfig.NX_KNOWN_FROM', o)
        self.assertTrue((REPO / 'dm/gfx/vk_android/vka_known_transitions.tsv').is_file())

    def test_library_version_matches_header(self):
        chain = re.search(r'DMSH_VK_CHAIN "([0-9a-f]{12})"', text('dm/gfx/nvn/dmsh_chain_vk.h')).group(1)
        r = subprocess.run(['python3', str(REPO / 'dm/gfx/tools/vk_android_build.py'), '--version'], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), chain)

    def test_skip_backoff_and_resume_outlive_the_process(self):
        """A Skip and a check given up are recorded on disk (not queued again for 7 days or until the APK or tools change); an interrupted check waits BACKOFF_MS before the
        line starts it again and resumes from its translations; a verdict removes the work folder"""
        o = text('android/app/src/ondevice/java/dev/nxnative/android/Ondevice.java')
        skip = o[o.index('static void sampleSkip'):]
        self.assertIn('recordSkip(packDir, SampleQueue.SKIPPED)', skip[:300])
        keep = o[o.index('static boolean sampledKeep'):]
        self.assertIn('SampleQueue.skipped(packDir, BuildConfig.NX_DMSH_VK_CHAIN', keep[:2400])
        self.assertEqual(o.count('recordSkip(it.pack, SampleQueue.FAILED)'), 2, 'both ways a start fails')
        step = o[o.index('private static void sampleStep'):]
        self.assertIn('SAMPLES.startNext(k ->', step[:2600]); self.assertIn('SampleQueue.backoffLeft(SampleQueue.interruptedAt(', step[:2600])
        self.assertIn('SampleQueue.runningText(p, sampleResuming)', o)
        s = text('android/app/src/ondevice/java/dev/nxnative/android/LayerService.java')
        self.assertIn('deleteTree(work)', s)
        p = text('dm/gfx/tools/shader_sample.py')
        for name, val in (('RESUME_FILE', 'resume.json'), ('STOPPED_FILE', 'stopped.json'), ('PROGRESS_FILE', 'progress.json')):
            self.assertIn(f"{name} = '{val}'", p)
        q = SRC.read_text(encoding='utf-8')
        self.assertIn('RESUME = "resume.json", STOPPED = "stopped.json", PROGRESS = "progress.json"', q)
        marker = re.search(r'BUILDING = "([^"]+)"', text('android/app/src/main/java/dev/nxnative/android/LayerPending.java')).group(1)
        self.assertIn(f'MARKER = "{marker}"', q)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Queue(unittest.TestCase):
    def test_check_again_after_skip(self):
        """Run the game page actions and dispatch gate with a candidate and a controlled worker."""
        o = text('android/app/src/ondevice/java/dev/nxnative/android/Ondevice.java')

        def section(start, end):
            first = o.index(start)
            return o[first:o.index(end, first)]

        settings = text('android/app/src/main/java/dev/nxnative/android/GameSettings.java')
        rows = settings[settings.index('\n', settings.index('if (shadersNeeded(')):
                        settings.index('if (Ondevice.verifyText(')]
        tap = re.search(r'v -> \{ (Ondevice.sampleAgain\(.*?;) again.run', settings).group(1)
        source = '''
package dev.nxnative.android;
import java.io.*;
import java.util.*;
class Ondevice {
    static final SampleQueue SAMPLES = new SampleQueue();
    static final Map<String, SampleItem> sampleItems = new HashMap<>();
    static Context sampleCtx;
    static String sampleStopping, sampleHold, verifyRunning;
    static long sampleNotBefore;
    static boolean sampleSeen, playing, building;
    static int starts;

    static class Context {
        Context getApplicationContext() { return this; }
        String getPackageName() { return "test"; }
    }
    static class BuildConfig { static final String VERSION_NAME="1", NX_COMMIT="a", NX_DMSH_VK_CHAIN="v", APPLICATION_ID="test"; }
    static class Profile { static Profile of(String id) { return new Profile(); } }
    static class CopyPlan { static String otherApp(String p, String app) { return null; } }
    static class Pack {
        static File sampledKeepCandidate(File p, String id, String env) { return p; }
        static boolean shadersKnownStale(File p, String id) { return false; }
        static boolean shaderLayerFills(File p, String id, String env) { return true; }
    }
    static class NxPlayback { static boolean canPrepare(Context a, String id, File dump) { return true; } }
    static class Game { String gameDir="pack", packDir="pack", titleId="a"; }
    static Runnable retry;
    static boolean layerRow;
    static void shaderCheckSkippedRow(Context a, Object content, Game g, Runnable again) {
        retry = () -> { ''' + tap + ''' };
    }
    static void shadersOnDemandRow(Context a, Object content, Game g, Runnable again) { layerRow = true; }
    static void showRows(Context a, Object content, Game g, Runnable again) {
        ''' + rows + '''
    }
    static class Prefs { static String layerEnv(Context c, String id) { return ""; } }
    static class ShaderLibs {
        static String KNOWN_DIR="known", knownWhy;
        static boolean knownRecover(File p, String v, long t) { return false; }
    }
    static class LayerPending {
        static String selfPackage;
        static boolean building(File work, long now) { return building; }
    }
    static class LayerWatch { static String checkPause(Context c, boolean a, boolean b) { return null; } }
    static class SystemClock {
        static long elapsedRealtime() { return 60000; }
        static long uptimeMillis() { return 60000; }
    }
    static boolean isDump(File f) { return f.isDirectory(); }
    static boolean knownKeep(Context c, File p, File old) { return false; }
    static boolean busyNow() { return false; }
    static class ExitWatch { static boolean gameRunning(Context c) { return playing; } }
    static String holdText(String why) { return why; }
    static void samplePump(Context c) { sampleStep(c); }
    static boolean sampleAlive(SampleItem it) { return building; }
    static void sampleEnded(Context c, String k, SampleItem it) { SAMPLES.ended(k); }
    static void stopSample(Context c, String k) { sampleStopping = k; }
    static void startSample(Context c, String k, SampleItem it, File old) { starts++; }
    static void log(String tag, String text) {}
''' + section('private static final class SampleItem', 'static boolean sampling(') + section(
            'private static SampleQueue.Progress sampleProgress', 'private static final java.util.Set<String> knownRunning'
        ).replace('android.util.Log.i', 'log') + section(
            'private static void sampleStep(', 'private static boolean busyNow('
        ).replace('android.os.Process.getStartUptimeMillis()', '0') + section(
            'static boolean sampleSkipHolds(', 'static void sampleSkip('
        ) + section('static void sampleSkip(', '\n    }') + '''
    }

    public static void main(String[] args) throws Exception {
        Context c = new Context();
        File p = new File("pack"), other = new File("other");
        String k = p.getPath();
        new File(p, "shaders").mkdirs();
        new File(other, "shaders").mkdirs();
        SAMPLES.pause();
        assert sampledKeep(c, p, p, "a");
        sampleSkip(c, p);
        sampleSkip(c, other);
        assert sampleSkipHolds(p) && !sampledKeep(c, p, p, "a");
        showRows(c, null, new Game(), null);
        assert retry != null && layerRow : "Check again hidden by the layer row";
        retry.run();
        retry.run();
        assert SAMPLES.order().equals(Collections.singletonList(k)) : "Check again dropped the skipped pack";
        assert !sampleSkipHolds(p) && SAMPLES.paused() && starts == 0;
        assert sampleSkipHolds(other) && !sampledKeep(c, other, other, "b");
        SAMPLES.resume();
        playing = true;
        sampleStep(c);
        assert starts == 0;
        playing = false;
        sampleStep(c);
        assert starts == 1 && SAMPLES.isRunning(k);
        building = true;
        sampleSkip(c, p);
        sampleAgain(c, p, p, "a");
        assert SAMPLES.ahead(k) == 0 && starts == 1 : "lost retry while stopping";
        File resume = new File(sampleWork(p), SampleQueue.RESUME);
        resume.getParentFile().mkdirs();
        assert resume.createNewFile();
        building = false;
        sampleStep(c);
        assert starts == 1 && SAMPLES.ahead(k) == 0 : "retry ignored interruption backoff";
        assert resume.setLastModified(System.currentTimeMillis() - SampleQueue.BACKOFF_MS - 1000);
        sampleStep(c);
        assert starts == 2 && SAMPLES.isRunning(k);
        for (int i = 1; i <= SampleQueue.MAX_START_FAILURES; i++) {
            boolean failed = SAMPLES.startFailed(k, true);
            assert failed == (i == SampleQueue.MAX_START_FAILURES);
            if (failed) recordSkip(p, SampleQueue.FAILED);
            sampleStep(c);
        }
        assert !sampledKeep(c, p, p, "a") && sampleSkipHolds(p);
        sampleAgain(c, new File("gone"), p, "a");
        assert sampleSkipHolds(p) && !SAMPLES.any() : "invalid game lost its skip";
        sampleAgain(c, p, p, "a");
        assert SAMPLES.isRunning(k) && !SAMPLES.startFailed(k, true) : "no fresh retry budget";
        sampleStep(c);
        sampleStep(c);
        assert SAMPLES.tried(k);
        retry.run();
        assert !SAMPLES.any() && !sampledKeep(c, p, p, "a") : "stale callback retried a verdict";
    }
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            java = Path(tmp) / 'Check.java'
            java.write_text(source)
            for cmd in (['javac', '-d', tmp, java, SRC], ['java', '-ea', '-cp', tmp, 'dev.nxnative.android.Ondevice']):
                result = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_rules(self):
        tmp = Path(tempfile.mkdtemp(prefix='samplequeue_'))
        try:
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', str(tmp), str(SRC), str(TEST)], check=True, capture_output=True, text=True)
            r = subprocess.run(['java', '-Dstdout.encoding=UTF-8', '-cp', str(tmp), 'dev.nxnative.android.SampleQueueJvmTest'], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')
        finally: shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
