# Asterwake wiki

Asterwake runs Switch and Switch 2 games from your own dumps on Android phones. It emulates no hardware: the game's own ARM64 code runs on the phone's CPU, and Asterwake supplies the system services the game calls and translates its graphics to Vulkan. The goal is for every Switch and Switch 2 game to work without a game profile. In theory any game should, but each one needs testing, and only a small number has been tested so far. This wiki is for players: how to install, set up, play and fix things. It is unofficial and experimental, and not affiliated with Nintendo, nxnative or Eden.

![Donkey Kong Bananza on Asterwake](images/donkey-kong-bananza.jpg)

![Asterwake Home: recent games on the left, the chosen game with Play and Options on the right](images/home-launcher.jpg)

## Start here

New? Follow the [Quick start](Quick-Start). New words are explained in the [Glossary](Glossary). The longer path:

1. Check the [requirements](Installation#what-you-need) for Android 13 or newer, 64-bit ARM, Vulkan 1.3 and memory advice.
2. [Install the app](Installation).
3. [Add and Prepare your game](First-Start-and-Prepare).
4. [Play](Playing).

## Pages

| Topic | Pages |
|---|---|
| Setup | [Quick start](Quick-Start), [Glossary](Glossary), [Installation](Installation), [First start and Prepare](First-Start-and-Prepare), [Updates](Updates), [Live shader building](Live-Shader-Building) |
| Playing | [Playing](Playing), [Saves and storage](Saves-and-Storage), [GPU drivers](GPU-Drivers) |
| Settings and speed | [Settings overview](Settings-Overview), [Getting higher FPS](Getting-Higher-FPS), [Heat and battery](Heat-and-Battery), [Cheats](Cheats), [Mods](Mods) |
| Games | [Games](Games) |
| Devices | [Device reports](Device-Reports), [Tested devices](Tested-Devices) |
| Problems | [Troubleshooting](Troubleshooting), [FAQ](FAQ) |

## Good to know

- Home shows **Your games** for up to six games. With more, look for **All games**, **Recent** (up to six ready games you’ve played, most recent first) and **New** (ready games you haven’t played). **Getting ready** shows work in progress. [Playing](Playing) explains where to find the progress card.
- The only official place is [github.com/Link-248/asterwake](https://github.com/Link-248/asterwake). Download the APK only from its [releases](https://github.com/Link-248/asterwake/releases). Nobody connected to the project will ask you for money, keys or game files.
- Use games dumped from your own console. [Installation](Installation) lists the file formats. Asterwake includes no games, firmware or keys.
- Questions and reports go to [issues](https://github.com/Link-248/asterwake/issues).
