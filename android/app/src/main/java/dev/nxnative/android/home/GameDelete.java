package dev.nxnative.android.home;

import dev.nxnative.android.MainActivity;
import dev.nxnative.android.NxPlayback;
import dev.nxnative.android.R;
import dev.nxnative.android.base.Tx;
import dev.nxnative.android.formats.CopyPlan;
import dev.nxnative.android.library.AppStorage;
import dev.nxnative.android.library.Covers;
import dev.nxnative.android.library.Game;
import dev.nxnative.android.library.GameCopy;
import dev.nxnative.android.library.PickedNup;
import dev.nxnative.android.library.StorageScan;
import dev.nxnative.android.prepare.Ondevice;
import dev.nxnative.android.ui.PadFocus;
import dev.nxnative.android.ui.Ui;

import android.app.AlertDialog;

import java.io.File;
import java.util.ArrayList;
import java.util.List;

/**
 * Remove game (the game's page › Storage, and the long press menu on Home): the game leaves the list and what the app made for it goes, after one question that
 * names every folder first. It takes (1) the list entry, (2) the game's pack and shader libraries when they are in the app's storage, its temporary (Prepare's work)
 * folder, its logs and its DLC links (StorageScan.gameData, the same set as Settings › Storage › Remove game data) and what its preparation left (StorageScan.preparation), (3) the copy of the game in the app's own
 * storage when it is one (GameCopy, Copy into the app) unless a save folder lies inside it, and (4) the read permission of a .nup used in place. It never takes
 * the player's own dump folder (of the job's work folder beside it, only the files the job wrote) or a pack folder outside the app, and never a save folder: StorageScan.delete refuses every folder in Roots.saves.
 */
public final class GameDelete {
    private GameDelete() {}

    public static void ask(MainActivity a, Game g) {
        List<Game> games = Game.load(a);
        String why = busy(a, g, games);
        if (why != null) { a.error(why); return; }
        AlertDialog wait = new PadFocus.Builder(a).setMessage(Tx.s(R.string.game_looking_at_the_app_s)).setCancelable(false).show();
        android.content.Context app = a.getApplicationContext();
        new Thread(() -> {
            StorageScan.Roots r = AppStorage.roots(app, games);
            List<StorageScan.Item> items = StorageScan.distinct(StorageScan.gameData(r, new StorageScan.Listed(g.titleId, g.gameDir, g.packDir), StorageUi.listed(games)));
            List<File> jobs = Ondevice.jobsOf(g);
            items.addAll(StorageScan.preparation(r, new StorageScan.Listed(g.titleId, g.gameDir, g.packDir), StorageUi.listed(games), jobs));
            File copy = new File(g.gameDir);
            boolean nxOnly = NxPlayback.only(app, g.titleId, copy);
            long nxBytes = NxPlayback.localBytes(app, g);
            boolean isCopy = !nxOnly && CopyPlan.isCopy(AppStorage.root(app), g.gameDir);
            boolean saveInside = false;
            if (isCopy) for (File s : r.saves) if (s.getPath().equals(copy.getPath()) || s.getPath().startsWith(copy.getPath() + "/")) saveInside = true;
            final boolean takeCopy = isCopy && !saveInside, keptCopy = isCopy && saveInside;
            long copyBytes = takeCopy && StorageScan.refuse(r, copy) == null ? StorageScan.size(copy) : 0;
            a.runOnUiThread(() -> {
                wait.dismiss();
                if (a.isFinishing() || a.isDestroyed()) return;
                StringBuilder m = new StringBuilder();
                if (items.isEmpty() && !takeCopy && !nxOnly && nxBytes == 0) m.append(Tx.s(R.string.game_delete_list_only));
                else {
                    m.append(Tx.s(R.string.game_delete_what)).append("\n");
                    for (StorageScan.Item it : items) m.append("· ").append(it.label).append(" (").append(StorageScan.bytes(it.bytes)).append(")\n");
                    if (nxOnly || nxBytes > 0)
                        m.append("· ").append(Tx.s(R.string.game_delete_copy_line, "NX · " + StorageScan.bytes(nxBytes))).append("\n");
                    if (takeCopy) m.append("· ").append(Tx.s(R.string.game_delete_copy_line, g.gameDir + " · " + StorageScan.bytes(copyBytes))).append("\n");
                    m.append("\n").append(Tx.s(R.string.game_in_all_cannot_be_undone, StorageScan.bytes(StorageScan.total(items) + nxBytes + copyBytes)));
                }
                if (keptCopy) m.append(" ").append(Tx.s(R.string.game_delete_copy_kept));
                if (!nxOnly) m.append(" ").append(Tx.s(R.string.game_delete_not_touched));
                Ui.confirmDanger(a, Tx.s(R.string.game_delete_title, g.name), m, Tx.s(R.string.common_remove), () -> run(a, g, items, jobs, takeCopy, nxOnly, nxBytes));
            });
        }, "nx-delete-scan").start();
    }

