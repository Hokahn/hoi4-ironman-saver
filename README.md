# HOI4 Savegame Manager: backup and restore for Hearts of Iron IV saves, with Ironman support

HOI4 Savegame Manager is a Windows tool. It backs up your Hearts of Iron IV saves automatically and restores any earlier state with one click. **It was made for Ironman games**, where HOI4 keeps only one save per game. It backs up normal saves too. Each save shows its ingame date, game version, mods and DLC set. The interface is in English or German (it follows your Windows language), in light or dark mode.

![HOI4 Savegame Manager main window in dark mode: the list of games on the left with mods and DLC set, the saves of "Ironman TNO Germany" with timeline, notes and star marks on the right](docs/main-window.png)

## Ironman support

- The program detects Ironman saves by the Ironman flag in the file, in text and binary format. The file name is a fallback.
- Each Ironman game gets its own folder.
- A crash or a corrupted file costs you one ingame month at most. You choose the interval.
- The hotkey Ctrl+Alt+S copies the latest Ironman save and marks it with a star. The program never deletes marked saves.
- The button Load + start restores the chosen state and starts the game. The program backs up the current state first.

The program only copies files. It never edits the game or its saves.

## Install

1. Download `HOI4SavegameManager.exe` from the [latest release](../../releases/latest). Put it in its own folder.
2. Start it. If Windows SmartScreen warns you (the file is not signed), click More information, then Run anyway.
3. Start the program before you play, or tick Start with Windows.
4. Play. Your games appear in the list as soon as HOI4 saves them.

You need Windows 10 or 11. The program needs no installer, no account and no internet connection.

## Tips for the best results

1. **Use the text save format.** Choose it in the HOI4 game settings. The program reads date, country, version, mods and DLC set from text saves. It backs up binary saves too, but shows no mods or DLCs for them.
2. **Save locally, not in the cloud.** Switch off Steam Cloud for HOI4 (Steam, Library, right-click Hearts of Iron IV, Properties, General, "Keep game saves in the Steam Cloud"). Saves of 100 MB and more sync slowly, and Steam can ask about conflicts at game start. If it asks, keep the local files.
3. Keep the backup folder on a normal drive, not in OneDrive or another sync folder. The default folder is `HOI4 Ironman Backups` in your user folder. You can change it in the settings.
4. Set the ingame autosave to monthly. Then the interval of one ingame month matches what HOI4 writes.

## Use it

1. The left list shows your games with country, latest save, save time, game version, mods and DLC set. The game you played last is on top.
2. Select a game. The Saves tab shows its saves with a timeline over the ingame years. The Mods tab shows the mods.
3. Select a save and press Load + start (or double-click). HOI4 may stay open if you are in the main menu. Then load the save from the game menu. In a running game, HOI4 would overwrite it again.
4. Press Ctrl+Alt+S during the game to back up and mark the latest save. A sound and a Windows notification confirm it.

Other buttons: Mark, Note (a short text such as "before Barbarossa"), Delete (to the recycle bin), Archive (hides a finished game), Remove game (all backups to the recycle bin, the game save stays) and Folder.

The search field filters by year, date and note. The backups are packed and about 7 times smaller (56 MB becomes 7 MB).

![The Mods tab: a numbered, filterable list of all mods of a save, with a comparison against the Paradox launcher playset](docs/mods-tab.png)

## Game version, mods and DLCs

Ironman saves usually load only in the HOI4 version that saved them. The program reads the installed version and marks saves from another version with a warning sign. When you load such a save, it explains how to select the old version in Steam (Betas tab).

Mods come from the `mods={...}` block of a text save. The save stores the mod names but no mod versions. The Mods tab lists them, filters them, copies the list and compares it with the active playset of the Paradox launcher (`dlc_load.json`). It works with 50 mods and more. When you load a save, the program warns you if the playset differs.

The save stores the DLC set as one number (`dlcs=...`). The program shows this number and marks saves where it differs from the newest save of the game. The program can't turn the number into DLC names, because Paradox doesn't document the encoding.

