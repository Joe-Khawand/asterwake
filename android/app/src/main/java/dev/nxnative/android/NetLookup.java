package dev.nxnative.android;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.HashMap;
import java.util.Map;
import java.util.function.LongSupplier;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * A game's picture and name from the internet by title ID, for a game whose own files have none: where they come from, and when they are asked for again.
 * {@link #PICTURE} and {@link #NAME} are the only sources, both community databases that take a title ID and need no account or key. No usage terms were found for
 * either (2026-12-22, docs/reference/packing.md). A request is a plain https GET with the title ID in the path and a fixed User-Agent (not Android's default, which
 * names the phone's model and Android version), no cookies, nothing else about the player. What was found is kept by the caller (NetIcons) or here (a name, as
 * &lt;title ID&gt;.name), so it is asked for once. A title a source does not have is asked for again after a week, one that timed out or got a server error after a day, and nothing is
 * asked of a source for ten minutes after it could not be reached. Has no Android classes: NetLookupJvmTest runs it.
 */
final class NetLookup {
    static final String PICTURE = "https://tinfoil.media/ti/%s/512/512/", NAME = "https://api.nlib.cc/nx/%s?fields=name";

    static final long WEEK = 7 * 86_400_000L, DAY = 86_400_000L, PAUSE = 600_000L;
    private static final int MAX_PICTURE = 2 << 20, MAX_NAME_ANSWER = 64 << 10, MAX_NAME = 200;

    private final File dir;
    private final String picture, name;
    private final LongSupplier clock;
    private final int timeout;
    private final Map<String, Long> paused = new HashMap<>();   // a source → when to try it again

    NetLookup(File dir) { this(dir, PICTURE, NAME, System::currentTimeMillis, 8000); }

    NetLookup(File dir, String picture, String name, LongSupplier clock, int timeout) {
        this.dir = dir;
        this.picture = picture;
        this.name = name;
        this.clock = clock;
        this.timeout = timeout;
    }

    static boolean isTitleId(String id) { return id != null && id.matches("[0-9A-F]{16}"); }

    /** A JPEG's or PNG's bytes, not yet decoded; null when there is none to be had now. Blocks */
    byte[] picture(String id) {
        byte[] b = ask(picture, id, ".no-picture", MAX_PICTURE);
        if (b == null || Nacp.isImage(b, 0, b.length)) return b;
        later(id, ".no-picture", WEEK);
        return null;
    }

    /** The picture could not be used (NetIcons decodes it): not asked for again for a week */
    void badPicture(String id) { later(id, ".no-picture", WEEK); }

    /** The kept name, else (online) the source's, which is then kept; null when there is none to be had now. Blocks */
    String name(String id, boolean online) {
        if (!isTitleId(id)) return null;
        File kept = new File(dir, id + ".name");
        try {
            if (kept.isFile()) return new String(Files.readAllBytes(kept.toPath()), StandardCharsets.UTF_8);
        } catch (IOException e) { /* asked for again */ }
        byte[] b = online ? ask(name, id, ".no-name", MAX_NAME_ANSWER) : null;
        if (b == null) return null;
        String n = parseName(new String(b, StandardCharsets.UTF_8), id);
        if (n == null) later(id, ".no-name", WEEK);
        else keep(kept, n.getBytes(StandardCharsets.UTF_8));
        return n;
    }

    private static final Pattern FIELD = Pattern.compile("\"(id|name)\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*+)\"");

    /** The name in {"id": "…", "name": "…"}, on one line; null when the answer is of another title or has no usable name */
    static String parseName(String json, String id) {
        String of = null, name = null;
        for (Matcher m = FIELD.matcher(json); m.find(); ) {
            if (m.group(1).equals("id")) of = m.group(2);
            else name = m.group(2);
        }
        if (name == null || !id.equalsIgnoreCase(of)) return null;
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < name.length(); i++) {
            char c = name.charAt(i);
            if (c != '\\') { s.append(c); continue; }
            c = name.charAt(++i);
            if (c != 'u') { s.append(c == 'n' || c == 't' || c == 'r' || c == 'b' || c == 'f' ? ' ' : c); continue; }
            if (i + 5 > name.length() || !name.substring(i + 1, i + 5).matches("[0-9A-Fa-f]{4}")) return null;
            s.append((char) Integer.parseInt(name.substring(i + 1, i + 5), 16));
            i += 4;
        }
        String line = GameNames.line(s.toString());
        return line.isEmpty() || line.length() > MAX_NAME || line.equalsIgnoreCase(id) ? null : line;
    }

    /** The source's answer about a title, null when it has none, when it was asked too recently, or when it cannot be reached (the phone is offline) */
    private byte[] ask(String source, String id, String miss, int max) {
        if (!isTitleId(id)) return null;
        long now = clock.getAsLong(), again = new File(dir, id + miss).lastModified();   // the time to ask again; 0 when never asked
        if (again > now && again - now <= WEEK || paused.getOrDefault(source, 0L) > now) return null;
        try {
            HttpURLConnection c = (HttpURLConnection) new URL(String.format(source, id)).openConnection();
            try {
                c.setRequestProperty("User-Agent", "Asterwake");
                c.setUseCaches(false);
                c.setConnectTimeout(timeout);
                c.setReadTimeout(timeout);
                c.setInstanceFollowRedirects(false);
                int code = c.getResponseCode();
                if (code == 429 || code == 503) { paused.put(source, now + PAUSE); return null; }   // too many requests, or down for now
                byte[] b = code == 200 ? read(c, max) : null;
                if (b == null) later(id, miss, code >= 500 ? DAY : WEEK);   // a 500 is how the picture source answers for a title it does not have, but also for one it had days before
                return b;
            } finally { c.disconnect(); }
        } catch (SocketTimeoutException e) {
            later(id, miss, DAY);
            paused.put(source, now + PAUSE);
        } catch (IOException | RuntimeException e) {   // offline or the host is down: the card stays as it is
            paused.put(source, now + PAUSE);
        }
        return null;
    }

    /** The answer's bytes; null when there are more than max */
    private static byte[] read(HttpURLConnection c, int max) throws IOException {
        try (InputStream in = c.getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream(1 << 14);
            byte[] buf = new byte[1 << 14];
            for (int k; (k = in.read(buf)) > 0; ) {
                if (out.size() + k > max) return null;
                out.write(buf, 0, k);
            }
            return out.toByteArray();
        }
    }

    /** An empty file whose time is when to ask again */
    private void later(String id, String miss, long wait) {
        File f = new File(dir, id + miss);
        keep(f, new byte[0]);
        if (!f.setLastModified(clock.getAsLong() + wait)) paused.put(miss.equals(".no-name") ? name : picture, clock.getAsLong() + PAUSE);
    }

    /** Written whole or not at all; what cannot be kept is asked for again */
    private void keep(File f, byte[] b) {
        File tmp = new File(dir, f.getName() + ".tmp");
        try {
            Files.createDirectories(dir.toPath());
            Files.write(tmp.toPath(), b);
            Files.move(tmp.toPath(), f.toPath(), StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException e) {
            tmp.delete();
        }
    }
}
