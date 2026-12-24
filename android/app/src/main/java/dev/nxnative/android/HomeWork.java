package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;
import java.util.function.IntPredicate;

/** What Home says of a game that something is still done for, and whether its "Getting ready" page lists it. Both from the same facts, so that they agree. */
final class HomeWork {
    enum Says { GETTING_READY, UPDATING, UPDATING_PLAY, PAUSED, UPDATE_PAUSED_PLAY, TURN, UPDATE_TURN_PLAY, OTHER }

    /**
     * @param plays the game can be started now
     * @param job   its job is the running, paused, waiting or failed one
     * @param turn  its place in the queue, or below 0
     * @param update its update waits for another game's job, or its shaders are checked for one
     */
    static boolean lists(boolean plays, boolean job, int turn, boolean update) { return !plays || job || turn >= 0 || update; }

    static final String YOURS = "yours", RECENT = "recent", NEW = "new", READY = "ready", ALL = "all";
    private static final int FEW_GAMES = 6;

    /** Home's pages, in order: with few games only all of them, and in both cases those that are getting ready while there are any. listed: what "Your games" holds */
    static List<String> pages(int games, int listed, int recent, int fresh, int waiting) {
        boolean few = games <= FEW_GAMES;
        List<String> out = new ArrayList<>();
        if (few && listed > 0) out.add(YOURS);
        if (!few && recent > 0) out.add(RECENT);
        if (!few && fresh > 0) out.add(NEW);
        if (waiting > 0) out.add(READY);
        if (!few) out.add(ALL);
        return out;
    }

    /** The page to open: the one the player was on, if it still has the chosen game, else the first that has it, else the first */
    static int opens(List<String> pages, String last, IntPredicate hasChosen) {
        int same = pages.indexOf(last), with = -1;
        for (int i = pages.size() - 1; i >= 0; i--) if (hasChosen.test(i)) with = i;
        if (same >= 0 && (with < 0 || hasChosen.test(same))) return same;
        return Math.max(with, 0);
    }

    /** @param asks Play asks first, as not everything is built (MainActivity.buildsFirst): then nothing may say "You can play now" */
    static Says says(int tileState, boolean plays, boolean asks) {
        boolean now = plays && !asks;
        return switch (tileState) {
            case Ondevice.TILE_RUNNING -> now ? Says.UPDATING_PLAY : plays ? Says.UPDATING : Says.GETTING_READY;
            case Ondevice.TILE_PAUSED -> now ? Says.UPDATE_PAUSED_PLAY : Says.PAUSED;
            case Ondevice.TILE_QUEUED -> now ? Says.UPDATE_TURN_PLAY : Says.TURN;
            default -> Says.OTHER;
        };
    }

    private HomeWork() {}
}
