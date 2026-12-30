package dev.nxnative.android.library;

import dev.nxnative.android.Native;
import dev.nxnative.android.Pack;
import dev.nxnative.android.Profile;

import java.io.File;
import java.io.IOException;

/** The host libraries (Native) of a game: which pair, and its pack */
public final class GameHost {
    private GameHost() {}

    /** Throws IllegalStateException with a sentence for the user when this APK has no host for the game (Profile), or another game's is loaded */
    public static void load(String titleId) { Native.load(titleId, GameHost::library); }

    private static String library(String titleId) {
        Profile profile = Profile.of(titleId);
        if (profile == null) throw new IllegalStateException(Profile.missing(titleId, null));
        return profile.generated ? Native.GENERIC : titleId;
    }

    /** Validates a shared host's pack against its selected title before GPU readiness or opening a save. */
    public static String configure(Pack pack) throws IOException {
        if (!Native.GENERIC.equals(Native.host())) return null;
        pack.saveId(Native.loaded());
        Profile profile = Profile.forBuild(Native.loaded(), pack.generatedKey());
        if (profile == null || profile.buildKey == null) throw new IOException("the pack does not match an imported build");
        String error = Native.configureGeneric(new File(pack.dir, "game.tsv").getPath(), Native.loaded(), String.join(" ", pack.modules),
                "v" + pack.version + "\t" + String.join("\t", pack.builds));
        if (error != null) throw new IOException(error);
        return profile.buildKey;
    }
}
