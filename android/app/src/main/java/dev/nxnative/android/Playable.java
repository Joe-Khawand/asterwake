package dev.nxnative.android;

import android.content.Context;
import java.io.File;
import java.io.IOException;

/** Whether a program of a game can start as it is */
final class Playable {
    private Playable() {}

    /** The pack when title id can start now on it (ready, ProgramLaunch), else null */
    static Pack pack(Context c, File game, String id, File packDir) {
        Pack p;
        try {
            p = Pack.read(packDir);
            if (SaveWork.busy(p.saveId(id))) return null;
            if (!NxPlayback.only(c, id, game) && (Nup.isNup(game) ? p.romfsPath(game) == null : p.romfs(game) == null)) return null;
        } catch (IOException e) {
            return null;
        }
        return PackCheck.blocking(c, p, game) != null || Pack.libraryBlock(packDir, id, Prefs.layerEnv(c, id)) != null ? null : p;
    }
}