    private static String busy(MainActivity a, Game g, List<Game> games) {
        String why = StorageUi.busy(a, games);
        if (why == null && (Ondevice.shows(g) || Ondevice.waits(a, g))) why = Tx.s(R.string.game_delete_prepare_running, g.name);
        return why;
    }

    private static void run(MainActivity a, Game g, List<StorageScan.Item> items, List<File> jobs, boolean takeCopy, boolean nxOnly, long nxBytes) {
        String why = busy(a, g, Game.load(a));   // something may have started while the question showed
        if (why != null) { a.error(why); return; }
        List<Game> before = Game.load(a);   // with this game: its save folders stay protected for the deletion
        synchronized (Game.class) {
            List<Game> list = Game.load(a);
            if (list.stream().noneMatch(x -> x.gameDir.equals(g.gameDir) && x.titleId.equals(g.titleId) && x.packDir.equals(g.packDir))
                    || nxBytes != NxPlayback.localBytes(a, g) || nxOnly != NxPlayback.only(a, g.titleId, new File(g.gameDir)) || !NxPlayback.forget(a, g, nxOnly)) {
                a.error(Tx.s(R.string.nx_only_unavailable));
                return;
            }
            list.removeIf(x -> x.gameDir.equals(g.gameDir));
            Game.save(a, list);
        }
        Covers.delete(g.orderId());   // the player's own cover picture goes with the game
        PickedNup.forget(a, new File(g.gameDir));   // a .nup used where it is: its read permission goes back (another entry of it keeps it)
        a.refresh();
        AlertDialog wait = new PadFocus.Builder(a).setMessage(Tx.s(R.string.game_removing)).setCancelable(false).show();
        android.content.Context app = a.getApplicationContext();
        new Thread(() -> {
            StorageScan.Roots r = AppStorage.roots(app, before);
            r.jobs.addAll(Ondevice.jobsOf(g));   // looked at again: a folder that is no longer this game's job is refused
            StorageScan.Result res = StorageScan.delete(r, items);
            List<String> problems = new ArrayList<>(res.problems);
            if (takeCopy && !GameCopy.deleteCopy(app, new File(g.gameDir), res)) problems.add(Tx.s(R.string.err_not_all_deleted, g.gameDir));
            final long done = res.freed + nxBytes;
            File work = Ondevice.workRoot(g);
            final String kept = work.exists() ? " " + Tx.s(R.string.game_delete_work_kept, work.getPath()) : "";
            a.runOnUiThread(() -> {
                wait.dismiss();
                if (a.isFinishing() || a.isDestroyed()) return;
                Ondevice.jobsGone(a, jobs);
                a.refresh();
                String text = Tx.s(R.string.game_n_freed, StorageScan.bytes(done)) + kept;
                if (problems.isEmpty()) new PadFocus.Builder(a).setMessage(Tx.s(R.string.game_delete_done, g.name) + " " + text).setPositiveButton(android.R.string.ok, null).show();
                else Ui.explain(a, Tx.s(R.string.game_not_everything_was_removed), text, String.join("\n", problems)).setPositiveButton(android.R.string.ok, null).show();
            });
        }, "nx-delete-game").start();
    }
}
