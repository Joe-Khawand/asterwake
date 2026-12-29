# Troubleshooting

Back to the [guides](README.md).

## Can this phone run it?

Settings › **Help** › **Can this phone run it?** checks whether this phone can run your games: Android, memory, file access, storage,
the GPU and its driver, and each game's own needs. An item that needs fixing has a button that opens the right place
(for example **Allow file access**). **Run again** checks again; **Share** and **Copy report** give you the report for
an issue.

This screen checks the default GPU driver. A game can use a different driver, which Asterwake checks at launch.
To see which driver a game will use, open its **Options** and look under **Speed** › **Graphics driver**.

## Report a problem privately

In Asterwake 2.0.4, **Report a problem** opens a draft for the maintainers. You can send it without a GitHub account.

- **While playing**, open the game menu to report the current run. For a wrong picture or a slowdown, describe the scene and how to reach it.
- **After a crash**, tap **Report a problem** when the launcher comes back. A failed start can be reported even if the game never wrote a log.
- **During Prepare**, tap **Report a problem** under the error or open **More** on the progress screen. It includes the step and the available details from that attempt.
- **Later**, use **Settings › Help › Report a problem** for the latest session or current Prepare job, or the game's **Options › Files and mods › Report a problem** for that game's latest run. Do this before starting another run.

Add what you did, what happened and what you expected. You can attach up to two pictures. **Review report** shows the filtered text, including available game settings, play time, device and driver details. Check your note and pictures for personal details. Saves and game files stay on the device.

**Send** queues a private GitHub issue. If you're offline, Asterwake retries later. Look under **Settings › Help › Report a problem** for the report ID, delivery status and the option to cancel waiting reports. Keep the ID for follow-up.

Automatic crash reporting is off by default. Turn it on there to send future game crashes without notes or pictures. Turning it off removes waiting automatic reports. A report already uploading can still arrive.

## Share a log

**Share a log** opens Android's share sheet. You choose the recipient. Check the log for private information before sharing it.

Each game start writes a log. To send it:

- the game's **Options** › **Files and mods** › **Share a log**: that game's newest log, or
- Settings › **Help** › **Share a log**: the newest log of any game.

For a GPU preparation failure, open **Details** on the Prepare card and attach `gpu.log` from the listed logs folder.
If `gpu.log` was never created, attach `pack.log` from the same folder.

## Common problems

- **The game is not on the list:** tap **Add game** or **+**. The list under Settings › **Help** shows built-in profiles. Other games can work too.
- **Not in this app version:** check for an app update. A pack made with a profile may still need it.
- **Untested version:** you can choose **Try anyway** if offered. The game may look wrong or stop.
- Android manages the device’s temperature. You can pause preparation at any time.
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

The [GitHub issue form](https://github.com/Link-248/asterwake/issues/new/choose) creates a **public** issue. You can use it for public discussion or if private reporting is unavailable. Include the following details.

- what happened, and what you did just before;
- the phone, its chip and RAM, and the Android version;
- the game's GPU driver (**Options** › **Speed** › **Graphics driver**), including the version for a custom driver.
- the game's title ID and version, and the Asterwake release;
- the **Can this phone run it?** result (**Copy report**);
- the log (**Share a log**).

Screenshots or a short video help for a wrong picture. Questions and "it runs on my phone" reports go to
[issues](https://github.com/Link-248/asterwake/issues). Please don't attach, offer or link game files, keys
or firmware.
