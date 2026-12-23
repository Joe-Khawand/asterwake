package dev.nxnative.android;

import android.graphics.Bitmap;
import android.graphics.drawable.BitmapDrawable;
import android.view.KeyEvent;
import android.view.ViewGroup;
import android.widget.LinearLayout;

import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntConsumer;

/** A game's page in the Groups look: which sections it has and what its buttons do. The rows themselves are GameSettings.build's, the same as in the other looks. */
final class GroupsGame {
    static final String SPEED = "speed", ADVANCED = "advanced";
    private GroupsGame() {}

    static String[] keys(boolean all) {
        return all ? new String[] {GameSettings.PERFORMANCE, SPEED, GameSettings.GAME, GameSettings.SAVES, GameSettings.STORAGE, ADVANCED}
                : new String[] {GameSettings.SAVES, GameSettings.STORAGE};
    }

    private static GroupsPage.Part part(String key) {
        return switch (key) {
            case GameSettings.PERFORMANCE -> part(R.string.game_picture, R.string.groups_about_picture, R.color.groups_1);
            case SPEED -> part(R.string.game_speed, R.string.groups_about_speed, R.color.groups_2);
            case GameSettings.GAME -> part(R.string.groups_controls_sound, R.string.groups_about_controls_sound, R.color.groups_3);
            case GameSettings.SAVES -> part(R.string.game_saves, R.string.groups_about_saves, R.color.groups_4);
            case GameSettings.STORAGE -> part(R.string.groups_files_mods, R.string.groups_about_files, R.color.groups_danger);
            default -> part(R.string.settings_advanced, R.string.groups_about_advanced, R.color.groups_quiet);
        };
    }

    private static GroupsPage.Part part(int name, int about, int colour) { return new GroupsPage.Part(Tx.s(name), Tx.s(about), colour); }

    /** The page, on the screen and with an empty pane for the open section's rows. `reset` puts the game's settings back, null while there is nothing to put back. */
    static GroupsPage page(MainActivity a, LinearLayout outer, Game g, String[] keys, int open, IntConsumer pick, String play, int resetText, Runnable reset, Runnable close) {
        List<GroupsPage.Part> parts = new ArrayList<>();
        for (String k : keys) parts.add(part(k));
        GroupsPage page = new GroupsPage(a, parts, open, pick, g.name, () -> {
            long played = Prefs.playedMs(a, g.titleId);
            return played > 0 ? Tx.s(R.string.groups_played, GameSettings.playedTime(a, played)) : "";
        }, close);
        boolean ready = !GroupsHome.needsPreparing(g);
        if (!ready && Ondevice.shows(g)) page.act(() -> GroupsWork.on(g) ? GroupsWork.brief(false) : null, "X", KeyEvent.KEYCODE_BUTTON_X, v -> GameSettings.work(a));
        if (play != null) page.act(() -> ready || !GroupsWork.on(g) ? play : null, "X", KeyEvent.KEYCODE_BUTTON_X, v -> a.launch(g));
        if (reset != null) page.act(() -> Tx.s(resetText), "Y", KeyEvent.KEYCODE_BUTTON_Y, v -> reset.run());
        if (ready && Ondevice.shows(g)) page.act(() -> GroupsWork.on(g) ? GroupsWork.brief(true) : null, "", KeyEvent.KEYCODE_UNKNOWN, v -> GameSettings.work(a));
        show(a, outer, g, page);
        return page;
    }

    /** Puts a page of the game on the screen, with the game's picture */
    static void show(MainActivity a, LinearLayout outer, Game g, GroupsPage page) {
        Bitmap own = Covers.bitmap(a, g);
        if (own != null) page.cover(new BitmapDrawable(a.getResources(), own));
        else GameMeta.loadControl(new File(g.gameDir), Edition.control(a, g), g.titleId, null, m -> { if (m.icon != null) page.cover(new BitmapDrawable(a.getResources(), m.icon)); });
        outer.addView(page, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        a.groupsPage = page;
    }

    /** What Home's menu for a game offers in the other looks: its picture and its name */
    static void looks(MainActivity a, LinearLayout pane, Game g, Runnable again) {
        LinearLayout card = Ui.add(pane, Ui.listCard(a), 0);
        card.addView(Covers.row(a, g, again).view);
        card.addView(new Ui.Setting(a, "✏️", Tx.s(R.string.home_rename_game), v -> a.renameGame(g, again)).value(g.name).chevron(a).view);
        if (Game.renamed(a, g)) card.addView(new Ui.Setting(a, "↩️", Tx.s(R.string.home_reset_name), v -> { Game.rename(a, g, ""); a.refresh(); again.run(); }).view);
    }
}
