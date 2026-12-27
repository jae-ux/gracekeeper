# Gracekeeper 1.0

Back up, edit and restore your Elden Ring save on PS5. No jailbreak.

This is a modified version of Save Garage, not the official one, and NotHGM doesn't support it.
Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
([support Save Garage](https://savegarage.dev/support)). Not affiliated with FromSoftware, Bandai Namco or Sony.

## Download

**[Download for Mac](https://github.com/jae-ux/gracekeeper/releases/latest/download/Gracekeeper-Mac.zip)** | **[Download for Windows](https://github.com/jae-ux/gracekeeper/releases/latest/download/Gracekeeper-Windows.zip)**

## Features

- See your level, stats, runes, inventory, graces and bosses beaten
- Backs up your save automatically every time it connects to your PS5
- Name your backups, copy them to your Desktop or put one back
- Add weapons, armor, talismans, spells, spirit ashes, buffs, flask upgrades, materials and more
- Set your runes and stats
- Reveal the map and unlock open-world graces
- Turn sites of grace, summoning pools and colosseums on or off, and kill or revive bosses (experimental)
- Check what you still need for locked areas and quests

No arrows, Ashes of War or throwing pots. PS5 only.

## Screenshots

| My Save | Gear |
|---|---|
| ![Your stats and items](screenshots/my-save.png) | ![Gear, spells and items](screenshots/gear.png) |
| **Quests** | **Locked areas** |
| ![Questlines](screenshots/quests.png) | ![What each area needs](screenshots/areas.png) |
| **Map unlock** | **Runes** |
| ![Map unlock](screenshots/map.png) | ![Set your runes](screenshots/runes.png) |
| **World** | |
| ![Bosses, graces, pools and colosseums](screenshots/world.png) | |

## Read this first

- Play offline. Set System > Network > Launch setting to Play Offline. An edited save can get you banned online.
- Your save is uploaded to GarlicSaves (https://garlicsaves.com) to unlock it, so you need your own account there.
- Putting a save back means deleting the one on your PS5 first. Keep a backup.
- Item editing hasn't been tested much. Try one change before doing a bunch.

## How to use

1. Mac: unzip and open Gracekeeper. If macOS blocks it, go to System Settings > Privacy & Security > Open Anyway.
   Windows: unzip the whole folder and run Gracekeeper.exe. If Windows warns you, More info > Run anyway.
   The app isn't signed, and the Windows version hasn't been tested on a real PC yet.
2. Go to Connect and press Get my save. The first time, on your PS5 open Settings > System > System Software >
   Data Transfer and pick Gracekeeper Pairing.
3. Make your changes and press Send changes to PS5. Delete the save on the PS5 when it asks, then in Data Transfer
   pick Gracekeeper and tick only User data.
4. After you've played, press Get my save again before editing, or you'll lose that progress.

**Quest progress (experimental).** On the Quests tab you can have your ticks written into the save. It only marks talking steps, never gives quest items or beats bosses, is not tested in game and can break a questline. Back up first.

## Support my work

Gracekeeper is free. If you want to tip me for my projects:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/jaemadeit)

## Found a bug?

[Report it here](https://github.com/jae-ux/gracekeeper/issues/new?template=bug_report.yml). You need a free GitHub account.

## Credits

- [Save Garage](https://github.com/NotHGM/save-garage) by [NotHGM](https://github.com/NotHGM). If you like this, [support the original](https://savegarage.dev/support).
- [Everyone Save Garage builds on](https://github.com/NotHGM/save-garage/blob/main/CREDITS.md), including [gta6-save-editor](https://github.com/CoreyLyu76/gta6-save-editor) by CoreyLyu76 and [GarlicTransfer](https://github.com/earthonion/GarlicTransfer) by earthonion
- [GarlicSaves](https://garlicsaves.com) unlocks and locks the save
- [ER-Save-Editor](https://github.com/ClayAmore/ER-Save-Editor) by ClayAmore for item layouts (MIT)
- [er-save-manager](https://github.com/Hapfel1/er-save-manager) by Hapfel for quest progress and boss flags (from its MIT-licensed version)
- [eldenring-api](https://github.com/deliton/eldenring-api) by deliton for item stats (MIT)
- [Elden Ring Wiki](https://eldenring.fandom.com) for item pictures, loaded while you use the app

GPL v3, see [LICENSE](LICENSE) and [NOTICE](NOTICE). This repo has the Elden Ring files added to Save Garage (commit 7bd60a4).
