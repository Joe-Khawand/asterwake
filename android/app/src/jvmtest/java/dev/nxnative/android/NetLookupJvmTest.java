package dev.nxnative.android;

import com.sun.net.httpserver.HttpServer;

import java.io.File;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.Executors;

/** A missing picture and name from the internet (NetLookup) against a server on this computer; prints "ok &lt;n&gt;". Run by dm/tools/tests/test_android_netlookup.py */
public final class NetLookupJvmTest {
    private static final String ID = "0100000000AB0000", OTHER = "0400000000CD0000";
    private static int n;
    private static long now = 1_800_000_000_000L;
    private static volatile int code = 200;
    private static volatile byte[] answer = {};
    private static volatile long delay;
    private static final List<String> asked = new ArrayList<>();

    private static void eq(Object want, Object got, String what) {
        n++;
        if (!Objects.equals(want, got)) { System.out.println("FAIL " + what + ": want " + want + ", got " + got); System.exit(1); }
    }

    private static void answer(int c, byte[] b) { code = c; answer = b; }
    private static void answer(int c, String s) { answer(c, s.getBytes(StandardCharsets.UTF_8)); }

    public static void main(String[] a) throws Exception {
        HttpServer s = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        s.setExecutor(Executors.newCachedThreadPool(r -> { Thread t = new Thread(r); t.setDaemon(true); return t; }));
        s.createContext("/", x -> {
            synchronized (asked) { asked.add(x.getRequestURI() + " " + x.getRequestHeaders().getFirst("User-Agent") + " " + x.getRequestHeaders().containsKey("Cookie")); }
            try { Thread.sleep(delay); } catch (InterruptedException e) { return; }
            if (code == 302) x.getResponseHeaders().set("Location", "/elsewhere");
            x.sendResponseHeaders(code, answer.length == 0 ? -1 : answer.length);
            x.getResponseBody().write(answer);
            x.close();
        });
        s.start();
        File dir = new File(a[0], "net-icons");
        String base = "http://127.0.0.1:" + s.getAddress().getPort();
        NetLookup l = make(dir, base);

        // A name: asked for once, with the title ID alone, and kept
        answer(200, "{\"id\":\"" + ID + "\",\"name\":\"A \\u00e9 \\\"B\\\"\\nC\"}");
        eq(null, l.name(ID, false), "switched off: nothing");
        eq(0, asked.size(), "switched off: no request");
        eq("A é \"B\" C", l.name(ID, true), "name");
        eq(List.of("/name/" + ID + " Asterwake false"), asked, "the title ID is all that is sent");
        eq("A é \"B\" C", make(dir, base).name(ID, true), "kept across a restart");
        eq("A é \"B\" C", l.name(ID, false), "kept with the switch off");
        eq(1, asked.size(), "one request for a name");
        eq(null, l.name("../../x", true), "not a title ID");

        // A title the source does not have is not asked for again for a week, after a fault of the source for a day, also after a restart
        for (int c : new int[] {404, 500, 302}) {
            reset(dir);
            answer(c, "{}");
            eq(null, l.name(OTHER, true), "no name: " + c);
            eq(null, make(dir, base).name(OTHER, true), "still none");
            eq(1, asked.size(), "one request for a missing name: " + c);
            now += (c == 500 ? NetLookup.DAY : NetLookup.WEEK) - 60_000;
            eq(null, l.name(OTHER, true), "not before its time: " + c);
            eq(1, asked.size(), "no request before its time: " + c);
            now += 61_000;
            answer(200, "{\"name\":\"Found\",\"id\":\"" + OTHER + "\"}");
            eq("Found", l.name(OTHER, true), "found later: " + c);
        }
        // An answer that is not this game's name
        for (String bad : new String[] {"", "<html>", "{\"id\":\"" + ID + "\",\"name\":\"Other game\"}", "{\"id\":\"" + OTHER + "\",\"name\":\"  \"}",
                "{\"id\":\"" + OTHER + "\",\"name\":\"" + OTHER + "\"}", "{\"id\":\"" + OTHER + "\",\"name\":\"" + "x".repeat(201) + "\"}",
                "{\"id\":\"" + OTHER + "\",\"name\":\"\\u12\"}", "{\"id\":\"" + OTHER + "\",\"name\":\"" + "x".repeat(70_000) + "\"}"}) {
            reset(dir);
            answer(200, bad);
            eq(null, l.name(OTHER, true), "bad name");
            eq(false, new File(dir, OTHER + ".name").exists(), "a bad name is not kept");
        }

        // Pictures
        byte[] jpeg = new byte[64];
        jpeg[0] = (byte) 0xff; jpeg[1] = (byte) 0xd8;
        reset(dir);
        answer(200, jpeg);
        eq(true, Arrays.equals(jpeg, l.picture(ID)), "picture");
        for (byte[] bad : new byte[][] {"<html>not a picture</html>".getBytes(StandardCharsets.UTF_8), Arrays.copyOf(jpeg, (2 << 20) + 1)}) {
            reset(dir);
            answer(200, bad);
            eq(null, l.picture(ID), "bad picture");
            eq(null, l.picture(ID), "bad picture again");
            eq(1, asked.size(), "a bad picture is not asked for again");
        }

        // Too many requests: that source rests for ten minutes, for every title; the other source goes on
        reset(dir);
        answer(429, "");
        eq(null, l.picture(ID), "429");
        answer(200, jpeg);
        eq(null, l.picture(OTHER), "resting");
        eq(1, asked.size(), "no request while it rests");
        answer(200, "{\"id\":\"" + ID + "\",\"name\":\"N\"}");
        eq("N", l.name(ID, true), "the other source");
        now += NetLookup.PAUSE + 1000;
        answer(200, jpeg);
        eq(true, l.picture(OTHER) != null, "after the rest");

        // A source that hangs on one title: that title waits a day, the source ten minutes
        reset(dir);
        delay = 1500;
        eq(null, l.picture(ID), "timeout");
        delay = 0;
        now += NetLookup.PAUSE + 1000;
        eq(null, l.picture(ID), "the title still waits");
        eq(true, l.picture(OTHER) != null, "another title does not");
        now += NetLookup.DAY;
        eq(true, l.picture(ID) != null, "a day later");

        // Offline: no record, asked again once the phone is back
        reset(dir);
        s.stop(0);
        long t = System.nanoTime();
        for (int i = 0; i < 100; i++) eq(null, l.name(ID, true), "offline");
        eq(true, System.nanoTime() - t < 1_000_000_000L, "offline costs no time");
        eq(false, new File(dir, ID + ".no-name").exists(), "offline is not a miss");
        System.out.println("ok " + n);
        System.exit(0);
    }

    private static NetLookup make(File dir, String base) { return new NetLookup(dir, base + "/pic/%s", base + "/name/%s", () -> now, 500); }

    private static void reset(File dir) throws Exception {
        File[] l = dir.listFiles();
        if (l != null) for (File f : l) Files.delete(f.toPath());
        synchronized (asked) { asked.clear(); }
    }
}
