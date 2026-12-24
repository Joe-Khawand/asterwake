package dev.nxnative.android;

/** HomeWork on the JVM (dm/tools/tests/test_android_homework.py) */
public final class HomeWorkJvmTest {
    private static int checks;

    private static void check(boolean ok, String what) {
        checks++;
        if (!ok) throw new AssertionError(what);
    }

    public static void main(String[] args) {
        int[] active = {Ondevice.TILE_RUNNING, Ondevice.TILE_PAUSED, Ondevice.TILE_QUEUED, Ondevice.TILE_FAILED};
        for (boolean plays : new boolean[] {false, true}) for (int state : active) {
            check(HomeWork.lists(plays, true, -1, false), "a game whose job Home tells of is on the page: state " + state + ", plays " + plays);
            for (boolean asks : new boolean[] {false, true}) {
                boolean promises = HomeWork.says(state, plays, asks).name().endsWith("_PLAY");
                check(promises == (plays && !asks && state != Ondevice.TILE_FAILED), "\"You can play now\" exactly when Play starts it: state " + state + ", plays " + plays + ", asks " + asks);
            }
        }
        check(HomeWork.says(Ondevice.TILE_RUNNING, true, true) == HomeWork.Says.UPDATING, "an update that Play would ask about");
        check(HomeWork.says(Ondevice.TILE_RUNNING, false, true) == HomeWork.Says.GETTING_READY, "a first preparation");
        check(HomeWork.lists(true, false, 0, false), "an update that waits in the queue");
        check(HomeWork.lists(true, false, -1, true), "an update that waits for another game's job");
        check(HomeWork.lists(false, false, -1, false), "a game that needs preparing");
        check(!HomeWork.lists(true, false, -1, false), "a finished game");
        System.out.println("ok " + checks);
    }
}
