package dev.nxnative.android;

import android.app.ApplicationExitInfo;
import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;

import java.io.File;
import java.io.IOException;
import java.util.Collections;
import java.util.Map;

/** Only the run log, or the selected Prepare step and its checkpoint. Called off the UI thread. */
final class Reports {
    private Reports() {}

    static boolean enabled() {
        return !BuildConfig.NX_REPORT_URL.isEmpty() && BuildConfig.VERSION_NAME.matches("2\\.\\d{1,3}\\.\\d{1,5}(?:-preview)?");
    }

    private static ReportLog filter(Context c) {
        ReportLog f = new ReportLog();
        for (Users.User u : Users.list(c)) {
            f.hide(u.name);
            String encoded = Users.pct(u.name);
            if (!encoded.equals(u.name)) f.hide(encoded);
            f.hide(u.uid);
        }
        return f;
    }

    private static String build(String id) {
        return id != null && id.matches("[a-fA-F0-9]{16,64}") ? id.substring(0, 16) : "unknown";
    }

    private static String chains() {
        return "dmsh=" + BuildConfig.NX_DMSH_CHAIN + " vk=" + BuildConfig.NX_DMSH_VK_CHAIN
                + " abi=" + BuildConfig.NX_DMSH_VK_ABI;
    }

    /** Capture at start. Never infer these from the installed pack after an update. */
    static String launch(Pack pack, String format, boolean generated) {
        return "run version=" + pack.version + " main=" + build(BuildCheck.builds(pack).get("main"))
                + " program=" + pack.program + " input=" + format + " generated=" + generated
                + " dlc=" + pack.aoc.size() + " " + chains();
    }

    private static String reporter() {
        return "[report] Asterwake " + BuildConfig.VERSION_NAME + " (" + BuildConfig.NX_COMMIT
                + ") code=" + BuildConfig.VERSION_CODE + " engine=" + BuildConfig.NX_PACK_ENGINE + " " + chains()
                + " xlate=" + BuildConfig.NX_XLATE_SOURCE + " cpuCount=" + Runtime.getRuntime().availableProcessors();
    }

    // Use only names bundled with this APK, even if the game runs on the generic host.
    // A generated profile or a player's renamed card can contain a personal filename.
    private static String gameName(String title) {
        for (Profile p : Profile.all()) if (p.titleId.equals(title)) return p.name;
        return title;
    }

    private static ReportData report(Context c, ReportLog f, String title, String what, String log,
                                     String digest, String end, boolean auto) {
        String game = gameName(title);
        String driver = ReportEvidence.driver(log);
        if (driver.isEmpty()) {
            GpuDriver.Info selected = title.isEmpty() ? GpuDriver.selected(c) : GpuDriver.selected(c, title);
            driver = "Current selection: " + (selected == null ? "system" : selected.label());
        }
        return new ReportData(f, title, game, what, log, digest, end, Build.MANUFACTURER + " " + Build.MODEL,
                Build.SOC_MANUFACTURER + " " + Build.SOC_MODEL, Build.VERSION.RELEASE + " (API " + Build.VERSION.SDK_INT + ")",
                driver, (int) Math.round(ReadinessActivity.ramGib(c) * 1024),
                title.isEmpty() ? 0 : Math.max(0, Prefs.playedMs(c, title) / 1000), BuildConfig.VERSION_NAME, auto);
    }

    static ReportData newest(Context c, String title) throws IOException {
        File log = ReportLog.newest(LogProvider.dir(c), title);
        if (log == null) throw new IOException();
        Map<String, String> rec = ExitWatch.read(c);
        if (!log.getName().equals(rec.get("log"))) rec = Collections.emptyMap();
        return game(c, log, rec, null, false);
    }

    static boolean validTitle(String title) {
        return title != null && title.matches("[0-9A-F]{16}");
    }

    // A failed start may precede creation of the run log. Never borrow an older run for that title.
    static ReportData current(Context c, String title, String failure) throws IOException {
        if (!validTitle(title)) throw new IOException();
        Map<String, String> rec = ExitWatch.read(c);
        if (!title.equals(rec.get("title")) || number(rec.get("pid")) != android.os.Process.myPid()) {
            if (failure == null) throw new IOException();
            rec = Collections.singletonMap("title", title);
        }
        return game(c, ExitWatch.logOf(c, rec), rec, null, false, failure);
    }

    static ReportData game(Context c, File log, Map<String, String> rec, ExitWatch.End end, boolean auto) throws IOException {
        return game(c, log, rec, end, auto, null);
    }

