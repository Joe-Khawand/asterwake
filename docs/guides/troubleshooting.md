# Troubleshooting

Back to the [guides](README.md).

## Can this phone run it?

Settings › **Help** › **Can this phone run it?** checks whether this phone can run your games: Android, memory, file access, storage,
the GPU and its driver, and each game's own needs. An item that needs fixing has a button that opens the right place
(for example **Allow file access**). **Run again** checks again; **Share** and **Copy report** give you the report for
an issue.

This screen checks the default GPU driver. A game can use a different driver, which Asterwake checks at launch.
To see which driver a game will use, open its **Options** and look under **Speed** › **Graphics driver**.

## Share a log

Each game start writes a log. To send it:

- the game's **Options** › **Files and mods** › **Share a log**: that game's newest log, or
- Settings › **Help** › **Share a log**: the newest log of any game.

For a GPU preparation failure, open **Details** on the Prepare card and attach `gpu.log` from the listed logs folder.
If `gpu.log` was never created, attach `pack.log` from the same folder.

## Common problems

- **The game is not on the list:** tap **Add game** or **+**. The list under Settings › **Help** shows built-in profiles. Other games can work too.
- **Not in this app version:** check for an app update. A pack made with a profile may still need it.
- **Untested version:** you can choose **Try anyway** if offered. The game may look wrong or stop.
- When Android reports severe heat or worse, preparation pauses at the next safe point. The card says **Too hot. Goes on once cooled** and shows the percentage. Preparation resumes by itself at light heat or lower, or after ten minutes in a row at moderate heat.
- **Paused:** if you paused setup, tap **Resume**. If a game is running, stop playing to continue.
- In 2.0.0, the app waits to install an update if a game, preparation or save operation is running. **Update not installed** says “A game, a preparation or a save backup is still running. Stop it or let it finish, then retry.” Tap **Retry** when it finishes, or **Cancel**.
- **Could not prepare:** read the card and use **Retry** if offered. Close other apps if the phone ran out of memory, and
  free space if the storage is full.
- **If the picture looks wrong or the game crashes**, save the log before restarting. Try another
  [GPU driver](gpu-drivers.md#pick-a-driver) for that game and report whether it helped.
- **The RAM figure looks high.** In the performance overlay, **App** shows the game process's resident memory and
  **sRam** shows how much RAM is in use across the device. If you report a sudden increase, include both readings
  before and after the change and attach the game log.
- **The phone gets hot and the frame rate drops:** let it cool down; a phone cooler helps.

## Opening an issue

Open an [issue](https://github.com/Link-248/asterwake/issues/new/choose) with the form. It asks for:

- what happened, and what you did just before;
- the phone, its chip and RAM, and the Android version;
- the game's GPU driver (**Options** › **Speed** › **Graphics driver**), including the version for a custom driver.
- the game's title ID and version, and the Asterwake release;
- the **Can this phone run it?** result (**Copy report**);
- the log (**Share a log**).

Screenshots or a short video help for a wrong picture. Questions and "it runs on my phone" reports go to
[issues](https://github.com/Link-248/asterwake/issues). Please don't attach, offer or link game files, keys
or firmware.