In the saves table, the column Differences shows a warning sign when a save has other mods or another DLC set than the newest save.

## Back up all saves

Tick Back up all saves in the settings, and the program saves normal games too. It groups them by country in a folder `Normal saves - <country>`. To restore one, the program writes the file `Normal saves - <country> (restored).hoi4`. Load it from the ingame menu.

![Settings: saves per game, interval in ingame months, hotkey, appearance, language, back up all saves, packing and backup folder](docs/settings.png)

## How the program finds saves

1. It reads the Ironman flag in the file, in binary and text format.
2. It matches the file name against the keywords in the settings (default `ironman`).
3. With Back up all saves, it takes every other finished save.
4. If Paradox changes the format and the program can't read date and country, it still backs up a matching file. It names the backup after the real time.

The program skips the temporary `_temp` saves of HOI4. It watches `Documents\Paradox Interactive\Hearts of Iron IV\save games` and the Steam Cloud folders.

## Settings

| Setting | Default |
|---|---|
| Saves per game (marked ones don't count) | 20 |
| Interval in ingame months (0 = every save) | 1 |
| Hotkey (click Change and press the keys) | Ctrl+Alt+S |
| Appearance (like Windows, light, dark) | like Windows |
| Language (automatic, Deutsch, English, applies after a restart) | automatic |
| Also back up if the file name contains (comma separated) | ironman |
| Back up all saves (also non-Ironman) | off |
| Store new saves packed | on |
| Keep running next to the clock when closed | on |
| Backup folder | `C:\Users\<name>\HOI4 Ironman Backups` |

## Good to know

- The program backs up only what HOI4 writes to disk. In Ironman that is the autosave and the save on exit. The hotkey copies the last written save, not the exact moment on the screen.
- While HOI4 isn't running, the program checks once a minute. That saves resources.
- If you continue an older save after loading, the program backs up the new timeline from its first save.
- In fullscreen, Windows often shows notifications only after the game (Focus Assist). The sound plays at once.
- Only one copy runs. A second start brings the window to the front. To quit, right-click the tray icon and choose Quit.
- The settings are in `%APPDATA%\HOI4IronmanSaver\einstellungen.json`. The folder name comes from earlier versions.

## Frequently asked questions

### Is there an Ironman autosave or backup tool for Hearts of Iron IV?

Yes, this one. HOI4 Ironman mode allows one save per game, and this tool keeps a history of it.

### Does it work with mods such as The New Order, Kaiserreich or Millennium Dawn?

Yes. It backs up saves of modded games like any other save. With text saves, it shows the mod names of each save.

### Does it work with Steam Cloud and OneDrive?

It watches the Documents folder (also when you moved it to OneDrive) and the Steam Cloud folders. For the best results, use local saves and keep the backup folder out of OneDrive.

### Does it change the game?

No. It copies save files only. Restoring an old backup is your decision. Whether that fits your idea of Ironman is up to you.

### Does it work after a HOI4 update?

The program marks saves of older versions with a warning sign. If Paradox changes the save format, the program falls back to the file name.

### Is it safe? Is it open source?

Yes. It is one Python file under the MIT license. It has no dependencies, uses no network and collects no data.

### Does it run on Linux or Mac?

No. It runs on Windows only.

## Run from source

Python 3.10 or newer is enough. Double-click `SavegameManager.pyw`. The self-test is `python SavegameManager.pyw --test`. Build the .exe with `build_exe.bat`.

## License

[MIT](LICENSE). Hearts of Iron IV is a trademark of Paradox Interactive. This is an unofficial fan tool.

<sub>Keywords: HOI4 savegame manager, HOI4 save manager, HOI4 Ironman autosave, Hearts of Iron 4 save backup, Hearts of Iron IV Ironman backup, HOI4 restore save, HOI4 mod save, The New Order, HOI4 save game tool, HOI4 hotkey save, Windows tool, Steam, Paradox Interactive.</sub>
