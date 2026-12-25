package dev.nxnative.android;

import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;
import android.view.WindowManager;
import android.widget.TextView;
import android.widget.Toast;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

/** Convert a picked dump to a standalone NUP in app storage. */
final class NspImport {
    private static final AtomicBoolean busy = new AtomicBoolean();
    private volatile boolean stopped;
    private long shown;
    /** The game version the DLC of a file made here asks for (Nup.Pkg.needs): a .nup does not carry it */
    static final java.util.Map<String, Long> NEEDS = new java.util.concurrent.ConcurrentHashMap<>();

    void stop() { stopped = true; }

    static File keyFile(Context context) { return new File(context.getNoBackupFilesDir(), "prod.keys"); }

    static synchronized void saveKeys(Context context, Uri uri) throws IOException {
        byte[] keys;
        try (InputStream in = context.getContentResolver().openInputStream(uri)) {
            if (in == null) throw new IOException("Could not open the selected key file.");
            keys = Streams.readUpTo(in, NspCrypto.MAX_KEY_FILE_SIZE + 1);
        }
        try {
            boolean title = "title.keys".equalsIgnoreCase(PickedNup.displayName(context.getContentResolver(), uri));
            if (title) NspCrypto.validateTitleKeys(new ByteArrayInputStream(keys));
            else NspCrypto.validateKeys(new ByteArrayInputStream(keys));
            Path target = title ? new File(context.getNoBackupFilesDir(), "title.keys").toPath() : keyFile(context).toPath();
            Path staged = target.resolveSibling(target.getFileName() + ".part");
            try {
                Streams.writeSynced(staged.toFile(), keys);
                Files.move(staged, target, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            } finally {
                Files.deleteIfExists(staged);
            }
        } finally {
            Arrays.fill(keys, (byte) 0);
        }
    }

    /** What was asked for and not made yet, in order: the app goes on with it after a restart (resume). Off the prefs, rest: what waits while the player picks a file */
    private static SharedPreferences queue(Context c) { return Prefs.open(c, "import_queue"); }
    private static List<File> rest = List.of();
    private static boolean here;   // an import ran in this process: Home made again (a fold) is no failed try
    private static final int MAX_TRIES = 3;   // starts of the app in the middle of the same import: an import that ends the app is not started for ever

    private static void keep(Context c, Collection<File> waiting) {
        StringBuilder s = new StringBuilder();
        for (File f : waiting) s.append(s.length() == 0 ? "" : "\n").append(f.getPath());
        SharedPreferences.Editor e = queue(c).edit();
        if (waiting.isEmpty()) e.clear(); else e.putString("files", s.toString());
        e.commit();
    }

    /** The player turned the question down (askImportFile): nothing waits any more */
    static void forgetRest() { rest = List.of(); }

    /** Goes on with an import that the end of the app cut off, from its beginning; null when there is none */
    static NspImport resume(MainActivity a) {
        String files = queue(a).getString("files", null);
        if (files == null) return null;
        if (busy.get()) {   // Home was made again (a fold): the old one's import is still stopping
            a.getWindow().getDecorView().postDelayed(() -> { if (!a.isDestroyed()) a.resumeImport(); }, 1000);
            return null;
        }
        int tries = queue(a).getInt("tries", 0) + (here ? 0 : 1);
        List<File> waiting = new ArrayList<>();
        for (String f : files.split("\n")) if (new File(f).exists() || Nup.picked(new File(f))) waiting.add(new File(f));
        if (tries > MAX_TRIES || waiting.isEmpty()) {
            keep(a, List.of());
            if (!waiting.isEmpty()) a.error(Tx.s(R.string.home_import_keeps_stopping, waiting.get(0).getName()));
            return null;
        }
        queue(a).edit().putInt("tries", tries).commit();
        return start(a, waiting, null);
    }

    static NspImport start(MainActivity a, File input) { return start(a, List.of(input), null); }

    static NspImport start(MainActivity a, List<File> inputs, Uri selectedBase) {
        if (!busy.compareAndSet(false, true)) {
            a.error(Tx.s(R.string.prepare_a_copy_is_already_running));
            return null;
        }
        here = true;
        NspImport job = new NspImport();
        LinkedHashSet<File> all = new LinkedHashSet<>();
        for (File f : inputs) all.add(PickedNup.real(a, f));   // by its own path, where the files beside it are
        all.addAll(rest);
        rest = List.of();
        List<File> waiting = new ArrayList<>(all);
        keep(a, waiting);
        TextView progress = Ui.small(a, Tx.s(R.string.home_decrypted_progress, CopyPlan.gib(0)));
        AlertDialog dialog = Ui.sheet(a, Tx.s(R.string.home_importing_dump, waiting.get(0).getName()), progress)
                .setNegativeButton(R.string.common_stop, null).setCancelable(false).show();
        dialog.getButton(AlertDialog.BUTTON_NEGATIVE).setOnClickListener(v -> {
            keep(a, List.of());
            job.stop();
            v.setEnabled(false);
        });
        a.getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        File games = CopyPlan.games(AppStorage.root(a));
        new Thread(() -> job.run(a, waiting, selectedBase, games, dialog, progress), "nsp-import").start();
        return job;
    }

    /** One file after the other; what went in with an earlier one is not made again, and an update whose game comes later in the line waits for it */
    private void run(MainActivity a, List<File> inputs, Uri selectedBase, File games, AlertDialog dialog, TextView progress) {
        List<File> made = new ArrayList<>(), joined = new ArrayList<>(), later = new ArrayList<>(), waiting = new ArrayList<>(inputs);
        List<String> problems = new ArrayList<>();
        boolean partial = false;
        File asks = null;
        IOException followup = null;
        try {
            while (!waiting.isEmpty() && !stopped) {
                File input = waiting.get(0);
                if (!joined.contains(input.getAbsoluteFile())) {
                    shown = 0;
                    a.runOnUiThread(() -> dialog.setTitle(Tx.s(R.string.home_importing_dump, input.getName())));
                    try {
                        Nsp.Built built = convert(a, input, selectedBase, games, progress, made);
                        for (File f : built.joined) joined.add(f.getAbsoluteFile());
                        for (String s : built.skipped) android.util.Log.w("nxnative", "[RED] Import left out " + s);
                        partial |= !built.skipped.isEmpty();
                    } catch (NspCrypto.MissingKey e) {
                        asks = input;
                        followup = e;
                        break;
                    } catch (Nsp.BaseNeeded e) {
                        if (inputs.size() > 1 && !later.contains(input)) { later.add(input); waiting.add(input); }
                        else if (inputs.size() > 1) problems.add(input.getName() + ": " + baseWanted(a, e, false));
                        else { asks = input; followup = e; break; }
                    } catch (IOException | RuntimeException e) {
                        if (!stopped) {
                            android.util.Log.w("nxnative", "[RED] Import: " + input.getName() + ": " + e);
                            problems.add(inputs.size() > 1 ? input.getName() + ": " + say(e, input, games) : say(e, input, games));
                        }
                    }
                }
                waiting.remove(0);
                if (!stopped) { keep(a, waiting); queue(a).edit().remove("tries").commit(); }
            }
        } finally {
            if (asks != null) {   // the line goes on once the player has picked what is missing
                waiting.remove(asks);
                rest = new ArrayList<>(waiting);
                keep(a, List.of());
            }
            busy.set(false);
        }
        boolean leftOut = partial;
        File ask = asks;
        IOException action = followup;
        a.runOnUiThread(() -> {
            if (a.isDestroyed() || a.isFinishing()) return;
            dialog.dismiss();
            a.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            if (!made.isEmpty()) a.imported(made);
            if (leftOut) Toast.makeText(a, Tx.s(R.string.home_import_parts_left_out), Toast.LENGTH_LONG).show();
            if (stopped) return;
            if (action instanceof Nsp.BaseNeeded) a.askImportFile(ask, baseWanted(a, (Nsp.BaseNeeded) action, selectedBase != null), true);
            else if (action != null) a.askImportFile(ask, action.getMessage(), false);
            else if (!problems.isEmpty()) a.error(Tx.s(R.string.home_dump_failed, String.join("\n\n", problems)));
        });
    }

    /** One file, whole or not at all: the result has its name only when every byte is written, so a cut one is never a game */
    private Nsp.Built convert(MainActivity a, File input, Uri selectedBase, File games, TextView progress, List<File> made) throws IOException {
        File part = new File(games, ".nsp-import.part");
        try {
            Files.createDirectories(games.toPath());
            Files.deleteIfExists(part.toPath());   // reclaim a conversion interrupted by process death
            File prod = keyFile(a), titles = new File(a.getNoBackupFilesDir(), "title.keys");
            SharedPreferences originals = Prefs.open(a, "import_sources");
            Nsp.Built built;
            try (InputStream in = prod.isFile() ? Files.newInputStream(prod.toPath()) : null;
                 InputStream title = titles.isFile() ? Files.newInputStream(titles.toPath()) : null) {
                built = NspDump.convert(input, in, title, app -> {
                    if (selectedBase != null) return PickedNup.picked(a, selectedBase);
                    String id = String.format(Locale.ROOT, "%016X", app);
                    String path = originals.getString(id, null);
                    if (path != null) {
                        File file = new File(path);
                        if (file.canRead() || Nup.picked(file)) return file;
                    }
                    for (Game g : Game.load(a)) if (id.equalsIgnoreCase(g.titleId) && g.gameDir.endsWith(".nsp"))
                        return PickedNup.real(a, new File(g.gameDir));
                    return null;
                }, app -> listed(a, app), part, () -> stopped, written -> {
                    if (written - shown < (32L << 20)) return;
                    shown = written;
                    a.runOnUiThread(() -> progress.setText(Tx.s(R.string.home_decrypted_progress, CopyPlan.gib(written))));
                });
            }
            Nsp.checkStopped(() -> stopped);
            File dest = new File(games, UUID.randomUUID() + ".nup");
            Files.move(part.toPath(), dest.toPath(), StandardCopyOption.ATOMIC_MOVE);
            made.add(dest);
            for (Nup.Pkg p : built.packages) if (p.needs > 0) NEEDS.merge(dest.getPath(), p.needs, Math::max);
            SharedPreferences.Editor edit = originals.edit();
            for (long id : built.applications) edit.putString(String.format(Locale.ROOT, "%016X", id),
                    (id == built.externalApplication && built.baseSource != null ? built.baseSource : input).getPath());
            edit.apply();
            return built;
        } finally {
            if (part.exists() && !part.delete()) android.util.Log.w("nxnative", "[RED] Could not remove partial NSP import");
        }
    }

    /** Whether the game of an application has a card: its update or DLC is then made as a file of its own, which the game finds (Nup.companions) */
    private static boolean listed(Context c, long app) {
        for (Game g : Game.load(c)) try {
            if ((Long.parseUnsignedLong(g.titleId, 16) & ~0xffL) == (app & ~0xffL)) return true;
        } catch (NumberFormatException e) { /* no title ID */ }
        return false;
    }

    private static String baseWanted(Context c, Nsp.BaseNeeded e, boolean wrong) {
        String id = String.format(Locale.ROOT, "%016X", e.application), name = null;
        for (Game g : Game.load(c)) if (id.equalsIgnoreCase(g.titleId)) name = g.name;
        if (name == null) name = Tx.s(R.string.game_with_id, id);
        return Tx.s(wrong ? R.string.update_wrong_game : R.string.home_update_needs_base, name);
    }

    /** What to tell the player about a file that could not be made */
    private static String say(Exception e, File input, File games) {
        if (e instanceof Nsp.Refused) return Nsp.say(((Nsp.Refused) e).plain);
        String m = String.valueOf(e.getMessage()), full = null;
        if (e instanceof Nsp.NoSpace) full = CopyPlan.fits(((Nsp.NoSpace) e).needed, games.getUsableSpace());
        else if (m.contains("ENOSPC") || m.contains("No space left")) full = CopyPlan.fits(input.length(), games.getUsableSpace());   // something else filled the storage meanwhile
        return full != null ? full : m;
    }
}
