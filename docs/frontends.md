# Front ends

## Starting a game

On Android, send a game path or an existing Home card's title ID to the exported `.Launch` alias. For example, with the test app installed and the game on Home, run

```sh
adb shell am start -n dev.nxnative.android/.Launch --es title_id 040074A01BF12000
```

The release component is `dev.asterwake.android/.Launch`. If the game needs preparation or access to its files, the launcher opens Home. See [Android front ends](../android/FRONTENDS.md) for URI formats and returning to the front end.

## Saved choices

The launcher manages [settings](settings.md), pack folders and [saves](guides/saves.md). A front end cannot select a save folder.

## Linux

The [Linux host](../linux/README.md#run) uses SDL3 for its window and input.
