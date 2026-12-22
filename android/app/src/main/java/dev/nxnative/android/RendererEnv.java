package dev.nxnative.android;

import android.content.Context;
import java.io.File;
import java.util.ArrayList;
import java.util.List;

/**
 * A game's settings that reach its shaders and pipelines, read in one place: its start (GameActivity) and the pass that builds them before play (GpuPrepareService) must
 * agree, or play never finds what was built. The renderer compares them too (vka_buildset.h) and says so in the log.
 */
final class RendererEnv {
    private RendererEnv() {}

    /** The Game settings, with the profile's options */
    static void settings(Context c, String id, List<String> env) {
        Profile prof = Profile.of(id);
        if (prof != null) {
            if (prof.vegetationDetail && !Prefs.fullVegetation(c, id)) env.add("DM_VK_VEGETATION=0");
            List<String> options = prof.optionsEnv(optEnv -> Prefs.gameOption(c, id, optEnv));
            if (options.contains("DM_VK_OCCLUSION=0") && GpuDriver.turnip8xx(c, GpuDriver.selected(c, id)))
                Readiness.keepOcclusionCounts(options);
            env.addAll(options);
        }
        if (Prefs.instancedDraws(c, id)) env.add("DM_VK_INSTANCE=1");   // Game settings › Instanced draws
        if (Prefs.classicPasses(c, id)) env.add("DM_VK_CLASSIC_RP=1");   // Game settings › Classic render passes
        if (Prefs.skipLayersGame(id) && Prefs.skipLayers(c, id)) env.add("DM_VK_SKIP_FS=" + Prefs.skipLayersKeys(id));   // Game settings › Skip hidden layers
        if (Prefs.fp16(c, id)) { env.add("TU_DEBUG=fp16"); env.add("FD_MESA_DEBUG=fp16"); }   // Game settings › Fast FP16 shader math
    }

    /** The player's own lines, the later one wins: Advanced, env.txt, the game's own lines, env-<title ID>.txt. A file that cannot be read gives none (the start logs why) */
    static List<String> lines(Context c, String id) {
        File files = c.getExternalFilesDir(null);
        List<String> out = new ArrayList<>(AdvancedSettings.lines(c, id, GameActivity.PROTECTED));
        out.addAll(GameActivity.quietEnv(new File(files, "env.txt")));
        out.addAll(GameActivity.envLines(Prefs.gameEnv(c, id)));
        out.addAll(GameActivity.quietEnv(new File(files, "env-" + id + ".txt")));
        return out;
    }

    /** What the pass before play takes of both: the renderer's and the driver's variables */
    static List<String> forPass(Context c, String id) {
        List<String> all = new ArrayList<>(), out = new ArrayList<>();
        settings(c, id, all);
        all.addAll(lines(c, id));
        for (String line : all) if (line.startsWith("DM_VK_") || line.startsWith("TU_DEBUG=") || line.startsWith("FD_MESA_DEBUG=")) out.add(line);
        return out;
    }
}
