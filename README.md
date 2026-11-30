# HOI4 Ironman Saver – automatic Ironman save backup and restore for Hearts of Iron IV

**A free Windows tool that backs up your Hearts of Iron IV (HOI4) Ironman saves automatically** and lets you browse and restore any earlier state with one click. It is an *Ironman autosave manager* for people who want a safety net after a crash, a corrupted save, or a bad decision, without leaving Ironman mode. English and German user interface (follows your Windows language, switchable in the settings), light and dark theme.

![HOI4 Ironman Saver main window in dark mode: the list of Ironman games on the left, the saves of the selected game with an ingame timeline, notes and star marks on the right](docs/main-window.png)

## Features

- **Automatic backups** of every Ironman game, one folder per game, at the interval you choose (default: every ingame month). Keeps the newest *N* saves (default 20).
- **Browse visually:** games on the left, saves on the right with ingame date, real creation time, note, game version and size, plus a **timeline** over the ingame years.
- **One-click restore:** select a save, press *Load + start*. The current state is backed up first.
- **Hotkey (Ctrl+Alt+S, changeable):** copies the latest Ironman save and marks it with ★. Marked saves are never deleted automatically.
- **Notes and search** per save, for example "before Barbarossa".
- **Game version check:** warns with ⚠ when a save was made with another HOI4 version and explains how to select the matching version in Steam (Betas tab).
- **Packed backups:** about 7× smaller (56 MB → 7 MB).
- **Light on resources:** while HOI4 is not running it only checks once a minute.
- **Runs in the tray** next to the clock, optional *Start with Windows*.
- **Archive or remove** finished games, deleted backups go to the recycle bin.
- **Robust detection:** recognises Ironman saves by their header (binary and text format) and by file name, skips temporary `_temp` saves, and keeps working if Paradox changes the format.

![Settings: saves per game, interval in ingame months, hotkey, appearance, language, packing and backup folder](docs/settings.png)

## Download and install

1. Open **[Releases](../../releases/latest)** and download `HOI4IronmanSaver.exe`. Put it in a folder of its own and start it. Windows SmartScreen may warn because the file is not signed: click *More information → Run anyway*.
2. Start it **before** you play HOI4. Easier: tick **Start with Windows**, then it runs quietly in the tray from login on.
3. Play. Your Ironman games appear in the list as soon as they are saved.

No installer, no account, no internet connection. It needs Windows 10 or 11.

## How to use it

1. The left list shows your Ironman games with country, latest save, when it was last saved and the game version. The most recently played game is on top.
2. Select a game, then a save on the right. Press **Load + start** (or double-click). HOI4 has to be closed for this.
3. **Ctrl+Alt+S** (also during the game) copies the latest Ironman save and marks it with ★. A sound and a Windows notification confirm it.

Buttons: **★ Mark** (never deleted automatically), **Note …**, **Delete** (recycle bin), **Archive** (hides a finished game; *Show archived* brings it back), **Remove game** (all backups to the recycle bin, the game save stays), **Folder**.

## How Ironman saves are detected

1. By the Ironman flag in the file, in the binary and the text save format.
2. By file name: every save whose name contains one of the keywords in the settings (default `ironman`) is backed up too.
3. If Paradox changes the format so much that date and country cannot be read any more, a matching file is still backed up, named after the real time.

## Game version

Ironman saves usually load only in the HOI4 version they were saved with. The program reads the installed version and shows ⚠ for saves from another version. When you load one, it explains how to choose the matching older version in Steam (Library → right-click *Hearts of Iron IV* → Properties → Betas).

## Settings

| Setting | Default |
|---|---|
| Saves per game (marked ones do not count) | 20 |
| Interval in ingame months (0 = every save) | 1 |
| Hotkey: click *Change …* and press the keys | Ctrl+Alt+S |
| Appearance: like Windows, light or dark | like Windows |
| Language: automatic, Deutsch, English (applies after a restart) | automatic |
| Also back up if the file name contains (comma separated) | ironman |
| Store new saves packed | on |
| Keep running next to the clock when closed | on |
| Backup folder | `C:\Users\<name>\HOI4 Ironman Backups` |

## Good to know

- Watched folders: `Documents\Paradox Interactive\Hearts of Iron IV\save games` and the Steam Cloud folders. Only Ironman saves are backed up.
- The program can only back up what HOI4 writes to disk. In Ironman that is the autosave (set the interval in the game under *Settings → Autosave*, **monthly** matches the default) and the save on exit. The hotkey also copies the last written save, not the exact moment on screen.
- If you continue an older save after loading, the new timeline is backed up from its first save on.
- With Steam Cloud saves, Steam may ask about a conflict at startup. Choose the **local** files.
- In fullscreen, Windows often shows notifications only after the game (Focus Assist). The sound plays immediately.
- Only one copy runs. A second start brings the window to the front. Quit: right-click the tray icon → *Quit*.
- Settings live in `%APPDATA%\HOI4IronmanSaver\einstellungen.json`.

## Frequently asked questions

**Is there an Ironman autosave or backup tool for Hearts of Iron IV?**
Yes, this one. HOI4 Ironman mode allows only one save per game; this tool keeps a history of it.

**Does it work with Steam Cloud and OneDrive?**
It watches both the Documents folder (also when moved to OneDrive) and the Steam Cloud folders. Keep the *backup* folder out of OneDrive.

**Does it change the game?**
No. It never edits the game or its files, it only copies save files. Restoring an old backup is your own decision; whether that fits your idea of Ironman is up to you.

**Will it work after a HOI4 update?**
Saves from older versions are listed with a ⚠ warning. If Paradox changes the save format, the detection falls back to the file name.

**Is it safe? Is it open source?**
Yes. It is a single Python file under the MIT license, with no dependencies, no network access and no data collection.

**Does it work on Linux or Mac?**
No, Windows only.

## Run from source

Python 3.10+ is enough, no extra packages: double-click `IronmanSaver.pyw`. Self-test: `python IronmanSaver.pyw --test`. Build the .exe with `build_exe.bat`.

## License

[MIT](LICENSE). Hearts of Iron IV is a trademark of Paradox Interactive; this is an unofficial fan tool.

<sub>Keywords: HOI4 Ironman autosave, Hearts of Iron 4 save backup, HOI4 save manager, Hearts of Iron IV Ironman backup, HOI4 restore save, HOI4 save game tool, HOI4 hotkey save, Windows tool, Steam, Paradox Interactive.</sub>