    private static ReportData game(Context c, File log, Map<String, String> rec, ExitWatch.End end, boolean auto,
                                   String failure) throws IOException {
        if (log != null && log.getName().length() < 16) throw new IOException();
        String title = log == null ? rec.get("title") : log.getName().substring(0, 16);
        if (!validTitle(title) || !rec.isEmpty() && (!title.equals(rec.get("title"))
                || log != null && !log.getName().equals(rec.get("log")))) throw new IOException();
        ReportLog f = filter(c);
        if (!gameName(title).equals(rec.get("name"))) f.hide(rec.get("name"));
        String run = log == null ? "[report] No run log available" : f.game(LogProvider.dir(c), log, title);
        if (failure != null) run = "[report] Start failed: " + f.field(failure, 1024) + "\n" + run;
        long start = number(rec.get("start"));
        int reason = end == null ? ExitNotice.NONE : end.reason;
        int status = end == null ? 0 : end.status;
        String desc = end == null ? "" : end.desc;
        boolean bg = end != null && end.background;
        if (end == null && start > 0 && number(rec.get("pid")) != android.os.Process.myPid()) {
            ApplicationExitInfo info = ExitWatch.exitInfo(c, (int) number(rec.get("pid")), start - 1000);
            if (info != null) {
                reason = info.getReason();
                status = info.getStatus();
                desc = info.getDescription();
                bg = info.getImportance() > ActivityManager.RunningAppProcessInfo.IMPORTANCE_VISIBLE;
            }
        }
        boolean crash = ReportEvidence.crashed(rec, reason)
                || rec.isEmpty() && (run.contains("CRASH sig=") || run.contains("uncaught exception on thread"));
        if (auto && (!crash || rec.isEmpty())) throw new IOException();
        String state = rec.getOrDefault("state", "unknown");
        String exit = "[report] exit state=" + state + " rc=" + rec.getOrDefault("rc", "-")
                + ReportEvidence.exitDetails(rec)
                + (reason == ExitNotice.NONE ? "" : " androidReason=" + reason + " status=" + status + " background=" + bg)
                + (log != null && start > 0 && log.lastModified() >= start ? " loggedSeconds=" + (log.lastModified() - start) / 1000 : "");
        String text = ReportLog.snapshot(f.clean(reporter() + "\n" + exit) + "\n" + run);
        String summary = ReportEvidence.game(ExitWatch.newDigest(c), title, text, rec, reason, status, desc, bg);
        String label = crash ? "crash" : failure != null ? "start failed" : reason == ExitNotice.ANR ? "ANR"
                : ExitNotice.memoryKill(reason, desc) ? "low memory" : state;
        return report(c, f, title, "game", text, summary, label, auto);
    }

    private static long number(String value) {
        try { return Long.parseLong(value); } catch (NumberFormatException e) { return -1; }
    }

    static ReportData prepare(Context c, Job job) throws IOException {
        ReportLog f = filter(c);
        String title = job.titleId();
        if (!title.matches("[A-F0-9]{16}")) throw new IOException();
        File work = DumpCheck.workOf(job.dump(), title);
        String key = job.buildKey();
        if (key != null && key.matches("[0-9]+-[0-9a-f]{64}") && !work.getName().equals(key)) work = new File(work, key);
        if (!Job.fileOf(work).equals(job.file) || !work.equals(job.work())) throw new IOException();
        String step = job.gpuPhase() ? "gpu" : Job.STEPS[job.current()];
        String end = step + " " + job.state();
        String facts = reporter() + "\n[report] Prepare " + end + " input=" + (Nup.isNup(job.dump()) ? "package" : "folder")
                + " freeWorkMiB=" + (work.getUsableSpace() >> 20) + " freeAppMiB=" + (c.getFilesDir().getUsableSpace() >> 20)
                + "\n" + job.diagnostics();
        // Android can expose the same private storage at /data/user/0 and /data/data.
        // Resolve only the app root. The work folder and every log component must still be link-free.
        File dir = job.dir();
        File root = c.getDataDir();
        if (dir.toPath().startsWith(root.toPath())) {
            dir = root.toPath().toRealPath().resolve(root.toPath().relativize(dir.toPath())).toFile();
        }
        String text = ReportLog.snapshot(f.clean(facts) + f.prepareLogs(dir, step, job.attemptAt()));
        return report(c, f, title, "prepare", text, ReportEvidence.prepare(text), end, false);
    }

    /** Prepare can fail before a job, title ID or step log exists. */
    static ReportData beforeJob(Context c, DumpCheck.Result r, String phase, String message, String detail) throws IOException {
        ReportLog f = filter(c);
        String title = r.titleId != null && r.titleId.matches("[A-F0-9]{16}") ? r.titleId : "";
        String end = phase + " failed";
        String text = ReportLog.snapshot(f.clean(reporter() + "\n[report] Prepare " + end
                + (r.dump == null ? "" : " input=" + (Nup.isNup(r.dump) ? "package" : "folder"))
                + " version=" + r.version + " program=" + r.program + " main=" + build(r.buildIds.get("main"))
                + " dlc=" + r.dlc + " otherBuild=" + r.otherBuild + (r.free == Long.MAX_VALUE ? "" : " freeMiB=" + (r.free >> 20))
                + "\n" + message + (detail == null ? "" : "\n" + detail)));
        return report(c, f, title, "prepare", text, ReportEvidence.prepare(text), end, false);
    }
}
