package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import java.io.File;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;

/** The launcher's one screen as the features below it see it (MainActivity). They know nothing else of it, so what they need from Home is named here */
abstract class HomeScreen extends Activity {
    // What a feature keeps with the screen, also while the system's picker is open (MainActivity saves the picks: they can outlive this process)
    final List<AlertDialog> saveDialogs = new ArrayList<>();
    Bundle pendingSave, pendingMod;
    Ui.Setting modsRow;

    private final Map<Class<?>, Object> parts = new HashMap<>();
    /** One object of a feature for as long as this screen lives */
    <T> T part(Class<T> type, Supplier<T> make) { return type.cast(parts.computeIfAbsent(type, t -> make.get())); }

    abstract void error(String message);
    abstract void refresh();
    abstract void openLink(String url);
    abstract void shareLog(File log, File digest);

    // The pages
    /** The Advanced page in place of the current one (AdvancedPage); Back returns to it */
    abstract void openAdvanced(String titleId, String name);
    /** The game's page at its top (another tab) */
    abstract void gameSettingsTop();
    /** The large page of a game that is getting ready */
    abstract void openWork(Game g);
    abstract void manageGame(Game g);
    abstract void leaveUsers();
    abstract void usersEdit(String uid);
    abstract void usersBack();
    abstract void userChanged();
    abstract void rebuildUsers();

    // Games
    abstract void launch(Game card);
    abstract void addGame();
    abstract Game cardFor(File game, String id);
    abstract void pickPackFor(File game, String id);
    abstract void pickFolder(int request, String title);
    /** Asks for All files access where the game (null: any) can't be read without it. → whether it asked */
    abstract boolean needAccess(File game);
    abstract void resumeImport();
    abstract void imported(List<File> made);
    abstract void copied(File game);
    abstract void askImportFile(File input, String why, boolean base);
    abstract boolean backToOriginal(File game, boolean ask);

    // What runs
    /** The line of games that wait changed */
    abstract void lineChanged();
    abstract void verifyTick();
    abstract void modTick();
    /** Whether Home still looks at its games */
    abstract boolean checking();
    /** Whether a game is being prepared, or a pack exported or imported */
    abstract boolean preparing();
    /** Whether an update may be handed to the installer: not while a game is about to take the screen or Home is in the background */
    abstract boolean canInstall();
    abstract boolean homeForeground();
}
