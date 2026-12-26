package dev.nxnative.android;

/**
 * One game per :game process, and no :game process without its screen (android/README.md, "The game's task"; docs/reference/threads.md, "Two game instances").
 * The decisions GameActivity takes, without Android, for android/app/src/jvmtest's RunGuardJvmTest.
 * <p>
 * The host starts once per process and cannot be unloaded (Native.load refuses a second title), so a screen created in a process whose host runs another game
 * must show that game and say "stop it first", never load or attach to it as the game it was asked for. And a game screen that goes for good (finished, not
 * recreated for a configuration change) ends its process as Stop does: a host left running without a screen would hold the save's lock, its memory, and the
 * process the next Play lands in.
 */
final class RunGuard {
    private RunGuard() {}

    /** A new game screen asked for want while this process's host runs running (null: no host runs): true when it is another game */
    static boolean otherRunning(boolean hostRunning, String running, String want) {
        return hostRunning && running != null && !running.equals(want);
    }

    /** GameActivity.onDestroy: whether the screen goes for good, so the game's process ends with it (not for a screen Android recreates) */
    static boolean endsProcess(boolean finishing, boolean changingConfigurations) {
        return finishing && !changingConfigurations;
    }

    /** What the host asks for instead of a program's index (hle_oe.c PROGRAM_RESTART, PROGRAM_ENDED) */
    static final int RESTART = -1, ENDED = -2;

    /**
     * The program that starts when program {@code running} asks for {@code asked}, or -1 for none. A program that ended itself gives way to program 0 (the menu
     * that a collection's games come from) only when another program started it ({@code started}): the player's own start of it just ends
     */
    static int nextProgram(int asked, int running, boolean started) {
        if (asked == RESTART) return running;
        if (asked == ENDED) return started && running != 0 ? 0 : -1;
        return asked;
    }

    private static final long AGAIN_MS = 60_000;

    /**
     * Whether a game that asks for a program its file lacks may start again: not when it did so less than a minute ago (last, elapsedRealtime; 0 never), since a game that asks
     * at each start would restart for ever. It ends then
     */
    static boolean startsAgain(long last, long now) { return last <= 0 || now - last >= AGAIN_MS; }

    /** A task of the app with this screen on top belongs to a game started after the one that ended. own: the task of the wait that asks */
    static boolean nextGame(String top, boolean own) {
        return !own && (top.equals("dev.nxnative.android.GameActivity") || top.equals("dev.nxnative.android.ProgramLaunch"));
    }

    /** Free memory that grows by less than this between two looks (ProgramLaunch.MEMORY_POLL_MS apart) has come back */
    private static final long STILL_FREEING = 32L << 20;

    /**
     * Whether the memory of a game's process that is gone is free again: Android takes about half a second to free 9 GB, and a screen shown meanwhile, or the
     * device's home app, was closed for want of memory (the Thor). before: the free bytes at the last look, or -1 at the first; waited: ms since the process went
     */
    static boolean memoryBack(long before, long now, long waited, long limit) {
        return waited >= limit || (before >= 0 && now - before < STILL_FREEING);
    }
}
