package dev.nxnative.android;

import java.util.Locale;

/**
 * PackService's automatic pause (ONDEVICE.md "The service and the screen"), with no Android classes so PackPolicyJvmTest runs it:
 * <ul>
 * <li>battery below 20 % and not charging: the job waits (the card says battery, never heat);</li>
 * <li>one of this app's games runs: the job waits ("play") and goes on when the game ends, so the game has the memory; Android ending the job's process while a game runs
 *     does not count toward the step's failure ({@link #killCounts});</li>
 * <li>the player chose Only while charging and the phone is not on a charger: the job waits ("charger"), and goes on by itself once it is;</li>
 * <li>from SEVERE the job waits for LIGHT or ten minutes at MODERATE. A missing reading lets it run.</li>
 * </ul>
 */
final class PackPolicy {
    private PackPolicy() {}

    private static final int STALE_CODE = 3;   // pack_android.py StaleCode.exit_code
    static final int STALE_SURVEY = 4;   // split_android.py or pack_android.py

    static boolean retryRewrite(String step, boolean generated, int code, boolean retried) {
        if (retried) return false;
        if (step.equals("pack")) return code == STALE_CODE || code == STALE_SURVEY;
        return generated && step.equals("split") && code == STALE_SURVEY;
    }

    /** Android 15+ checks the foreground state of the process hosting the dataSync service. A previous failed Resume may have replaced timeout with refused. */
    static boolean resumeInPack(int sdk, boolean automatic, String state, String reason) {
        return sdk >= 35 && !automatic && "paused".equals(state) && ("timeout".equals(reason) || "refused".equals(reason));
    }

    /** Whether a charging job may go on with it (ChargingPrepare): the limit stopped it, or Android ended the process while such a job ran it */
    static boolean goOnInJob(int sdk, String state, String reason) {
        return sdk >= 35 && "running".equals(state) || resumeInPack(sdk, false, state, reason);
    }

    /** A timeout or storage stop clears the active slot. Its explicit Resume stays ahead of the waiting jobs. */
    static boolean queueManual(boolean busy, boolean waiting, String active, String requested, String resuming) {
        if (busy) return true;
        if (active != null) return !requested.equals(active);   // interrupted, even if nothing else waits yet
        return waiting && !requested.equals(resuming);
    }

    /** Whether an update that starts by itself waits in the line: something runs, waits, or was cut off and goes on first */
    static boolean queueAutomatic(boolean busy, boolean waiting, String active, String requested) {
        return !requested.equals(active) && (busy || waiting || active != null);
    }

    /** PowerManager.THERMAL_STATUS_* (API 29) */
    static final int NONE = 0, LIGHT = 1, MODERATE = 2, SEVERE = 3, CRITICAL = 4, EMERGENCY = 5, SHUTDOWN = 6;
    static final int BATTERY_MIN = 20;

    /** Zero runs. After severe heat the ten minutes start at the first moderate reading, even during another wait. */
    static long coolUntil(int thermal, long until, long now) {
        if (thermal >= SEVERE) return Long.MAX_VALUE;
        if (thermal != MODERATE || now >= until) return 0;
        return until == Long.MAX_VALUE ? now + 600_000 : until;
    }

    static String reason(int batteryPct, boolean charging, boolean cooling, boolean gameRunning, boolean onlyCharging) {
        return batteryPct < BATTERY_MIN && !charging ? "battery" : gameRunning ? "play" : onlyCharging && !charging ? "charger" : cooling ? "thermal" : null;
    }

    /** Whether the job waits for something that ends by itself, so it comes back after Android ended its process */
    static boolean waits(String reason) { return "battery".equals(reason) || "play".equals(reason) || "charger".equals(reason) || "thermal".equals(reason); }

    /** A step that a game interrupted leaves up to 1.8 GB in this process (Metroid Prime 4's shaders on the Thor; whose it is was not found, Python's own goes back on the Mac), against 50 to 100 MB of one that only waits */
    static final long LEFT_KB = 400 << 10;

    /** Whether the job's process ends itself instead of waiting for the game with that memory: started again (sticky), it waits with little. Before, Android ended it while the game loaded */
    static boolean endsForPlay(String reason, long privateKb, boolean layerRunning) { return "play".equals(reason) && privateKb > LEFT_KB && !layerRunning; }

    /** The process's own memory in kB, also what is in swap: RssAnon + VmSwap of /proc/self/status */
    static long privateKb(Iterable<String> status) {
        long kb = 0;
        for (String l : status) if (l.startsWith("RssAnon:") || l.startsWith("VmSwap:")) kb += Long.parseLong(l.replaceAll("\\D", ""));
        return kb;
    }

    /** Whether Android ending the job's process counts toward the step's failure (PackService.MAX_STARTS): not while a game of this app runs, which is what needs the memory */
    static boolean killCounts(boolean gameRunning) { return !gameRunning; }
    /** Whether an end of the process (ApplicationExitInfo's reason) speaks against the step when Home goes on with it: not one the player or an app update caused */
    static boolean exitCounts(int reason) {
        switch (reason) {
            case 8: case 10: case 11: case 15: case 16: return false;   // PERMISSION_CHANGE, USER_REQUESTED, USER_STOPPED, PACKAGE_STATE_CHANGE, PACKAGE_UPDATED
            default: return true;
        }
    }

    /**
     * Whether a step whose results are kept got further than any run of it before, so that the ends of the process until then no longer count toward its failure: a search
     * or translation of hours may be ended many times and still be finished. left: what the best run before had still to do of this count (-1: this count was never
     * reached). A fiftieth of it is a step further, so a step that ends at about the same place each time still stops
     */
    static boolean further(long left, long done, long total) {
        return total > 0 && done <= total && (left < 0 || left - (total - done) >= Math.max(1, total / 50));
    }

    /** Go on anyway cannot lift a heat pause. */
    static boolean canOverride(String reason, int thermal) { return false; }

    /** The workers a step uses: what it would (wanted), one from SEVERE heat, never fewer than one */
    static int workers(int wanted, int thermal) { return thermal >= SEVERE ? 1 : Math.max(1, wanted); }

    // Settings uses requested=0 for Auto. Leave a CPU for the launcher and system, a GiB
    // above the system reserve for the packer, and budget 512 MiB per shader interpreter.
    static int shaderWorkers(int requested, int cores, long available, long threshold, boolean low, int thermal) {
        if (low || thermal >= SEVERE) return 1;
        int cpu = Math.max(1, cores - 1);
        if (thermal >= MODERATE) cpu = Math.max(1, cpu / 2);
        long room = available - threshold - (1L << 30);
        int limit = (int) Math.max(1L, Math.min(cpu, room / (512L << 20)));
        return requested <= 0 ? limit : Math.min(requested, limit);
    }

    static String thermalName(int s) {
        switch (s) {
            case NONE: return "none";
            case LIGHT: return "light";
            case MODERATE: return "moderate";
            case SEVERE: return "severe";
            case CRITICAL: return "critical";
            case EMERGENCY: return "emergency";
            case SHUTDOWN: return "shutdown";
            default: return "unknown";
        }
    }

    /** The readings behind a decision, for the step's log and the card: "thermal status 3 (severe), headroom 0.62, battery 80 %, charging" */
    static String readings(int batteryPct, boolean charging, int thermal, float headroom) {
        return "thermal status " + thermal + " (" + thermalName(thermal) + "), headroom " + (Float.isNaN(headroom) ? "not known" : String.format(Locale.ROOT, "%.2f", headroom))
                + ", battery " + batteryPct + " %" + (charging ? ", charging" : "");
    }
}
