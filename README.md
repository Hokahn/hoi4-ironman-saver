# HOI4 Savegame Manager – automatic backup and restore for Hearts of Iron IV saves, with full Ironman support

**A free Windows tool that backs up your Hearts of Iron IV (HOI4) saves automatically and lets you browse and restore any earlier state with one click.** It was built for **Ironman games**, where HOI4 allows only a single save per game, and it works for normal saves too. Every save is listed with its ingame date, game version, **active mods** and DLC set. English and German user interface (follows your Windows language), light and dark theme.

![HOI4 Savegame Manager main window in dark mode: the list of games on the left, the saves of "Ironman TNO Germany" with ingame timeline, notes, star marks and game version on the right. The game list shows mods and DLC set per game](docs/main-window.png)

## ★ Ironman support

- **Ironman saves are detected by the Ironman flag in the file**, in the text and the binary save format, and by file name as a fallback. Every Ironman game gets a folder of its own.
- **One save per game is no longer a risk:** a crash, a corrupted file or a bad decision costs you one ingame month at most (the interval is yours to choose).
- **Hotkey (Ctrl+Alt+S):** copies the latest Ironman save and marks it with ★. Marked saves are never deleted automatically.
- **Restore with one click:** *Load + start* puts the chosen state back and starts the game. The current state is backed up first.
- The program only copies files. It never edits the game or its saves.

## Features

- **Automatic backups** at the interval you choose (default: every ingame month), newest *N* saves kept (default 20).
- **Back up all saves (option):** also normal, non-Ironman saves, grouped by country so the list stays tidy.
- **Mods and DLCs per game:** the game list shows the mods (name or count) and the DLC set of the newest save. The **Mods tab** lists every mod of the selected save in a searchable list (also with 50+ mods), compares it with the active launcher playset and copies the list to the clipboard. In the saves table, *Differences* marks ⚠ any save whose mods or DLC set differ from the newest one.
- **Warning on load:** if the mods active in the Paradox launcher differ from the mods of the save, you are told which playset to choose.
- **Game version check:** ⚠ when a save was made with another HOI4 version, with a hint how to select the matching version in Steam (Betas tab).
- **Browse visually:** games on the left, saves on the right with a **timeline** over the ingame years, real creation time, note and size.
- **Notes and search** per save, for example "before Barbarossa".
- **Packed backups:** about 7× smaller (56 MB → 7 MB). Large mod saves (for example 170 MB) benefit most.
- **Light on resources:** while HOI4 is not running it only checks once a minute. Runs in the tray, optional *Start with Windows*.
- **Archive or remove** finished games, deleted backups go to the recycle bin.

![The Mods tab: numbered, filterable list of all mods of a save, with a comparison against the Paradox launcher playset](docs/mods-tab.png)

![Settings: saves per game, interval in ingame months, hotkey, appearance, language, back up all saves, packing and backup folder](docs/settings.png)

## Tips for the best results

1. **Use the text save format, not binary.** In the HOI4 game settings, choose the *text* save format. Text saves let the program read the ingame date, country, game version, **mods and DLC set**. Binary saves are still backed up and show date, country and version, but no mods or DLCs.
2. **Save locally, not into the cloud.** Switch off Steam Cloud for HOI4 (Steam → Library → right-click *Hearts of Iron IV* → Properties → General → *Keep game saves in the Steam Cloud*). Saves are then written only to `Documents\Paradox Interactive\Hearts of Iron IV\save games`. Cloud sync of 100+ MB saves is slow and can start conflicts at game start (Steam asks which files to keep: choose the local ones).
3. **Keep the backup folder on a normal drive, not in OneDrive** or another sync folder. The default is `HOI4 Ironman Backups` in your user folder; you can change it in the settings.
4. **Set the in-game autosave to monthly**, so the "1 ingame month" interval matches what HOI4 writes.
5. Start the program **before** you play, or tick **Start with Windows**.

## Download and install

1. Open **[Releases](../../releases/latest)** and download `HOI4SavegameManager.exe`. Put it in a folder of its own and start it. Windows SmartScreen may warn because the file is not signed: click *More information → Run anyway*.
2. Play. Your games appear in the list as soon as they are saved.

No installer, no account, no internet connection. It needs Windows 10 or 11.

## How to use it

1. The left list shows your games with country, latest save, when it was last saved and the game version. The most recently played game is on top.
2. Select a game, then a save on the right. Press **Load + start** (or double-click). HOI4 has to be closed for this.
3. **Ctrl+Alt+S** (also during the game) copies the latest Ironman save and marks it with ★. A sound and a Windows notification confirm it.

