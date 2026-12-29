package dev.nxnative.android;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Read facts from the actual run. A later change in the launcher must not rewrite its history. */
final class ReportEvidence {
    private ReportEvidence() {}

    /** A few effective launch choices. Last assignment wins. Never dump arbitrary environment values. */
    static String options(List<String> env) {
        Map<String, String> settings = new LinkedHashMap<>();
        for (String entry : env) {
            int eq = entry.indexOf('=');
            if (eq < 4 || !entry.startsWith("DM_")) continue;
            String key = entry.substring(3, eq);
            String value = entry.substring(eq + 1).trim();
            switch (key) {
                case "ROMFS_OVERLAY": case "CHEATS": case "VK_DRIVER":
                    settings.put(key, value.isEmpty() ? "off" : "set");
                    break;
                case "FPS_TARGET": case "FPS_LIMIT": case "FPS_DECOUPLE": case "FPSLOCKER": case "FPS_HOLD60":
                case "PRESENT_HZ": case "PRESENT_INTERVAL": case "VK_LAYER": case "VK_PSO_ASYNC":
                case "AUTO_MODE": case "DRS": case "SCENE_HOLD": case "OPMODE": case "VK_RAM_SAVER":
                case "VK_TEX_SOFT": case "VK_TEX_SOFT_LEVELS": case "VK_STRETCH": case "VK_PICTURE_SIZE":
                    settings.put(key, value.matches("-?\\d{1,5}(?:[.,]\\d{1,5})?|auto|display|sharp|fast|on|off")
                            ? value : "custom");
                    break;
            }
        }
        StringBuilder out = new StringBuilder();
        for (Map.Entry<String, String> e : settings.entrySet()) out.append(' ').append(e.getKey()).append('=').append(e.getValue());
        return out.toString();
    }

    static String last(String log, String marker) {
        int i = log.lastIndexOf(marker);
        if (i < 0) return "";
        int end = log.indexOf('\n', i);
        return log.substring(i + marker.length(), end < 0 ? log.length() : end).trim();
    }

    static String driver(String log) {
        String actual = last(log, "[vk] driver: ");
        if (!actual.isEmpty()) return actual;
        String picked = last(log, "[nxlaunch] GPU driver: ");
        if (picked.isEmpty()) return "";
        return "Selected at launch: " + picked.split(" \\(picked in the launcher", 2)[0];
    }

    private static void fact(StringBuilder out, String log, String marker) {
        String value = last(log, marker);
        if (!value.isEmpty()) out.append(ReportLog.limit(marker + value, 300)).append('\n');
    }

    private static final Pattern MODULE = Pattern.compile(
            "\\b(?:[A-Za-z0-9_.-]{1,96}\\.so|main|sdk|subsdk\\d*|rtld)\\+0x[0-9a-fA-F]{1,16}\\b");

    // A stripped host or driver prints an absolute address followed by (library.so+offset).
    // Use just the stable offsets. A fault address or heuristic stack scan is not a frame.
    private static void frames(StringBuilder out, LogDigest.Crash crash) {
        if (crash == null) return;
        int pc = crash.text.indexOf(" pc=");
        String registers = pc < 0 ? "" : crash.text.substring(pc);
        Matcher m = MODULE.matcher(registers + " " + crash.backtrace);
        LinkedHashSet<String> frames = new LinkedHashSet<>();
        while (frames.size() < 5 && m.find()) frames.add(m.group());
        if (!frames.isEmpty()) out.append("Native frames: ").append(String.join(" ", frames)).append('\n');
    }

    static String game(LogDigest d, String title, String log, Map<String, String> record,
                       int reason, int status, String description, boolean background) {
        d.name = title;
        d.bytes = log.getBytes(StandardCharsets.UTF_8).length;
        d.feedText(log);
        LogDigest.Verdict v = d.verdict(record, reason, status, description, background);
        String rendered = d.render(v);
        StringBuilder out = new StringBuilder();
        fact(out, log, "[report] Asterwake ");
        fact(out, log, "[nxlaunch] build ");
        fact(out, log, "[nxlaunch] nxnative ");
        fact(out, log, "[nxlaunch] run ");
        fact(out, log, "[report] exit ");
        fact(out, log, "[report] Start failed: ");
        frames(out, d.crash);
        // Put the verdict and crash ahead of long override lists. Keep the full settings in the log.
        int at = rendered.indexOf("-- verdict");
        if (at < 0) return out + rendered;
        out.append(ReportLog.limit(rendered.substring(at), 1850)).append('\n');
        fact(out, log, "[vk] fps: ");
        fact(out, log, "[nvn] timing up to frame ");
        fact(out, log, "[nvn] on-screen up to frame ");
        fact(out, log, "[vk] memory: ");
        fact(out, log, "[nxlaunch] settings:");
        fact(out, log, "[nxlaunch] resolution ");
        fact(out, log, "[nxlaunch] texture detail ");
        fact(out, log, "[nxlaunch] frame generation: ");
        return out.append(rendered, 0, at).toString();
    }

    // The small exit record may be the only evidence when a signal arrives before
    // the host can write its crash block. Do not copy the raw record or exception message.
    static String exitDetails(Map<String, String> record) {
        StringBuilder result = new StringBuilder();
        if ("native".equals(record.get("state"))) {
            for (String key : new String[]{"sig", "addr", "pc"}) {
                String value = record.get(key);
                if (value != null && value.matches(key.equals("sig") ? "\\d{1,2}" : "0x[0-9a-fA-F]{1,16}"))
                    result.append(' ').append(key).append('=').append(value);
            }
        } else if ("java".equals(record.get("state"))) {
            String cls = record.getOrDefault("exception", "").split(":", 2)[0];
            if (cls.matches("[\\w.$]{1,200}")) result.append(" exception=").append(cls);
        }
        return result.toString();
    }

    static String prepare(String log) {
        if (log.length() <= 4096) return log;
        // Keep the checkpoint as well as the first error and the end of the tool output.
        String excerpt = ReportLog.compact(log, 4096);
        return ReportLog.limit(excerpt, 4096);
    }

    static boolean crashed(Map<String, String> record, int reason) {
        String state = record.get("state");
        if ("stopped".equals(state) || "host_exit".equals(state)) return false;
        return "java".equals(state) || "native".equals(state)
                || reason == ExitNotice.CRASH || reason == ExitNotice.CRASH_NATIVE;
    }
}
