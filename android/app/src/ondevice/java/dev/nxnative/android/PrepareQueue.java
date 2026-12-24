package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.List;

/**
 * The line of games to prepare: the running job's file first (an empty line: none), then the waiting ones, one a line. The service writes it, Home reads it in a process of its
 * own, so it is replaced in one step. SharedPreferences are not: a reader that comes while they are written puts their backup back, and a finished job then kept the first
 * place with every other game waiting for it (Metroid Dread on the Thor, 2026-12-22)
 */
final class PrepareQueue {
    /** Never empty: the first line is the running job's */
    static List<String> read(File f) throws IOException {
        List<String> lines = new ArrayList<>(Files.readAllLines(f.toPath()));
        if (lines.isEmpty()) lines.add("");
        return lines;
    }

    static void write(File f, List<String> waiting, String active) throws IOException {
        List<String> lines = new ArrayList<>(waiting);
        lines.add(0, active == null ? "" : active);
        File tmp = new File(f.getPath() + ".tmp");
        Files.write(tmp.toPath(), lines);
        Files.move(tmp.toPath(), f.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }

    /** Puts a waiting game before the others; false when it does not wait or is the next one already */
    static boolean first(List<String> waiting, String path) {
        int at = waiting.indexOf(path);
        if (at <= 0) return false;
        waiting.add(0, waiting.remove(at));
        return true;
    }

    /** Puts a game the player asked for behind the others but before the updates that joined by themselves at the end of the line */
    static void add(List<String> waiting, String path, java.util.function.Predicate<String> automatic) {
        int at = waiting.size();
        while (at > 0 && automatic.test(waiting.get(at - 1))) at--;
        waiting.add(at, path);
    }

    private PrepareQueue() {}
}
