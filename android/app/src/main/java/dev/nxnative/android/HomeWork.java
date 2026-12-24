package dev.nxnative.android;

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
