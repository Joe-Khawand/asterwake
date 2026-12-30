package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;

/** The kept choices for the on-screen controls (TouchControls), for every game and for one */
final class TouchMode {
    private TouchMode() {}

    static final int MODE_AUTO = 0, MODE_ON = 1, MODE_OFF = 2;

    static final String[] MODE_NAMES = {"Auto", "On", "Off"};

    /** The "On-screen controls" setting, kept for every game: Auto (hidden while a gamepad is connected), On or Off */
    static int mode(Context c) { int m = Prefs.open(c, "touch_controls").getInt("mode", MODE_AUTO); return m >= 0 && m < MODE_NAMES.length ? m : MODE_AUTO; }

    static void mode(Context c, int m) { Prefs.open(c, "touch_controls").edit().putInt("mode", m).commit(); }

    /** A game's own mode if it has one, else the main screen's (key mode@<title ID>, same file) */
    static int mode(Context c, String titleId) {
        int m = Prefs.open(c, "touch_controls").getInt(Prefs.gameKey("mode", titleId), mode(c));
        return m >= 0 && m < MODE_NAMES.length ? m : mode(c);
    }

    static boolean ownMode(Context c, String titleId) { return Prefs.open(c, "touch_controls").contains(Prefs.gameKey("mode", titleId)); }

    /** null: back to the default */
    static void mode(Context c, String titleId, Integer m) {
        android.content.SharedPreferences.Editor e = Prefs.open(c, "touch_controls").edit();
        if (m == null) e.remove(Prefs.gameKey("mode", titleId)); else e.putInt(Prefs.gameKey("mode", titleId), m);
        e.commit();
    }

    /** Settings › Show / hide button: the small button at the top centre that shows or hides the controls (on by default), for every game */
    static boolean toggleButton(Context c) { return Prefs.open(c, "touch_controls").getBoolean("button", true); }

    static void toggleButton(Context c, boolean on) { Prefs.open(c, "touch_controls").edit().putBoolean("button", on).commit(); }
}
