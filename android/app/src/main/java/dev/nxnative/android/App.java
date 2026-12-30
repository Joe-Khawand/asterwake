package dev.nxnative.android;

import android.app.Application;
import android.content.Context;
import android.content.Intent;

/** The app itself, for the parts that know nothing of its screens */
final class App {
    private App() {}

    /** Set first in every process (NxApp); null on the JVM */
    static Application context;

    /** The launcher's screen, by name: icons on players' home screens hold it, so it never changes */
    static final String HOME = "dev.nxnative.android.MainActivity";

    /** The start of one game: pinned shortcuts hold this name, so it never changes */
    static final String FRONTEND = "dev.nxnative.android.FrontendLaunch";

    /** The test app, whose switches adb may write */
    static boolean testApp() { return !BuildConfig.NX_PLAY; }

    static Intent home(Context c) { return new Intent().setClassName(c, HOME); }
}