Buttons: **★ Mark**, **Note …**, **Delete** (recycle bin), **Archive** (hides a finished game; *Show archived* brings it back), **Remove game** (all backups to the recycle bin, the game save stays), **Folder**.

## How saves are detected

1. By the Ironman flag in the file, in the binary and the text save format.
2. By file name: every save whose name contains one of the keywords in the settings (default `ironman`) is backed up too.
3. With *Back up all saves*: every other finished save as well, in a folder `Normal saves - <country>`. Restoring one of these writes a file `Normal saves - <country> (restored).hoi4` that you load from the in-game menu.
4. If Paradox changes the format so much that date and country cannot be read any more, a matching file is still backed up, named after the real time. HOI4's temporary `_temp` saves are skipped.

## Game version, mods and DLCs

- Ironman saves usually load only in the HOI4 version they were saved with. The program reads the installed version and shows ⚠ for saves from another version.
- Mods are listed by name from the `mods={…}` block of a text save. The save stores no mod versions. On load, the names are compared with the active playset of the launcher (`dlc_load.json`).
- The DLC set is stored in the save as a single number (`dlcs=…`). The program shows it as is and flags changes. Mapping the number to DLC names is not possible reliably, because the encoding is not documented.

## Settings

| Setting | Default |
|---|---|
| Saves per game (marked ones do not count) | 20 |
| Interval in ingame months (0 = every save) | 1 |
| Hotkey: click *Change …* and press the keys | Ctrl+Alt+S |
| Appearance: like Windows, light or dark | like Windows |
| Language: automatic, Deutsch, English (applies after a restart) | automatic |
| Also back up if the file name contains (comma separated) | ironman |
| Back up all saves (also non-Ironman) | off |
| Store new saves packed | on |
| Keep running next to the clock when closed | on |
| Backup folder | `C:\Users\<name>\HOI4 Ironman Backups` |

## Good to know

- Watched folders: `Documents\Paradox Interactive\Hearts of Iron IV\save games` and the Steam Cloud folders.
- The program can only back up what HOI4 writes to disk. In Ironman that is the autosave and the save on exit. The hotkey also copies the last written save, not the exact moment on screen.
- If you continue an older save after loading, the new timeline is backed up from its first save on.
- In fullscreen, Windows often shows notifications only after the game (Focus Assist). The sound plays immediately.
- Only one copy runs. A second start brings the window to the front. Quit: right-click the tray icon → *Quit*.
- Settings live in `%APPDATA%\HOI4IronmanSaver\einstellungen.json` (the folder name is kept from earlier versions).

## Frequently asked questions

**Is there an Ironman autosave or backup tool for Hearts of Iron IV?**
Yes, this one. HOI4 Ironman mode allows only one save per game; this tool keeps a history of it.

**Does it work with mods such as The New Order, Kaiserreich or Millennium Dawn?**
Yes. Saves of modded games are backed up like any other, and with text saves the mod names are shown per save.

**Does it work with Steam Cloud and OneDrive?**
It watches the Documents folder (also when moved to OneDrive) and the Steam Cloud folders. For the best results use local saves, see the tips above, and keep the *backup* folder out of OneDrive.

**Does it change the game?**
No. It never edits the game or its files, it only copies save files. Restoring an old backup is your own decision; whether that fits your idea of Ironman is up to you.

**Will it work after a HOI4 update?**
Saves from older versions are listed with a ⚠ warning. If Paradox changes the save format, the detection falls back to the file name.

**Is it safe? Is it open source?**
Yes. It is a single Python file under the MIT license, with no dependencies, no network access and no data collection.

**Does it work on Linux or Mac?**
No, Windows only.

## Run from source

Python 3.10+ is enough, no extra packages: double-click `SavegameManager.pyw`. Self-test: `python SavegameManager.pyw --test`. Build the .exe with `build_exe.bat`.

## License

[MIT](LICENSE). Hearts of Iron IV is a trademark of Paradox Interactive; this is an unofficial fan tool.

<sub>Keywords: HOI4 savegame manager, HOI4 save manager, HOI4 Ironman autosave, Hearts of Iron 4 save backup, Hearts of Iron IV Ironman backup, HOI4 restore save, HOI4 mod save, The New Order, HOI4 save game tool, HOI4 hotkey save, Windows tool, Steam, Paradox Interactive.</sub>
