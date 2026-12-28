package dev.nxnative.android;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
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
    /** Never empty: the first line is the running job's. What is no path counts as not there: after a sudden restart the file can hold only zero bytes, and the app closed at every start */
    static List<String> read(File f) throws IOException {
        String[] rows = new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8).split("\\R", -1);
        List<String> lines = new ArrayList<>();
        lines.add(path(rows[0]) ? rows[0] : "");
        for (int i = 1; i < rows.length; i++) if (path(rows[i])) lines.add(rows[i]);
        return lines;
    }

    /** The waiting games of read(): one whose job file is gone has nothing to go on with and is left out, unless its storage is out (away) */
    static List<String> waiting(List<String> lines, java.util.function.Predicate<File> away) {
        List<String> left = new ArrayList<>(lines.subList(1, lines.size()));
        left.removeIf(p -> Files.notExists(new File(p).toPath()) && !away.test(new File(p)));
        return left;
    }

    private static boolean path(String row) { return row.startsWith("/") && row.indexOf('\0') < 0; }

    static void write(File f, List<String> waiting, String active) throws IOException {
        List<String> lines = new ArrayList<>(waiting);
        lines.add(0, active == null ? "" : active);
        File tmp = new File(f.getPath() + ".tmp");
        Streams.writeSynced(tmp, (String.join("\n", lines) + "\n").getBytes(StandardCharsets.UTF_8));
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

    /** The line when a preparation that was cut off goes on: the waiting updates that take minutes before it, the others behind it; null when none of them does */
    static List<String> quickFirst(List<String> waiting, String cut, java.util.function.Predicate<String> quick) {
        List<String> line = new ArrayList<>(waiting), later = new ArrayList<>(waiting);
        line.removeIf(quick.negate());
        if (line.isEmpty()) return null;
        later.removeAll(line);
        line.add(cut);
        line.addAll(later);
        return line;
    }

    private PrepareQueue() {}
}
