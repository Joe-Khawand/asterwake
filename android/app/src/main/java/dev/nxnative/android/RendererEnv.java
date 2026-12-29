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
        if (partsByDefault(c, id)) { env.add("DM_VK_PARTS=1"); env.add("DM_VK_CLIP_CONTROL=1"); }   // (without depth clip control: two versions of a vertex shader)
        if (partsByDefault(c, id) && Readiness.turnip(facts(c, id), bundled(c, id))) env.add("DM_VK_VIN_RAW=1");   // right only where vertex fetch goes by the format alone
        String tu = Readiness.tuDebug(Prefs.fp16(c, id), Prefs.driverFeatures(c, id));   // Game settings › Fast FP16 shader math, GPU driver features
        if (!tu.isEmpty()) env.add(tu);
        if (Prefs.fp16(c, id)) env.add("FD_MESA_DEBUG=fp16");
    }

    /**
     * Both shader parts of every pair in the game's files are made before its first play, and a vertex shader has one version for every depth range and vertex format, so
     * they are the ones play asks for. With every driver that can make and join them (Readiness.shaderParts). A line of the player's wins
     */
    static boolean partsByDefault(Context c, String id) {
        return Readiness.shaderParts(facts(c, id), bundled(c, id));
    }

    private static String folder(Context c, String id) {
        GpuDriver.Info driver = GpuDriver.selected(c, id);
        return driver == null ? GpuDriver.SYSTEM : driver.dir.getName();
    }

    private static boolean bundled(Context c, String id) { return ThorProfile.DRIVER.equals(folder(c, id)); }

    /** What the game's driver reported at its last readiness check: empty before its first start, whose pass runs again once it is known */
    private static java.util.Map<String, String> facts(Context c, String id) { return Prefs.facts(c, folder(c, id)); }

    /** The player's own lines, the later one wins: Advanced, env.txt, the game's own lines, env-<title ID>.txt. A file that cannot be read gives none (the start logs why) */
    static List<String> lines(Context c, String id) {
        List<String> out = new ArrayList<>(AdvancedSettings.lines(c, id, GameActivity.PROTECTED));
        out.addAll(extraLines(c, id));
        return out;
    }

    /** The lines after Advanced, also read when checking a single switch without walking the whole Advanced table. */
    static List<String> extraLines(Context c, String id) {
        File files = c.getExternalFilesDir(null);
        List<String> out = new ArrayList<>();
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
