package dev.nxnative.android;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.Gravity;
import android.widget.FrameLayout;
import android.widget.ProgressBar;

import java.io.File;

/**
 * Between two programs of a game (Programs.ask): waits until the game's process has ended, then starts the program it asked for in a new one. A program that cannot
 * start yet (no pack, an update to make) goes to Home, which prepares it. In the launcher's process, which outlives the game's.
 */
public final class ProgramLaunch extends Activity {
    private static final long POLL_MS = 50, KILL_AFTER_MS = 8000, GIVE_UP_MS = 12000;   // GameActivity.endProcess takes up to about 5.3 s (the lower screen's cover, the pipeline cache)
    private final Handler ui = new Handler(Looper.getMainLooper());
    private long since;
    private boolean killed;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        root.addView(new ProgressBar(this), new FrameLayout.LayoutParams(FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, Gravity.CENTER));
        setContentView(root);
        since = SystemClock.uptimeMillis();
        waitForEnd();
    }

    private void waitForEnd() {
        int pid = getIntent().getIntExtra(Programs.OLD_PID, 0);
        long waited = SystemClock.uptimeMillis() - since;
        if (pid <= 0 || !ExitWatch.alive(this, pid)) { new Thread(this::resolve, "nx-program").start(); return; }
        if (waited > GIVE_UP_MS) { Log.e("nxnative", "the game's process " + pid + " does not end"); home(); return; }
        if (waited > KILL_AFTER_MS && !killed) {
            killed = true;
            Log.w("nxnative", "the game's process " + pid + " did not end by itself");
            android.os.Process.killProcess(pid);
        }
        ui.postDelayed(this::waitForEnd, POLL_MS);
    }

    /** The program's pack, checked as a frontend's start is (reads files: off the main thread) */
    private void resolve() {
        String id = getIntent().getStringExtra("title_id");
        File game = game();
        Game card = null;
        for (Game g : Game.load(this)) if (GameList.samePath(g.gameDir, game.getPath())) { card = g; break; }
        int program = getIntent().getIntExtra(Programs.PROGRAM, 0);
        File pack = card != null && card.titleId.equalsIgnoreCase(id) ? new File(card.packDir) : program > 0 ? Programs.pack(this, game, id) : Folders.packFor(this, game, id);
        boolean ready = pack != null && Profile.missing(id, "") == null && FrontendLaunch.playable(this, game, id, pack) != null;
        String shown = getIntent().getStringExtra("name"), name = card == null ? shown : program == 1 && id.equals(Edition.program1(game)) ? Edition.name(card) : card.name;
        ui.post(() -> {
            if (isFinishing() || isDestroyed()) return;
            if (ready) play(id, name, game, pack);
            else home();
        });
    }

    private File game() { return new File(String.valueOf(getIntent().getStringExtra("game"))); }

    private void play(String id, String name, File game, File pack) {
        Intent to = new Intent(this, GameActivity.class).putExtras(getIntent()).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                .putExtra("title_id", id).putExtra("name", name).putExtra("pack", pack.getPath());
        to.removeExtra(Programs.OLD_PID);
        startActivity(to);
        GameReturn.remember(this, id, name, game.getPath(), pack.getPath());   // the app's icon goes back to this program while it runs
        finish();
    }

    private void home() {
        startActivity(new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra("frontend_game", game().getPath())
                .putExtra(Programs.PROGRAM, getIntent().getIntExtra(Programs.PROGRAM, 0)));
        finish();
    }

    @Override protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        super.onDestroy();
    }
}
