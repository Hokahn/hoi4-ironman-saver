"""HOI4 Savegame Manager: backs up Hearts of Iron IV saves (Ironman and normal) automatically, lets you browse and restore them.

Start without arguments for the GUI, with --test for the self-check.
"""
import os, sys, re, json, time, gzip, queue, shutil, struct, threading, ctypes, winreg, winsound
from collections import namedtuple
from ctypes import wintypes

APP = 'HOI4 Savegame Manager'
AUTOSTART_NAME = 'HOI4 Ironman Saver'  # registry value of earlier versions, kept so existing autostart entries still work
STEAM_ID = '394360'
CONF = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 'HOI4IronmanSaver', 'einstellungen.json')
DEFAULTS = dict(keep=20, months=1, hotkey='Strg+Alt+S', pack=True, tray=True, theme='system', tray_hint=False, names='ironman', lang='auto', all_saves=False,
                folder=os.path.join(os.path.expanduser('~'), 'HOI4 Ironman Backups'))
THEMES = {'system': 'Wie Windows', 'hell': 'Hell', 'dunkel': 'Dunkel'}
# modifier flags and virtual-key codes for RegisterHotKey
MODS = {'Strg': 0x2, 'Alt': 0x1, 'Shift': 0x4, 'Win': 0x8}
KEYS = {**{chr(c): c for c in range(0x30, 0x3A)}, **{chr(c): c for c in range(0x41, 0x5B)},
        **{f'F{i}': 0x6F + i for i in range(1, 25)}, **{f'Num {i}': 0x60 + i for i in range(10)},
        'Leertaste': 0x20, 'Bild auf': 0x21, 'Bild ab': 0x22, 'Ende': 0x23, 'Pos1': 0x24,
        'Einfg': 0x2D, 'Entf': 0x2E, 'Pause': 0x13, 'Druck': 0x2C, 'Rollen': 0x91}
KEY_NAMES = {v: k for k, v in KEYS.items()}
MODIFIER_VKS = (0x10, 0x11, 0x12, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5)
RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
MARK = ' - markiert'
RESTORED = ' (restored)'
EXTS = ('.hoi4.gz', '.hoi4')  # packed backups, and unpacked ones from older versions
POLL = 3          # seconds between folder scans while HOI4 runs
GAME_CHECK = 60   # seconds between checks whether HOI4 runs
AFTER_GAME = 150  # keep scanning this long after the last time HOI4 was seen (exit save)
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]  # HOI4 has no leap years

Info = namedtuple('Info', 'country date ironman version mods dlcs', defaults=((), None))    # date = (year, month, day, hour)
Backup = namedtuple('Backup', 'path info mtime size marked')


# ------------------------------------------------------------------ language
EN = {  # German source text -> English (German is the source language, texts are looked up here)
    # main window
    'Einstellungen': 'Settings', 'Mit Windows starten': 'Start with Windows', 'HOI4 starten': 'Start HOI4',
    'Spiele': 'Games', 'Spiel': 'Game', 'Land': 'Country', 'Neuester Stand': 'Latest save', 'Zuletzt gespeichert': 'Last saved',
    'Spielversion': 'Game version', 'Stände': 'Saves', 'Archivierte zeigen': 'Show archived', 'Spiel entfernen': 'Remove game',
    'Archivieren': 'Archive', 'Zurückholen': 'Restore', 'nur ★': 'only ★', 'Suche (Jahr, Datum, Notiz):': 'Search (year, date, note):',
    'Ingame-Datum': 'Ingame date', 'Notiz': 'Note', 'Erstellt am': 'Created', 'Grösse': 'Size',
    '▶  Laden + starten': '▶  Load + start', 'Nur laden': 'Load only', '★ Markieren': '★ Mark', 'Notiz …': 'Note …',
    'Löschen': 'Delete', 'Ordner': 'Folder', 'Noch keine Stände.': 'No saves yet.',
    '● Überwacht die Spielstände': '● Watching the saves',
    '○ Ruht – schaut jede Minute, ob HOI4 läuft': '○ Idle – checks once a minute whether HOI4 runs',
    '  (archiviert)': '  (archived)',
    # tray and notifications
    'Öffnen': 'Open', 'Aktuellen Stand markiert sichern': 'Back up and mark the current save', 'Beenden': 'Quit',
    'Nichts gesichert': 'Nothing saved', 'Kein Ironman-Spielstand gefunden.': 'No Ironman save found.',
    'Stand markiert gesichert': 'Save marked and backed up', '(Format unbekannt)': '(unknown format)',
    # dialogs
    'Bitte zuerst einen Stand auswählen.': 'Please select a save first.',
    'Diesen Stand in den Papierkorb verschieben?': 'Move this save to the recycle bin?',
    'Notiz zu diesem Stand (leer = löschen):': 'Note for this save (empty = delete):',
    'Abbrechen': 'Cancel', 'Speichern': 'Save',
    # settings
    'Ändern …': 'Change …', 'Tasten jetzt drücken … (Esc = abbrechen)': 'Press the keys now … (Esc = cancel)',
    'Wird gepackt … (siehe unten im Hauptfenster)': 'Packing … (see the main window)',
    'Neue Stände gepackt speichern (etwa 7× kleiner)': 'Store new saves packed (about 7× smaller)',
    'Bestehende jetzt packen': 'Pack existing now',
    'Stände je Spiel (markierte zählen nicht):': 'Saves per game (marked ones do not count):',
    'Abstand in Ingame-Monaten (0 = jede Speicherung):': 'Interval in ingame months (0 = every save):',
    'Tastenkombination zum markierten Sichern:': 'Hotkey to back up and mark:', 'Darstellung:': 'Appearance:',
    'Auch sichern, wenn der Dateiname enthält (Komma trennt):': 'Also back up if the file name contains (comma separated):',
    'Beim Schliessen und Minimieren neben der Uhr weiterlaufen': 'Keep running next to the clock when closed or minimized',
    'Backup-Ordner:': 'Backup folder:', 'Tipp: Den Ordner nicht in OneDrive legen.': 'Tip: do not put the folder in OneDrive.',
    'Bitte ganze Zahlen eingeben.': 'Please enter whole numbers.',
    'Mindestens 1 Stand, Abstand 0 oder mehr.': 'At least 1 save, interval 0 or more.',
    'Wie Windows': 'Like Windows', 'Hell': 'Light', 'Dunkel': 'Dark',
    'Alle Spielstände sichern (auch ohne Ironman, nach Land gruppiert)': 'Back up all saves (also non-Ironman, grouped by country)',
    'ohne Mods': 'no mods',
    'Mods: Dieser Stand wurde gespielt mit: {saved}\nAktiv im Launcher: {active}\n'
    'Im Paradox-Launcher das passende Playset wählen, sonst lässt er sich evtl. nicht laden.\n\n':
        'Mods: this save was played with: {saved}\nActive in the launcher: {active}\n'
        'Choose the matching playset in the Paradox launcher, otherwise it may not load.\n\n',
    'Unterschiede': 'Differences', '{n} Mods': '{n} mods', 'und {n} weitere': 'and {n} more', 'Liste kopieren': 'Copy list',
    'Mods von {when}: {n}': 'Mods of {when}: {n}', 'Keine Mods': 'No mods',
    'Mods unbekannt (binäres Speicherformat)': 'Mods unknown (binary save format)',
    'Launcher-Playset unbekannt.': 'Launcher playset unknown.',
    'Fehlt im Launcher: {names}': 'Missing in the launcher: {names}',
    'Zusätzlich im Launcher: {names}': 'Extra in the launcher: {names}',
    'Das Launcher-Playset stimmt mit diesem Stand überein.': 'The launcher playset matches this save.',
    'Die Sprache wechselt nach einem Neustart des Programms.': 'The language changes after the program is restarted.',
    # hotkey problems and errors
    'Diese Taste geht leider nicht. Bitte einen Buchstaben, eine Zahl oder F1–F24 verwenden.':
        'This key does not work. Please use a letter, a number or F1–F24.',
    'Buchstaben, Zahlen und ähnliche Tasten brauchen zusätzlich Strg, Alt oder Win.':
        'Letters, numbers and similar keys also need Ctrl, Alt or Win.',
    'HOI4 läuft: Nur im Hauptmenü laden. In einem laufenden Spiel überschreibt HOI4 den Stand wieder.\n\n':
        'HOI4 is running: load only from the main menu. In a running game, HOI4 overwrites the save again.\n\n',
    'Prozessliste nicht lesbar': 'Process list not readable',
    # messages with placeholders
    'Konnte nicht in den Papierkorb verschieben: {path}': 'Could not move to the recycle bin: {path}',
    'Spielprüfung fehlgeschlagen ({ex}), überwache sicherheitshalber.': 'Game check failed ({ex}), watching to be safe.',
    'Fehler: {ex}': 'Error: {ex}', 'Gesichert: {name}  ': 'Backed up: {name}  ',
    'Markiert gesichert: {name}  {when}': 'Backed up and marked: {name}  {when}', 'Geladen: {name}  {when}': 'Loaded: {name}  {when}',
    'Packe Stände … {n}': 'Packing saves … {n}', '{n} Stände gepackt, {size} frei geworden.': '{n} saves packed, {size} freed.',
    'Alle Stände sind schon gepackt.': 'All saves are already packed.',
    'Entfernt (im Papierkorb): {name}': 'Removed (in the recycle bin): {name}',
    'Die Tastenkombination {hk} benutzt schon ein anderes Programm.\n\nBitte unter Einstellungen eine andere wählen.':
        'The hotkey {hk} is already used by another program.\n\nPlease choose another one in the settings.',
    '⚠ {hk} ist belegt': '⚠ {hk} is taken', 'HOI4 {v} installiert': 'HOI4 {v} installed', 'HOI4-Version unbekannt': 'HOI4 version unknown',
    '{inst}  ·  alle {months} Ingame-Monat(e)  ·  {keep} Stände je Spiel  ·  {hk} = markiert sichern':
        '{inst}  ·  every {months} ingame month(s)  ·  {keep} saves per game  ·  {hk} = back up and mark',
    'Läuft im Hintergrund weiter und sichert deine Ironman-Stände. Beenden: Rechtsklick auf das Symbol neben der Uhr.':
        'Keeps running in the background and backs up your Ironman saves. Quit: right-click the icon next to the clock.',
    '⚠ Gespeichert mit HOI4 {a}, installiert ist {b}. Zum Laden die alte Version in Steam wählen.':
        '⚠ Saved with HOI4 {a}, installed is {b}. To load it, choose the old version in Steam.',
    '„{name}“ auf den Stand {when} zurücksetzen?\n\nDer aktuelle Stand wird vorher noch gesichert.':
        'Reset “{name}” to the state of {when}?\n\nThe current state is backed up first.',
    'Achtung: Dieser Stand wurde mit HOI4 {v} gespeichert, installiert ist {inst}.\n'
    'Ironman-Stände lassen sich meist nur mit derselben Version laden.\n\n'
    'So stellst du die passende Version ein:\n'
    'Steam → Bibliothek → Rechtsklick auf „Hearts of Iron IV“ → Eigenschaften → Betas → '
    'die Version wählen, die mit {num} beginnt. Steam lädt sie dann herunter.\n\n':
        'Attention: this save was made with HOI4 {v}, installed is {inst}.\n'
        'Ironman saves usually load only with the same version.\n\n'
        'How to set the matching version:\n'
        'Steam → Library → right-click “Hearts of Iron IV” → Properties → Betas → '
        'choose the version that starts with {num}. Steam then downloads it.\n\n',
    '„{name}“ entfernen?\n\nAlle {n} Stände ({size}) kommen in den Papierkorb. Der Ironman-Spielstand im Spielordner '
    'bleibt unberührt. Spielst du das Spiel wieder, wird es wieder gesichert.\n\nNur ausblenden geht mit „Archivieren“.':
        'Remove “{name}”?\n\nAll {n} saves ({size}) go to the recycle bin. The Ironman save in the game folder stays '
        'untouched. If you play the game again, it is backed up again.\n\nTo only hide it, use “Archive”.',
}
HK_EN = {'Strg': 'Ctrl', 'Leertaste': 'Space', 'Bild auf': 'PgUp', 'Bild ab': 'PgDn', 'Pos1': 'Home', 'Ende': 'End',
         'Einfg': 'Ins', 'Entf': 'Del', 'Druck': 'PrtSc', 'Rollen': 'ScrLk'}
HK_ALIAS = {v: k for k, v in HK_EN.items()}  # English key names are accepted as well
LANGS = {'auto': 'Automatisch / Auto', 'de': 'Deutsch', 'en': 'English'}
LANG = 'de'


def set_language(code):
    """'auto' follows the Windows display language: German for German, English for everything else."""
    global LANG
    if code == 'auto':
        try:
            code = 'de' if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x07 else 'en'
        except Exception:
            code = 'en'
    LANG = code if code in ('de', 'en') else 'de'


def tr(text, **kw):
    """Text in the chosen language; German texts are the keys. kw fills the {placeholders}."""
    if LANG == 'en':
        text = EN.get(text, text)
    return text.format(**kw) if kw else text


def install_i18n():
    """English UI: translate widget texts, window titles, message boxes and table headings in one place."""
    import tkinter as tk
    from tkinter import messagebox, ttk
    orig = tk.Misc._options

    def _options(self, cnf, kw=None):  # used by every widget constructor, configure() and canvas items
        cnf = tk._cnfmerge((cnf, kw)) if kw else tk._cnfmerge(cnf)
        if isinstance(cnf.get('text'), str):
            cnf = dict(cnf, text=tr(cnf['text']))
        return orig(self, cnf)
    tk.Misc._options = _options
    wm_title = tk.Wm.wm_title
    tk.Wm.wm_title = tk.Wm.title = lambda self, string=None: wm_title(self, tr(string) if isinstance(string, str) else string)
    for name in ('showinfo', 'showwarning', 'showerror', 'askyesno'):
        f = getattr(messagebox, name)
        setattr(messagebox, name, (lambda f: lambda title=None, message=None, **kw: f(tr(title), tr(message), **kw))(f))
    heading = ttk.Treeview.heading
    ttk.Treeview.heading = lambda self, column, option=None, **kw: heading(
        self, column, option, **({**kw, 'text': tr(kw['text'])} if isinstance(kw.get('text'), str) else kw))


# ------------------------------------------------------------------ save files
def open_save(path):
    """Read a save or a backup, packed or not."""
    return gzip.open(path, 'rb') if path.lower().endswith('.gz') else open(path, 'rb')


def read_info(path):
    """Country, ingame date, Ironman flag and game version from the first bytes of a save, or None."""
    try:
        with open_save(path) as f:
            head = f.read(16384)  # text saves list DLCs and mods in the first lines
    except (OSError, EOFError):
        return None
    if head.startswith(b'HOI4txt'):
        t = head.decode('latin-1')
        d = re.search(r'date="(\d+)\.(\d+)\.(\d+)\.(\d+)"', t)
        p = re.search(r'player="(\w+)"', t)
        v = re.search(r'version="([^"]*)"', t)
        ironman = re.search(r'^ironman=', t, re.M) is not None  # text saves name the Ironman game here
        mods = re.search(r'^mods=\{(.*?)\}', t, re.M | re.S)
        dlcs = re.search(r'^dlcs=(\d+)', t, re.M)
        return Info(p.group(1) if p else '?', tuple(map(int, d.groups())), ironman, v.group(1) if v else '',
                    tuple(re.findall(r'"([^"]*)"', mods.group(1))) if mods else (), int(dlcs.group(1)) if dlcs else None) if d else None
    if head.startswith(b'HOI4bin'):
        # binary tokens: id, '=', type, value.  date (0x284a) is an int32 of hours since 1.1.-5000
        i = head.find(b'\x4a\x28\x01\x00\x0c\x00')
        if i < 0:
            return None
        days, hour = divmod(struct.unpack_from('<i', head, i + 6)[0], 24)
        year, day = divmod(days, 365)
        month = 0
        while day >= DAYS[month]:
            day -= DAYS[month]; month += 1
        ironman = b'\x13\x2d\x01\x00\x0f\x00' in head  # only Ironman saves carry their own file name here
        return Info(bin_str(head, b'\x35\x2a') or '?', (year - 5000, month + 1, day + 1, hour + 1), ironman,
                    bin_str(head, b'\xee\x00') or '')  # 0x2a35 player tag, 0x00ee game version
    return None


def bin_str(head, token):
    """Value of the first `token = "string"` in a binary save header, or None."""
    i = head.find(token + b'\x01\x00\x0f\x00')
    if i < 0 or i + 8 > len(head):
        return None
    n = struct.unpack_from('<H', head, i + 6)[0]
    return head[i + 8:i + 8 + n].decode('latin-1')


def fmt_version(v):
    """'Musketeer v1.17.5.2.ef5d (cdcd)' -> '1.17.5 Musketeer'."""
    m = re.match(r'(.*?)\s*v(\d+\.\d+(?:\.\d+)?)', v or '')
    return f'{m.group(2)} {m.group(1)}'.strip() if m else (v or '?')


def version_key(v):
    """Major, minor, patch: Ironman saves load only in the same game version."""
    m = re.search(r'(\d+)\.(\d+)\.(\d+)', v or '')
    return tuple(map(int, m.groups())) if m else None


def version_mismatch(save_version, installed):
    a, b = version_key(save_version), version_key(installed)
    return bool(a and b and a != b)


def is_save(name):
    """A finished save.  HOI4 first writes '<name>_temp.hoi4' and renames it when done: skip that."""
    stem, ext = os.path.splitext(name.lower())
    return ext == '.hoi4' and not stem.endswith(('_temp', '_tmp', '.tmp', '.temp'))


def name_match(path, words):
    """Does the file name contain one of the comma-separated words (case does not matter)?"""
    name = os.path.basename(path).lower()
    return any(w.strip().lower() in name for w in (words or '').split(',') if w.strip())


def fmt_date(d):
    return f'{d[2]:02d}.{d[1]:02d}.{d[0]} {d[3]:02d}:00' if d else '?'


def fmt_time(t):
    """Real date and time a save was written by the game."""
    return time.strftime('%d.%m.%Y %H:%M', time.localtime(t))


def fmt_size(n):
    return f'{n / 1e9:.1f} GB'.replace('.', ',' if LANG == 'de' else '.') if n >= 1e9 else f'{n / 1e6:.0f} MB'


def due(date, last, months):
    """Is a new backup needed?  Also after loading an older state (date goes back)."""
    if last is None or months <= 0 or date < last:
        return last != date or months <= 0
    return (date[0] * 12 + date[1]) - (last[0] * 12 + last[1]) >= months


def steam_path():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k:
            return winreg.QueryValueEx(k, 'SteamPath')[0]
    except OSError:
        return None


def save_dirs():
    """HOI4 save folders: Documents (also when moved to OneDrive) and the Steam Cloud folders."""
    dirs = []
    buf = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:  # CSIDL_PERSONAL
        dirs.append(os.path.join(buf.value, 'Paradox Interactive', 'Hearts of Iron IV', 'save games'))
    steam = steam_path()
    if steam:
        ud = os.path.join(steam, 'userdata')
        try:
            dirs += [os.path.join(ud, u, STEAM_ID, 'remote', 'save games') for u in os.listdir(ud)]
        except OSError:
            pass
    return [os.path.normpath(d) for d in dirs if os.path.isdir(d)]


def active_mods(dirs):
    """Names of the mods in the active launcher playset (dlc_load.json next to the save folder), or None if unknown."""
    for d in dirs:
        root = os.path.dirname(d)
        try:
            with open(os.path.join(root, 'dlc_load.json'), encoding='utf-8') as f:
                enabled = json.load(f).get('enabled_mods', [])
            names = []
            for m in enabled:
                with open(os.path.join(root, m), encoding='utf-8', errors='replace') as f:
                    n = re.search(r'^name="([^"]*)"', f.read(), re.M)
                names.append(n.group(1) if n else os.path.basename(m))
            return names
        except (OSError, ValueError, AttributeError):
            continue
    return None


def mods_label(info):
    """Short text for the game list: '' = unknown (binary save), '–' = no mods, name or 'N mods'."""
    if info is None or info.dlcs is None:
        return ''
    return '–' if not info.mods else info.mods[0] if len(info.mods) == 1 else tr('{n} Mods', n=len(info.mods))


def short_list(names, limit=5):
    return ', '.join(names[:limit]) + (' ' + tr('und {n} weitere', n=len(names) - limit) if len(names) > limit else '')


def installed_version():
    """Version string of the installed game, from launcher-settings.json in its Steam library, or ''."""
    steam = steam_path()
    if not steam:
        return ''
    libs = [steam]
    try:
        with open(os.path.join(steam, 'steamapps', 'libraryfolders.vdf'), encoding='utf-8', errors='replace') as f:
            libs += [p.replace('\\\\', '\\') for p in re.findall(r'"path"\s+"([^"]+)"', f.read())]
    except OSError:
        pass
    for lib in libs:
        try:
            with open(os.path.join(lib, 'steamapps', f'appmanifest_{STEAM_ID}.acf'), encoding='utf-8', errors='replace') as f:
                d = re.search(r'"installdir"\s+"([^"]+)"', f.read())
            with open(os.path.join(lib, 'steamapps', 'common', d.group(1), 'launcher-settings.json'), encoding='utf-8') as f:
                return json.load(f).get('version', '')
        except (OSError, ValueError, AttributeError):
            continue
    return ''


def key(path):
    """Same file, same key, however the path is spelled."""
    return os.path.normcase(os.path.abspath(path))


def recycle(path):
    """Move a file or folder to the recycle bin (can be restored from there)."""
    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [('hwnd', wintypes.HWND), ('wFunc', wintypes.UINT), ('pFrom', wintypes.LPCWSTR), ('pTo', wintypes.LPCWSTR),
                    ('fFlags', ctypes.c_ushort), ('fAnyOperationsAborted', wintypes.BOOL),
                    ('hNameMappings', ctypes.c_void_p), ('lpszProgressTitle', wintypes.LPCWSTR)]
    op = SHFILEOPSTRUCTW(wFunc=3, pFrom=os.path.abspath(path) + '\0', fFlags=0x40 | 0x10 | 0x4 | 0x400)
    # FO_DELETE with FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
    if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) or os.path.exists(path):
        raise OSError(tr('Konnte nicht in den Papierkorb verschieben: {path}', path=path))


# ------------------------------------------------------------------ hotkey names
def parse_hotkey(name):
    """'Strg+Alt+S' -> (modifier flags, virtual-key code), or None if invalid."""
    *mods, k = [HK_ALIAS.get(t, t) for t in name.split('+')]
    if k not in KEYS or any(m not in MODS for m in mods):
        return None
    return sum(MODS[m] for m in set(mods)), KEYS[k]


def hotkey_name(mods, vk):
    names = [m for m, f in MODS.items() if mods & f] + [KEY_NAMES[vk]]
    return '+'.join(HK_EN.get(n, n) if LANG == 'en' else n for n in names)


def hotkey_problem(mods, vk):
    """Why a combination can't be used, or None."""
    if vk not in KEY_NAMES:
        return 'Diese Taste geht leider nicht. Bitte einen Buchstaben, eine Zahl oder F1–F24 verwenden.'
    if not 0x70 <= vk <= 0x87 and not mods & 0xB:  # a letter alone would block typing everywhere
        return 'Buchstaben, Zahlen und ähnliche Tasten brauchen zusätzlich Strg, Alt oder Win.'
    return None


# ------------------------------------------------------------------ Windows helpers
def autostart_cmd():
    if getattr(sys, 'frozen', False):
        return f'"{sys.executable}" --minimized'
    pyw = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
    return f'"{pyw}" "{os.path.abspath(sys.argv[0])}" --minimized'


def get_autostart():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return winreg.QueryValueEx(k, AUTOSTART_NAME)[0]
    except OSError:
        return None


def set_autostart(on):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, AUTOSTART_NAME, 0, winreg.REG_SZ, autostart_cmd())
        else:
            try:
                winreg.DeleteValue(k, AUTOSTART_NAME)
            except FileNotFoundError:
                pass


def system_dark():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as k:
            return winreg.QueryValueEx(k, 'AppsUseLightTheme')[0] == 0
    except OSError:
        return False


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD), ('th32ProcessID', wintypes.DWORD),
                ('th32DefaultHeapID', ctypes.c_size_t), ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD),
                ('th32ParentProcessID', wintypes.DWORD), ('pcPriClassBase', ctypes.c_long), ('dwFlags', wintypes.DWORD),
                ('szExeFile', ctypes.c_wchar * 260)]


def process_running(exe):
    """Is a process with this file name running?  Reads the process list directly (no tasklist, no text parsing)."""
    k = ctypes.windll.kernel32
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if not snap or snap == ctypes.c_void_p(-1).value:
        raise OSError('Prozessliste nicht lesbar')
    e = PROCESSENTRY32W(); e.dwSize = ctypes.sizeof(e)
    try:
        ok = k.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == exe.lower():
                return True
            ok = k.Process32NextW(snap, ctypes.byref(e))
    finally:
        k.CloseHandle(snap)
    return False


def game_running():
    return process_running('hoi4.exe')


# ------------------------------------------------------------------ backup store
def split_name(path):
    """'…/1940-05-01 01h - markiert.hoi4.gz' -> ('…/1940-05-01 01h - markiert', '.hoi4.gz'), or (None, None)."""
    for e in EXTS:
        if path.lower().endswith(e):
            return path[:-len(e)], e
    return None, None


def note_key(path):
    """Name of a backup without folder, extension and mark, so the note survives marking and packing."""
    stem, _ = split_name(os.path.basename(path))
    return stem[:-len(MARK)] if stem.endswith(MARK) else stem


def set_marked(path, marked):
    stem, ext = split_name(path)
    stem = stem[:-len(MARK)] if stem.endswith(MARK) else stem
    new = stem + (MARK if marked else '') + ext
    if new != path:
        os.replace(path, new)
    return new


def raw_size(path):
    """Unpacked size (gzip stores it in its last 4 bytes)."""
    if path.lower().endswith('.gz'):
        with open(path, 'rb') as f:
            f.seek(-4, 2)
            return struct.unpack('<I', f.read(4))[0]
    return os.path.getsize(path)


def same_content(a, b):
    with open_save(a) as fa, open_save(b) as fb:
        while True:
            x, y = fa.read(1 << 20), fb.read(1 << 20)
            if x != y:
                return False
            if not x:
                return True


def copy_save(src, dst, pack):
    """Copy (and pack) via a .part file, keep the save time of the source."""
    mtime = os.stat(src).st_mtime
    tmp = dst + '.part'
    with open_save(src) as fi, open(tmp, 'wb') as raw:
        fo = gzip.GzipFile(filename='', mode='wb', compresslevel=6, fileobj=raw, mtime=int(mtime)) if pack else raw
        shutil.copyfileobj(fi, fo, 1 << 20)
        if pack:
            fo.close()
    os.replace(tmp, dst)
    os.utime(dst, (mtime, mtime))


class Store:
    """One folder per Ironman game: one file per backup, quelle.txt (original path), notizen.json, archiviert."""

    def __init__(self, root, keep, pack=True):
        self.root, self.keep, self.pack = root, keep, pack
        os.makedirs(root, exist_ok=True)

    def games(self):
        out = []
        for n in sorted(os.listdir(self.root), key=str.lower):
            d = os.path.join(self.root, n)
            if os.path.isfile(os.path.join(d, 'quelle.txt')):
                out.append(d)
        return out

    def folder_for(self, save, group=None):
        """Game folder of a save; saves of one `group` (normal games of a country) share one folder."""
        name = re.sub(r'[<>:"/\\|?*]', '_', group or os.path.splitext(os.path.basename(save))[0]).strip() or 'Spiel'
        d = os.path.join(self.root, name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, 'quelle.txt'), 'w', encoding='utf-8') as f:  # a group is restored to its own file name
            f.write(os.path.join(os.path.dirname(os.path.abspath(save)), name + RESTORED + '.hoi4') if group else os.path.abspath(save))
        return d

    @staticmethod
    def source(game):
        with open(os.path.join(game, 'quelle.txt'), encoding='utf-8') as f:
            return f.read().strip()

    @staticmethod
    def backups(game):
        out = []
        for n in os.listdir(game):
            stem, _ = split_name(n)
            if stem is None:
                continue
            p = os.path.join(game, n)
            try:
                st = os.stat(p)
            except OSError:
                continue
            out.append(Backup(p, read_info(p), st.st_mtime, st.st_size, stem.endswith(MARK)))
        return sorted(out, key=lambda b: ((b.info.date if b.info else (0,)), b.mtime), reverse=True)

    def last_date(self, game):
        bs = [b for b in self.backups(game) if b.info]
        return max(bs, key=lambda b: b.mtime).info.date if bs else None

    def add(self, save, info, marked=False, group=None):
        """Copy `save` into its game folder.  Returns the backup path (existing one if identical)."""
        game = self.folder_for(save, group)
        self.unignore(save)
        st = os.stat(save)
        for b in self.backups(game):
            # same file already backed up (content check too: a loaded state has a new time)
            if raw_size(b.path) == st.st_size and (abs(b.mtime - st.st_mtime) < 1 or same_content(b.path, save)):
                return set_marked(b.path, True) if marked and not b.marked else b.path
        if info:
            y, m, d, h = info.date
            base = name = f'{y:04d}-{m:02d}-{d:02d} {h:02d}h'
        else:  # unknown save format: name it after the real time instead of the ingame date
            base = name = time.strftime('Stand vom %Y-%m-%d %H-%M', time.localtime(st.st_mtime))
        n = 1
        while any(os.path.exists(os.path.join(game, name + s + e)) for s in ('', MARK) for e in EXTS):
            n += 1; name = f'{base} ({n})'
        dst = os.path.join(game, name + (MARK if marked else '') + (EXTS[0] if self.pack else EXTS[1]))
        copy_save(save, dst, self.pack)
        self.prune(game)
        return dst

    def prune(self, game):
        """Keep the newest `keep` unmarked backups, marked ones are never deleted."""
        free = sorted((b for b in self.backups(game) if not b.marked), key=lambda b: b.mtime, reverse=True)
        for b in free[self.keep:]:
            os.remove(b.path)
            self.set_note(b.path, '')

    # -- notes
    @staticmethod
    def notes(game):
        try:
            with open(os.path.join(game, 'notizen.json'), encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def set_note(self, backup, text):
        game = os.path.dirname(backup)
        notes = self.notes(game)
        if text.strip():
            notes[note_key(backup)] = text.strip()
        elif notes.pop(note_key(backup), None) is None:
            return
        with open(os.path.join(game, 'notizen.json'), 'w', encoding='utf-8') as f:
            json.dump(notes, f, indent=1, ensure_ascii=False)

    # -- archive and remove whole games
    @staticmethod
    def archived(game):
        return os.path.exists(os.path.join(game, 'archiviert'))

    @staticmethod
    def set_archived(game, on):
        p = os.path.join(game, 'archiviert')
        if on:
            open(p, 'w').close()
        elif os.path.exists(p):
            os.remove(p)

    def _ignored(self):
        try:
            with open(os.path.join(self.root, 'ignoriert.json'), encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _write_ignored(self, d):
        with open(os.path.join(self.root, 'ignoriert.json'), 'w', encoding='utf-8') as f:
            json.dump(d, f, indent=1, ensure_ascii=False)

    def ignored(self, save, mtime):
        """A removed game stays away until the game writes its save again."""
        v = self._ignored().get(key(save))
        return v is not None and abs(v - mtime) < 1

    def unignore(self, save):
        d = self._ignored()
        if d.pop(key(save), None) is not None:
            self._write_ignored(d)

    def forget(self, game):
        """Move a game's backups to the recycle bin and don't back up its save until it changes."""
        src = self.source(game)
        if os.path.exists(src):
            d = self._ignored(); d[key(src)] = os.stat(src).st_mtime; self._write_ignored(d)
        recycle(game)


# ------------------------------------------------------------------ background work
class Worker(threading.Thread):
    """Scans the save folders, makes backups, handles hotkey and restore requests."""

    def __init__(self, conf, ui):
        super().__init__(daemon=True)
        self.conf, self.ui = conf, ui
        self.jobs = queue.Queue()
        self.dirs = save_dirs()
        self.seen, self.pending = {}, {}
        self.store = Store(conf['folder'], conf['keep'], conf['pack'])
        self.next_check = 0                         # next look for hoi4.exe
        self.active_until = time.time() + 3 * POLL  # one scan at startup, then only while HOI4 runs
        self.active = None

    def log(self, msg):
        self.ui.put(('log', time.strftime('%H:%M:%S  ') + msg))

    def run(self):
        while True:
            now = time.time()
            if now >= self.next_check:  # cheap: one process check per minute while idle
                self.next_check = now + GAME_CHECK
                try:
                    running = game_running()
                except Exception as ex:  # never let the check stop the watcher: then simply keep watching
                    self.log(tr('Spielprüfung fehlgeschlagen ({ex}), überwache sicherheitshalber.', ex=ex))
                    running = True
                if running:
                    self.active_until = now + AFTER_GAME  # keep watching for the save written on exit
            active = now < self.active_until
            if active != self.active:
                self.active = active
                self.ui.put(('state', active))
            try:
                job = self.jobs.get(timeout=POLL if active else max(1, self.next_check - now))
            except queue.Empty:
                if not active:
                    continue
                job = ('poll',)
            try:
                getattr(self, job[0])(*job[1:])
            except Exception as ex:
                self.log(tr('Fehler: {ex}', ex=tr(str(ex))))
                self.ui.put(('error', tr(str(ex))))

    def configure(self, conf):
        self.conf = conf
        self.store = Store(conf['folder'], conf['keep'], conf['pack'])
        self.seen.clear()  # re-check every save against the (maybe new) folder
        self.wake(3 * POLL)
        self.ui.put(('refresh',))

    def poll(self):
        for d in self.dirs:
            try:
                names = os.listdir(d)
            except OSError:
                continue
            for n in names:
                if not is_save(n):
                    continue
                p = os.path.join(d, n)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                sig = (st.st_mtime, st.st_size)
                if self.seen.get(key(p)) == sig:
                    continue
                if self.pending.get(p) != sig:  # still being written, look again next round
                    self.pending[p] = sig
                    continue
                self.pending.pop(p)
                self.seen[key(p)] = sig
                if self.store.ignored(p, st.st_mtime):
                    continue
                info = read_info(p)
                if not self.wanted(p, info):
                    continue
                # unreadable date (new save format): back up every change instead of every n months
                group = self.group_of(p, info)
                if info is None or due(info.date, self.store.last_date(self.store.folder_for(p, group)), self.conf['months']):
                    self.store.add(p, info, group=group)
                    self.log(tr('Gesichert: {name}  ', name=n[:-5]) + (f'{info.country} {fmt_date(info.date)}' if info else tr('(Format unbekannt)')))
                    self.ui.put(('refresh',))

    def wanted(self, path, info):
        """Ironman by the marker in the file, or by a word in the file name (works even if Paradox changes the format)."""
        return bool(info and info.ironman) or name_match(path, self.conf['names']) or self.conf['all_saves']

    def group_of(self, path, info):
        """Normal (non-Ironman) saves are grouped by country, every Ironman game has its own folder."""
        if self.conf['all_saves'] and info and not info.ironman and not name_match(path, self.conf['names']):
            return f'Normal saves - {info.country}'

    def newest_ironman(self):
        files = [os.path.join(d, n) for d in self.dirs for n in os.listdir(d) if is_save(n)]
        for p in sorted(files, key=os.path.getmtime, reverse=True):
            info = read_info(p)
            if self.wanted(p, info):
                return p, info
        return None, None

    def hotkey(self):
        p, info = self.newest_ironman()
        if not p:
            winsound.MessageBeep(winsound.MB_ICONHAND)
            self.ui.put(('notify', tr('Nichts gesichert'), tr('Kein Ironman-Spielstand gefunden.')))
            return self.log(tr('Kein Ironman-Spielstand gefunden.'))
        for _ in range(30):  # wait while the game is still writing
            a = os.stat(p); time.sleep(1); b = os.stat(p)
            if (a.st_mtime, a.st_size) == (b.st_mtime, b.st_size):
                break
        info = read_info(p) or info
        self.store.add(p, info, marked=True, group=self.group_of(p, info))
        self.seen[key(p)] = (b.st_mtime, b.st_size)
        winsound.MessageBeep(winsound.MB_OK)
        name, when = os.path.basename(p)[:-5], fmt_date(info.date if info else None)
        self.ui.put(('notify', tr('Stand markiert gesichert'), f'{name}: {when}'))
        self.log(tr('Markiert gesichert: {name}  {when}', name=name, when=when))
        self.ui.put(('refresh',))

    def restore(self, backup, start):
        target = Store.source(os.path.dirname(backup))
        if os.path.exists(target) and not os.path.splitext(target)[0].endswith(RESTORED):  # keep the current state too, in case loading was a mistake
            self.store.add(target, read_info(target))
        copy_save(backup, target, pack=False)
        now = time.time()
        os.utime(target, (now, now))  # newer than the Steam Cloud copy, so Steam keeps this one
        st = os.stat(target)
        self.seen[key(target)] = (st.st_mtime, st.st_size)
        info = read_info(backup)
        self.log(tr('Geladen: {name}  {when}', name=os.path.basename(target)[:-5], when=fmt_date(info.date if info else None)))
        self.ui.put(('refresh',))
        if start and not game_running():
            self.start_game()

    def pack_all(self):
        """Pack the unpacked backups of older versions."""
        n = saved = 0
        for g in self.store.games():
            for b in Store.backups(g):
                if not b.path.lower().endswith('.gz'):
                    copy_save(b.path, b.path + '.gz', pack=True)
                    saved += b.size - os.path.getsize(b.path + '.gz')
                    os.remove(b.path)
                    n += 1
                    self.log(tr('Packe Stände … {n}', n=n))
        self.log(tr('{n} Stände gepackt, {size} frei geworden.', n=n, size=fmt_size(saved)) if n else tr('Alle Stände sind schon gepackt.'))
        self.ui.put(('refresh',))

    def forget(self, game):
        self.store.forget(game)
        self.log(tr('Entfernt (im Papierkorb): {name}', name=os.path.basename(game)))
        self.ui.put(('refresh',))

    def wake(self, seconds=AFTER_GAME):
        self.active_until = max(self.active_until, time.time() + seconds)

    def start_game(self):
        os.startfile(f'steam://rungameid/{STEAM_ID}')
        self.wake()  # watch right away, the minute check then keeps it going


class Hotkey(threading.Thread):
    """System-wide hotkey (works while the game has focus)."""

    def __init__(self, name, callback):
        super().__init__(daemon=True)
        self.name, self.callback = name, callback
        self.tid = None
        self.ok = False
        self.started = threading.Event()

    def run(self):
        u = ctypes.windll.user32
        self.tid = ctypes.windll.kernel32.GetCurrentThreadId()
        mods, vk = parse_hotkey(self.name)
        self.ok = bool(u.RegisterHotKey(None, 1, mods | 0x4000, vk))  # MOD_NOREPEAT
        self.started.set()
        if not self.ok:
            return
        msg = wintypes.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:  # WM_HOTKEY
                self.callback()
        u.UnregisterHotKey(None, 1)

    def stop(self):
        self.started.wait(2)
        if self.tid:
            ctypes.windll.user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)  # WM_QUIT
            self.join(2)  # free the key before the new thread registers it


# ------------------------------------------------------------------ tray icon (next to the clock)
WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
TRAY_CLASS = 'HOI4IronmanSaverTray'
WM_TRAY, WM_SHOWAPP, WM_STOPTRAY = 0x8001, 0x8002, 0x8003


class WNDCLASSW(ctypes.Structure):
    _fields_ = [('style', wintypes.UINT), ('lpfnWndProc', WNDPROC), ('cbClsExtra', ctypes.c_int), ('cbWndExtra', ctypes.c_int),
                ('hInstance', wintypes.HINSTANCE), ('hIcon', wintypes.HICON), ('hCursor', wintypes.HANDLE),
                ('hbrBackground', wintypes.HBRUSH), ('lpszMenuName', wintypes.LPCWSTR), ('lpszClassName', wintypes.LPCWSTR)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.DWORD), ('hWnd', wintypes.HWND), ('uID', wintypes.UINT), ('uFlags', wintypes.UINT),
                ('uCallbackMessage', wintypes.UINT), ('hIcon', wintypes.HICON), ('szTip', ctypes.c_wchar * 128),
                ('dwState', wintypes.DWORD), ('dwStateMask', wintypes.DWORD), ('szInfo', ctypes.c_wchar * 256),
                ('uVersion', wintypes.UINT), ('szInfoTitle', ctypes.c_wchar * 64), ('dwInfoFlags', wintypes.DWORD),
                ('guidItem', ctypes.c_byte * 16), ('hBalloonIcon', wintypes.HICON)]


class Tray(threading.Thread):
    """Icon next to the clock with a menu, and Windows notifications."""

    def __init__(self, ui):
        super().__init__(daemon=True)
        self.ui, self.hwnd, self.ok = ui, None, False
        self.started = threading.Event()

    def run(self):
        u, k, s = ctypes.windll.user32, ctypes.windll.kernel32, ctypes.windll.shell32
        u.DefWindowProcW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        u.DefWindowProcW.restype = ctypes.c_ssize_t
        u.CreateWindowExW.argtypes = (wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int,
                                      ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU,
                                      wintypes.HINSTANCE, wintypes.LPVOID)
        u.CreateWindowExW.restype = wintypes.HWND
        k.GetModuleHandleW.restype = wintypes.HMODULE
        s.Shell_NotifyIconW.argtypes = (wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW))
        self._proc = WNDPROC(self.wndproc)  # keep a reference, Windows calls it later
        hinst = k.GetModuleHandleW(None)
        u.RegisterClassW(ctypes.byref(WNDCLASSW(lpfnWndProc=self._proc, hInstance=hinst, lpszClassName=TRAY_CLASS)))
        self.hwnd = u.CreateWindowExW(0, TRAY_CLASS, APP + ' Symbol', 0, 0, 0, 0, 0, None, None, hinst, None)
        icon = None
        if getattr(sys, 'frozen', False):
            s.ExtractIconW.argtypes = (wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT)
            s.ExtractIconW.restype = wintypes.HICON
            icon = s.ExtractIconW(hinst, sys.executable, 0)
        if not icon:
            u.LoadIconW.argtypes = (wintypes.HINSTANCE, ctypes.c_void_p)
            u.LoadIconW.restype = wintypes.HICON
            icon = u.LoadIconW(None, ctypes.c_void_p(32512))  # IDI_APPLICATION
        self.nid = NOTIFYICONDATAW(cbSize=ctypes.sizeof(NOTIFYICONDATAW), hWnd=self.hwnd, uID=1, uFlags=0x7,
                                   uCallbackMessage=WM_TRAY, hIcon=icon, szTip=APP)  # NIF_MESSAGE|NIF_ICON|NIF_TIP
        self.ok = bool(self.hwnd) and bool(s.Shell_NotifyIconW(0, ctypes.byref(self.nid)))  # NIM_ADD
        self.started.set()
        msg = wintypes.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u.TranslateMessage(ctypes.byref(msg))
            u.DispatchMessageW(ctypes.byref(msg))

    def wndproc(self, hwnd, msg, wp, lp):
        if msg == WM_TRAY:
            ev = lp & 0xFFFF
            if ev in (0x202, 0x203):  # left click, double click
                self.ui.put(('show',))
            elif ev == 0x205:          # right click
                self.menu()
            return 0
        if msg == WM_SHOWAPP:          # sent by a second start of the program
            self.ui.put(('show',))
            return 0
        if msg == 0x10:                # WM_CLOSE from outside (logoff, taskkill): end the whole program cleanly
            self.ui.put(('quit',))
            return 0
        if msg == WM_STOPTRAY:
            ctypes.windll.user32.DestroyWindow(hwnd)
            return 0
        if msg == 0x2:                 # WM_DESTROY
            ctypes.windll.user32.PostQuitMessage(0)
            return 0
        return ctypes.windll.user32.DefWindowProcW(hwnd, msg, wp, lp)

    def menu(self):
        u = ctypes.windll.user32
        u.CreatePopupMenu.restype = wintypes.HMENU
        u.AppendMenuW.argtypes = (wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR)
        u.TrackPopupMenu.argtypes = (wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                     wintypes.HWND, ctypes.c_void_p)
        u.DestroyMenu.argtypes = (wintypes.HMENU,)
        m = u.CreatePopupMenu()
        for i, text in ((1, tr('Öffnen')), (2, tr('Aktuellen Stand markiert sichern')), (0, None), (3, tr('Beenden'))):
            u.AppendMenuW(m, 0x800 if text is None else 0, i, text)  # MF_SEPARATOR / MF_STRING
        pt = wintypes.POINT()
        u.GetCursorPos(ctypes.byref(pt))
        u.SetForegroundWindow(self.hwnd)  # otherwise the menu does not close when clicking elsewhere
        cmd = u.TrackPopupMenu(m, 0x100 | 0x80, pt.x, pt.y, 0, self.hwnd, None)  # TPM_RETURNCMD | TPM_NONOTIFY
        u.PostMessageW(self.hwnd, 0, 0, 0)
        u.DestroyMenu(m)
        if cmd:
            self.ui.put(({1: 'show', 2: 'hotkey', 3: 'quit'}[cmd],))

    def notify(self, title, text):
        if not self.ok:
            return
        n = NOTIFYICONDATAW.from_buffer_copy(self.nid)
        n.uFlags = 0x10  # NIF_INFO
        n.szInfoTitle, n.szInfo, n.dwInfoFlags = title[:63], text[:255], 0x1  # NIIF_INFO
        ctypes.windll.shell32.Shell_NotifyIconW(1, ctypes.byref(n))  # NIM_MODIFY

    def stop(self):
        if self.ok:
            ctypes.windll.shell32.Shell_NotifyIconW(2, ctypes.byref(self.nid))  # NIM_DELETE: no ghost icon
            self.ok = False
        if self.hwnd:
            ctypes.windll.user32.PostMessageW(self.hwnd, WM_STOPTRAY, 0, 0)


# ------------------------------------------------------------------ GUI
LIGHT = dict(canvas='#ffffff', border='#cccccc', axis='#999999', text='#555555', dot='#3b7dd8', star='#e0a800',
             sel='#d83b3b', marked='#fff4c2', warn='#c0392b', archived='#999999')
DARK = dict(bg='#1f2023', field='#2a2c30', head='#34373c', fg='#e6e6e6', muted='#a0a4aa', border='#3d4046',
            select='#2f6fdb', button='#33363b', button_active='#41454c',
            canvas='#25272b', axis='#6b6f76', text='#b8bcc2', dot='#5b9bff', star='#ffc83d', sel='#ff6b6b',
            marked='#463b17', warn='#ff8a65', archived='#7a7e85')


def load_conf():
    conf = dict(DEFAULTS)
    try:
        with open(CONF, encoding='utf-8') as f:
            conf.update(json.load(f))
    except (OSError, ValueError):
        pass
    if not parse_hotkey(conf['hotkey']):
        conf['hotkey'] = DEFAULTS['hotkey']
    if conf['lang'] not in LANGS:
        conf['lang'] = 'auto'
    set_language(conf['lang'])
    conf['hotkey'] = hotkey_name(*parse_hotkey(conf['hotkey']))  # key names in the chosen language
    if conf['theme'] not in THEMES:
        conf['theme'] = DEFAULTS['theme']
    return conf


def save_conf(conf):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF, 'w', encoding='utf-8') as f:
        json.dump(conf, f, indent=2, ensure_ascii=False)


def dark_titlebar(win, on):
    """Windows 10/11 dark window frame."""
    try:
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        v = ctypes.c_int(1 if on else 0)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(v), 4)  # DWMWA_USE_IMMERSIVE_DARK_MODE
    except (OSError, AttributeError):
        pass


class App:
    def __init__(self, minimized=False):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk
        self.conf = load_conf()
        if LANG == 'en':
            install_i18n()
        self.ui = queue.Queue()
        self.worker = Worker(self.conf, self.ui)
        self.backups, self.notes = [], {}
        self.installed = installed_version()

        r = self.root = tk.Tk()
        r.title(APP)
        r.geometry('1560x700')
        r.minsize(1100, 480)
        try:
            r.iconbitmap(default=sys.executable if getattr(sys, 'frozen', False)
                         else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icon.ico'))
        except tk.TclError:
            pass
        self.light_bg = r.cget('bg')
        self.style = ttk.Style()
        self.light_theme = self.style.theme_use()

        top = ttk.Frame(r, padding=(8, 8, 8, 0)); top.pack(fill='x')
        self.status = ttk.Label(top); self.status.pack(side='left')
        ttk.Button(top, text='Einstellungen', command=self.settings).pack(side='right')
        self.theme_btn = ttk.Button(top, width=3, command=self.toggle_theme); self.theme_btn.pack(side='right', padx=6)
        if get_autostart() and get_autostart() != autostart_cmd():
            set_autostart(True)  # the program was moved: point the entry to the new place
        self.autostart = tk.BooleanVar(value=bool(get_autostart()))
        ttk.Checkbutton(top, text='Mit Windows starten', variable=self.autostart,
                        command=lambda: set_autostart(self.autostart.get())).pack(side='right', padx=(0, 10))
        ttk.Button(top, text='HOI4 starten', command=lambda: self.worker.jobs.put(('start_game',))).pack(side='right', padx=6)

        pane = ttk.PanedWindow(r, orient='horizontal'); pane.pack(fill='both', expand=True, padx=8, pady=8)

        left = ttk.Frame(pane); pane.add(left, weight=4)
        ttk.Label(left, text='Spiele', font=('Segoe UI', 11, 'bold')).pack(anchor='w')
        self.games = ttk.Treeview(left, columns=('land', 'stand', 'zeit', 'ver', 'mods', 'dlc', 'n'), selectmode='browse')
        for c, t, w in (('#0', 'Spiel', 165), ('land', 'Land', 62), ('stand', 'Neuester Stand', 105),
                        ('zeit', 'Zuletzt gespeichert', 118), ('ver', 'Spielversion', 112), ('mods', 'Mods', 100),
                        ('dlc', 'DLCs', 52), ('n', 'Stände', 45)):
            self.games.heading(c, text=t, anchor='w')
            self.games.column(c, width=w, minwidth=30, anchor='w', stretch=True)  # all shrink together in a small window
        self.games.pack(fill='both', expand=True)
        self.games.bind('<<TreeviewSelect>>', lambda e: self.show_game())
        gb = ttk.Frame(left); gb.pack(side='bottom', fill='x', pady=(6, 0), before=self.games)  # buttons keep their space
        self.show_archived = tk.BooleanVar()
        ttk.Checkbutton(gb, text='Archivierte zeigen', variable=self.show_archived, command=self.refresh).pack(side='left')
        ttk.Button(gb, text='Spiel entfernen', command=self.forget_game).pack(side='right')
        self.archive_btn = ttk.Button(gb, text='Archivieren', command=self.toggle_archive)
        self.archive_btn.pack(side='right', padx=6)

        right = ttk.Frame(pane); pane.add(right, weight=5)
        bar = ttk.Frame(right); bar.pack(fill='x')
        self.title = ttk.Label(bar, text='Stände', font=('Segoe UI', 11, 'bold'))
        self.only_marked = tk.BooleanVar()
        ttk.Checkbutton(bar, text='nur ★', variable=self.only_marked, command=self.fill_saves).pack(side='right')
        self.search = tk.StringVar()
        self.search.trace_add('write', lambda *a: self.fill_saves())
        ttk.Entry(bar, textvariable=self.search, width=22).pack(side='right', padx=6)
        ttk.Label(bar, text='Suche (Jahr, Datum, Notiz):').pack(side='right')
        self.title.pack(side='left')  # packed last: if space is short, the title gets cut, not the search
        self.warn = ttk.Label(right, style='Warn.TLabel'); self.warn.pack(anchor='w')

        self.nb = ttk.Notebook(right); self.nb.pack(fill='both', expand=True, pady=(6, 0))
        savesf, modsf = ttk.Frame(self.nb), ttk.Frame(self.nb)
        self.nb.add(savesf, text='Stände'); self.nb.add(modsf, text='Mods')
        mb = ttk.Frame(modsf); mb.pack(fill='x', pady=(8, 4))
        self.mods_head = ttk.Label(mb, font=('Segoe UI', 10, 'bold')); self.mods_head.pack(side='left')
        ttk.Button(mb, text='Liste kopieren', command=self.copy_mods).pack(side='right')
        self.mod_filter = tk.StringVar(); self.mod_filter.trace_add('write', lambda *a: self.fill_mods())
        ttk.Entry(mb, textvariable=self.mod_filter, width=22).pack(side='right', padx=6)
        ttk.Label(mb, text='Filter:').pack(side='right')
        self.mods_diff = ttk.Label(modsf, wraplength=900, justify='left'); self.mods_diff.pack(side='bottom', anchor='w', pady=(6, 0))
        self.modlist = ttk.Treeview(modsf, columns=('nr', 'name'), show='headings', selectmode='browse')
        self.modlist.heading('nr', text='#', anchor='w'); self.modlist.heading('name', text='Mod', anchor='w')
        self.modlist.column('nr', width=44, minwidth=44, stretch=False); self.modlist.column('name', width=500, anchor='w')
        self.modlist.pack(fill='both', expand=True)

        self.line = tk.Canvas(savesf, height=74, highlightthickness=1)
        self.line.pack(fill='x', pady=(6, 6))
        self.line.bind('<Button-1>', self.timeline_click)
        self.line.bind('<Configure>', lambda e: self.draw_timeline())

        self.saves = ttk.Treeview(savesf, columns=('mark', 'datum', 'notiz', 'zeit', 'ver', 'chg', 'mb'), show='headings',
                                  selectmode='browse')
        for c, t, w in (('mark', '★', 28), ('datum', 'Ingame-Datum', 118), ('notiz', 'Notiz', 140),
                        ('zeit', 'Erstellt am', 118), ('ver', 'Spielversion', 140), ('chg', 'Unterschiede', 120),
                        ('mb', 'Grösse', 58)):
            self.saves.heading(c, text=t, anchor='w')
            self.saves.column(c, width=w, minwidth=w if c != 'notiz' else 60, anchor='w', stretch=c == 'notiz')
        self.saves.pack(fill='both', expand=True)
        self.saves.bind('<<TreeviewSelect>>', lambda e: (self.draw_timeline(), self.fill_mods()))
        self.saves.bind('<Double-1>', lambda e: self.load(True))

        btn = ttk.Frame(savesf); btn.pack(side='bottom', fill='x', pady=(6, 0), before=self.saves)
        ttk.Button(btn, text='▶  Laden + starten', command=lambda: self.load(True)).pack(side='left')
        ttk.Button(btn, text='Nur laden', command=lambda: self.load(False)).pack(side='left', padx=6)
        ttk.Button(btn, text='★ Markieren', command=self.toggle_mark).pack(side='left')
        ttk.Button(btn, text='Notiz …', command=self.edit_note).pack(side='left', padx=6)
        ttk.Button(btn, text='Löschen', command=self.delete).pack(side='left')
        ttk.Button(btn, text='Ordner', command=self.open_folder).pack(side='right')

        bottom = ttk.Frame(r, padding=(8, 0, 8, 6)); bottom.pack(side='bottom', fill='x', before=pane)
        self.state = ttk.Label(bottom, style='Muted.TLabel'); self.state.pack(side='right')
        self.space = ttk.Label(bottom, style='Muted.TLabel'); self.space.pack(side='right', padx=20)
        self.logline = ttk.Label(bottom, style='Muted.TLabel'); self.logline.pack(side='left')

        self.apply_theme()
        self.tray = Tray(self.ui)
        self.tray.start()
        self.tray.started.wait(2)
        r.protocol('WM_DELETE_WINDOW', self.close)
        r.bind('<Unmap>', self.on_unmap)
        self.hotkey = None
        self.start_hotkey()
        self.worker.start()
        self.refresh()
        r.after(500, self.pump)
        r.after(50, lambda: self.style_window(r))  # the window frame exists only once it is shown
        r.after(100, lambda: pane.sashpos(0, int(pane.winfo_width() * 0.45)))  # the saves side needs room for its buttons
        if minimized:
            r.withdraw() if self.to_tray() else r.iconify()

    # -- look
    def dark(self):
        return self.conf['theme'] == 'dunkel' or (self.conf['theme'] == 'system' and system_dark())

    def apply_theme(self):
        st, dark = self.style, self.dark()
        if dark:
            c = self.c = DARK
            st.theme_use('clam')
            st.configure('.', background=c['bg'], foreground=c['fg'], fieldbackground=c['field'], bordercolor=c['border'],
                         lightcolor=c['field'], darkcolor=c['field'], troughcolor=c['field'], insertcolor=c['fg'],
                         selectbackground=c['select'], selectforeground='white', arrowcolor=c['fg'])
            st.configure('Treeview', background=c['field'], fieldbackground=c['field'], foreground=c['fg'])
            st.map('Treeview', background=[('selected', c['select'])], foreground=[('selected', 'white')])
            st.configure('Treeview.Heading', background=c['head'], foreground=c['fg'], relief='flat')
            st.map('Treeview.Heading', background=[('active', c['button_active'])])
            st.configure('TButton', background=c['button'], foreground=c['fg'])
            st.map('TButton', background=[('pressed', c['select']), ('active', c['button_active']), ('disabled', c['bg'])],
                   foreground=[('disabled', c['muted'])])
            st.configure('TCheckbutton', indicatorbackground=c['field'], indicatorforeground=c['fg'])
            st.map('TCheckbutton', background=[('active', c['bg'])],
                   indicatorbackground=[('selected', c['select']), ('active', c['button_active'])])
            for w in ('TEntry', 'TSpinbox', 'TCombobox'):
                st.configure(w, fieldbackground=c['field'], foreground=c['fg'], background=c['button'])
            st.map('TCombobox', fieldbackground=[('readonly', c['field'])], foreground=[('readonly', c['fg'])])
            st.configure('Muted.TLabel', foreground=c['muted'])
            st.configure('TNotebook', background=c['bg'], bordercolor=c['border'])
            st.configure('TNotebook.Tab', background=c['button'], foreground=c['fg'], padding=(12, 3))
            st.map('TNotebook.Tab', background=[('selected', c['select'])], foreground=[('selected', 'white')])
            self.root.configure(bg=c['bg'])
        else:
            c = self.c = LIGHT
            st.theme_use(self.light_theme)
            st.configure('Muted.TLabel', foreground='#555555')
            self.root.configure(bg=self.light_bg)
        self.root.option_add('*TCombobox*Listbox.background', c.get('field', 'white'))
        self.root.option_add('*TCombobox*Listbox.foreground', c.get('fg', 'black'))
        st.configure('Treeview', rowheight=24)
        self.saves.tag_configure('marked', background=c['marked'])
        self.games.tag_configure('archived', foreground=c['archived'])
        st.configure('Warn.TLabel', foreground=c['warn'])
        self.line.configure(bg=c['canvas'], highlightbackground=c['border'])
        self.theme_btn.configure(text='☀' if dark else '☾')
        for w in [self.root] + [w for w in self.root.winfo_children() if isinstance(w, self.tk.Toplevel)]:
            self.style_window(w)
        self.draw_timeline()

    def style_window(self, w):
        dark = self.dark()
        if isinstance(w, self.tk.Toplevel):
            w.configure(bg=DARK['bg'] if dark else self.light_bg)
        w.update_idletasks()
        dark_titlebar(w, dark)
        if w.winfo_viewable():  # make Windows redraw the frame
            g = w.geometry().split('+')[0].split('x')
            w.geometry(f'{int(g[0]) + 1}x{g[1]}'); w.update_idletasks(); w.geometry(f'{g[0]}x{g[1]}')

    def toggle_theme(self):
        self.conf['theme'] = 'hell' if self.dark() else 'dunkel'
        save_conf(self.conf)
        self.apply_theme()

    # -- hotkey, tray, window
    def stop_hotkey(self):
        if self.hotkey:
            self.hotkey.stop()
            self.hotkey = None

    def start_hotkey(self):
        self.stop_hotkey()
        self.hotkey = Hotkey(self.conf['hotkey'], lambda: self.worker.jobs.put(('hotkey',)))
        self.hotkey.start()
        self.hotkey.started.wait(2)
        self.update_status()
        if not self.hotkey.ok:
            from tkinter import messagebox
            messagebox.showwarning(APP, tr('Die Tastenkombination {hk} benutzt schon ein anderes Programm.\n\n'
                                           'Bitte unter Einstellungen eine andere wählen.', hk=self.conf['hotkey']))

    def update_status(self):
        hk = self.conf['hotkey'] if self.hotkey and self.hotkey.ok else tr('⚠ {hk} ist belegt', hk=self.conf['hotkey'])
        inst = tr('HOI4 {v} installiert', v=fmt_version(self.installed)) if self.installed else tr('HOI4-Version unbekannt')
        self.status.config(text=tr('{inst}  ·  alle {months} Ingame-Monat(e)  ·  {keep} Stände je Spiel  ·  {hk} = markiert sichern',
                                   inst=inst, months=self.conf['months'], keep=self.conf['keep'], hk=hk))

    def to_tray(self):
        return self.tray.ok and self.conf['tray']

    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.root.after(50, lambda: dark_titlebar(self.root, self.dark()))

    def close(self):
        if not self.to_tray():
            return self.quit()
        self.root.withdraw()
        if not self.conf['tray_hint']:
            self.tray.notify(APP, tr('Läuft im Hintergrund weiter und sichert deine Ironman-Stände. '
                                     'Beenden: Rechtsklick auf das Symbol neben der Uhr.'))
            self.conf['tray_hint'] = True
            save_conf(self.conf)

    def on_unmap(self, e):
        if e.widget is self.root and self.root.state() == 'iconic' and self.to_tray():
            self.root.withdraw()  # minimized: only the icon next to the clock stays

    def quit(self):
        self.stop_hotkey()
        self.tray.stop()
        self.root.destroy()

    def pump(self):
        try:
            while True:
                kind, *rest = self.ui.get_nowait()
                if kind == 'state':
                    self.state.config(text='● Überwacht die Spielstände' if rest[0] else
                                      '○ Ruht – schaut jede Minute, ob HOI4 läuft')
                elif kind == 'log':
                    self.logline.config(text=rest[0])
                elif kind == 'refresh':
                    self.refresh()
                elif kind == 'notify':
                    self.tray.notify(*rest)
                elif kind == 'show':
                    self.show()
                elif kind == 'hotkey':
                    self.worker.jobs.put(('hotkey',))
                elif kind == 'quit':
                    return self.quit()
                elif kind == 'error':
                    from tkinter import messagebox
                    messagebox.showerror(APP, rest[0])
        except queue.Empty:
            pass
        self.root.after(500, self.pump)

    # -- lists
    def refresh(self):
        self.installed = installed_version()
        self.update_status()
        sel = self.games.selection()
        self.games.delete(*self.games.get_children())
        total = 0
        rows = []
        for g in self.worker.store.games():
            bs = Store.backups(g)
            total += sum(b.size for b in bs)
            archived = Store.archived(g)
            if not archived or self.show_archived.get():
                rows.append((max((b.mtime for b in bs), default=0), g, bs, archived))
        for last, g, bs, archived in sorted(rows, key=lambda r: r[0], reverse=True):  # last played on top
            newest = bs[0].info if bs and bs[0].info else None
            old = bool(newest and version_mismatch(newest.version, self.installed))
            self.games.insert('', 'end', iid=g, text=os.path.basename(g) + (tr('  (archiviert)') if archived else ''),
                              tags=('archived',) if archived else (),
                              values=(newest.country if newest else '', fmt_date(newest.date) if newest else '',
                                      fmt_time(last) if bs else '',
                                      ('⚠ ' if old else '') + fmt_version(newest.version) if newest else '',
                                      mods_label(newest), newest.dlcs if newest and newest.dlcs is not None else '', len(bs)))
        self.space.config(text=f'Backups: {fmt_size(total)}')
        kids = self.games.get_children()
        keep = sel[0] if sel and sel[0] in kids else (kids[0] if kids else None)
        if keep:
            self.games.selection_set(keep)
        self.show_game()

    def show_game(self):
        sel = self.games.selection()
        g = sel[0] if sel else None
        self.backups = Store.backups(g) if g else []
        self.notes = Store.notes(g) if g else {}
        size = sum(b.size for b in self.backups)
        newest = self.backups[0].info if self.backups and self.backups[0].info else None
        warn = ''
        if newest and version_mismatch(newest.version, self.installed):
            warn = tr('⚠ Gespeichert mit HOI4 {a}, installiert ist {b}. Zum Laden die alte Version in Steam wählen.',
                      a=fmt_version(newest.version).split()[0], b=fmt_version(self.installed).split()[0])
        self.title.config(text=f'{os.path.basename(g)}  ·  {fmt_size(size)}' if g else 'Stände')
        self.warn.config(text=warn)
        self.archive_btn.config(text='Zurückholen' if g and Store.archived(g) else 'Archivieren')
        self.fill_saves()

    def note_of(self, b):
        return self.notes.get(note_key(b.path), '')

    def visible(self):
        q = self.search.get().strip().lower()
        out = []
        for b in self.backups:
            d = b.info.date if b.info else None
            ver = fmt_version(b.info.version) if b.info else ''
            text = (f'{os.path.basename(b.path)} {fmt_date(d)} {time.strftime("%d.%m.%Y %H:%M", time.localtime(b.mtime))} '
                    f'{ver} {self.note_of(b)}').lower()
            if (not self.only_marked.get() or b.marked) and (not q or q in text):
                out.append(b)
        return out

    def fill_saves(self):
        sel = self.saves.selection()
        self.saves.delete(*self.saves.get_children())
        shown = self.visible()
        ref = next((b.info for b in self.backups if b.info and b.info.dlcs is not None), None)  # newest save: mods and DLCs of the game
        for b in shown:
            old = bool(b.info and version_mismatch(b.info.version, self.installed))
            diff = []
            if ref and b.info and b.info.dlcs is not None:
                if set(b.info.mods) != set(ref.mods):
                    diff.append('Mods')
                if b.info.dlcs != ref.dlcs:
                    diff.append('DLC')
            tags = ('marked',) if b.marked else ()
            self.saves.insert('', 'end', iid=b.path, tags=tags,
                              values=('★' if b.marked else '', fmt_date(b.info.date if b.info else None), self.note_of(b),
                                      fmt_time(b.mtime),
                                      ('⚠ ' if old else '') + (fmt_version(b.info.version) if b.info else '?'),
                                      '⚠ ' + ', '.join(diff) if diff else '', fmt_size(b.size)))
        if sel and self.saves.exists(sel[0]):
            self.saves.selection_set(sel[0])
        self.draw_timeline()
        self.fill_mods()

    def current_info(self):
        """Info of the selected save, else of the newest save of the game."""
        sel = self.saves.selection()
        b = next((x for x in self.backups if sel and x.path == sel[0]), None) or next((x for x in self.backups if x.info), None)
        return b.info if b else None

    def fill_mods(self):
        info = self.current_info()
        self.modlist.delete(*self.modlist.get_children())
        mods = list(info.mods) if info else []
        q = self.mod_filter.get().strip().lower()
        for i, m in enumerate(mods, 1):
            if q in m.lower():
                self.modlist.insert('', 'end', values=(i, m))
        if not info:
            head = ''
        elif info.dlcs is None:
            head = tr('Mods unbekannt (binäres Speicherformat)')
        else:
            head = tr('Mods von {when}: {n}', when=fmt_date(info.date), n=len(mods)) if mods else tr('Keine Mods')
        self.mods_head.config(text=head)
        active = active_mods(self.worker.dirs)
        if not info or info.dlcs is None:
            text = ''
        elif active is None:
            text = tr('Launcher-Playset unbekannt.')
        else:
            missing, extra = [m for m in mods if m not in active], [m for m in active if m not in mods]
            text = '\n'.join(
                ([tr('Fehlt im Launcher: {names}', names=short_list(missing))] if missing else []) +
                ([tr('Zusätzlich im Launcher: {names}', names=short_list(extra))] if extra else [])) \
                or tr('Das Launcher-Playset stimmt mit diesem Stand überein.')
        self.mods_diff.config(text=text)

    def copy_mods(self):
        info = self.current_info()
        if info and info.mods:
            self.root.clipboard_clear(); self.root.clipboard_append('\n'.join(info.mods))

    # -- timeline: every backup as a dot along the ingame years
    @staticmethod
    def year_of(b):
        y, m, d, h = b.info.date
        return y + (sum(DAYS[:m - 1]) + d - 1) / 365

    def timeline_x(self):
        bs = [b for b in self.visible() if b.info]
        if not bs:
            return [], None
        y0 = int(min(map(self.year_of, bs))); y1 = int(max(map(self.year_of, bs))) + 1
        w = max(self.line.winfo_width(), 100)
        return [(b, 20 + (self.year_of(b) - y0) / (y1 - y0) * (w - 40)) for b in bs], (y0, y1, w)

    def draw_timeline(self):
        c, col = self.line, self.c
        c.delete('all')
        pts, rng = self.timeline_x()
        if not pts:
            c.create_text(10, 37, anchor='w', text='Noch keine Stände.', fill=col['text'])
            return
        y0, y1, w = rng
        c.create_line(20, 44, w - 20, 44, fill=col['axis'])
        for y in range(y0, y1 + 1):
            x = 20 + (y - y0) / (y1 - y0) * (w - 40)
            c.create_line(x, 40, x, 48, fill=col['axis'])
            c.create_text(x, 60, text=str(y), fill=col['text'], font=('Segoe UI', 8))
        sel = self.saves.selection()
        for b, x in pts:
            if sel and b.path == sel[0]:
                continue
            if b.marked:
                c.create_text(x, 30, text='★', fill=col['star'], font=('Segoe UI', 14))
            else:
                c.create_oval(x - 4, 40, x + 4, 48, fill=col['dot'], outline='')
        for b, x in pts:
            if sel and b.path == sel[0]:
                c.create_oval(x - 7, 37, x + 7, 51, fill=col['sel'], outline=col['canvas'], width=2)
                c.create_text(x, 20, text=fmt_date(b.info.date), fill=col['sel'], font=('Segoe UI', 8, 'bold'))

    def timeline_click(self, e):
        pts, _ = self.timeline_x()
        if pts:
            b, _ = min(pts, key=lambda p: abs(p[1] - e.x))
            self.saves.selection_set(b.path)
            self.saves.see(b.path)

    # -- actions on one backup
    def selected(self):
        from tkinter import messagebox
        sel = self.saves.selection()
        if not sel:
            messagebox.showinfo(APP, 'Bitte zuerst einen Stand auswählen.')
            return None
        return sel[0]

    def load(self, start):
        from tkinter import messagebox
        p = self.selected()
        if not p:
            return
        game = os.path.dirname(p)
        info = read_info(p)
        question = tr('„{name}“ auf den Stand {when} zurücksetzen?\n\nDer aktuelle Stand wird vorher noch gesichert.',
                      name=os.path.basename(game), when=fmt_date(info.date if info else None))
        old_version = bool(info and version_mismatch(info.version, self.installed))
        if old_version:
            question = tr('Achtung: Dieser Stand wurde mit HOI4 {v} gespeichert, installiert ist {inst}.\n'
                          'Ironman-Stände lassen sich meist nur mit derselben Version laden.\n\n'
                          'So stellst du die passende Version ein:\n'
                          'Steam → Bibliothek → Rechtsklick auf „Hearts of Iron IV“ → Eigenschaften → Betas → '
                          'die Version wählen, die mit {num} beginnt. Steam lädt sie dann herunter.\n\n',
                          v=fmt_version(info.version), inst=fmt_version(self.installed),
                          num='.'.join(map(str, version_key(info.version)))) + question
        active = active_mods(self.worker.dirs)
        mod_diff = bool(info and active is not None and set(info.mods) != set(active))
        if mod_diff:
            question = tr('Mods: Dieser Stand wurde gespielt mit: {saved}\nAktiv im Launcher: {active}\n'
                          'Im Paradox-Launcher das passende Playset wählen, sonst lässt er sich evtl. nicht laden.\n\n',
                          saved=', '.join(info.mods) or tr('ohne Mods'), active=', '.join(active) or tr('ohne Mods')) + question
        running = game_running()
        if running:  # the main menu cannot be detected, so say it instead of refusing
            question = tr('HOI4 läuft: Nur im Hauptmenü laden. In einem laufenden Spiel überschreibt HOI4 den Stand wieder.\n\n') + question
        if messagebox.askyesno(APP, question, icon='warning' if old_version or mod_diff or running else 'question'):
            self.worker.jobs.put(('restore', p, start))

    def toggle_mark(self):
        p = self.selected()
        if p:
            new = set_marked(p, not split_name(p)[0].endswith(MARK))
            self.show_game()
            self.saves.selection_set(new)

    def edit_note(self):
        p = self.selected()
        if not p:
            return
        text = self.ask_text('Notiz', 'Notiz zu diesem Stand (leer = löschen):', self.notes.get(note_key(p), ''))
        if text is not None:
            self.worker.store.set_note(p, text)
            self.show_game()
            self.saves.selection_set(p)

    def delete(self):
        from tkinter import messagebox
        p = self.selected()
        if p and messagebox.askyesno(APP, 'Diesen Stand in den Papierkorb verschieben?'):
            recycle(p)
            self.worker.store.set_note(p, '')
            self.refresh()

    def open_folder(self):
        sel = self.games.selection()
        os.startfile(sel[0] if sel else self.worker.store.root)

    # -- actions on a whole game
    def toggle_archive(self):
        sel = self.games.selection()
        if sel:
            Store.set_archived(sel[0], not Store.archived(sel[0]))
            self.refresh()

    def forget_game(self):
        from tkinter import messagebox
        sel = self.games.selection()
        if not sel:
            return
        g = sel[0]
        bs = Store.backups(g)
        if messagebox.askyesno(APP, tr('„{name}“ entfernen?\n\nAlle {n} Stände ({size}) kommen in den Papierkorb. '
                                       'Der Ironman-Spielstand im Spielordner bleibt unberührt. Spielst du das Spiel wieder, '
                                       'wird es wieder gesichert.\n\nNur ausblenden geht mit „Archivieren“.',
                                       name=os.path.basename(g), n=len(bs), size=fmt_size(sum(b.size for b in bs))), icon='warning'):
            self.worker.jobs.put(('forget', g))

    # -- dialogs
    def ask_text(self, title, prompt, initial=''):
        tk, ttk = self.tk, self.ttk
        w = tk.Toplevel(self.root); w.title(title); w.transient(self.root); w.resizable(False, False)
        f = ttk.Frame(w, padding=12); f.pack(fill='both')
        ttk.Label(f, text=prompt).pack(anchor='w')
        v = tk.StringVar(value=initial)
        e = ttk.Entry(f, textvariable=v, width=50); e.pack(pady=8); e.focus_set(); e.select_range(0, 'end')
        result = []
        b = ttk.Frame(f); b.pack(anchor='e')

        def ok(*_):
            result.append(v.get()); w.destroy()
        ttk.Button(b, text='Abbrechen', command=w.destroy).pack(side='right')
        ttk.Button(b, text='Speichern', command=ok).pack(side='right', padx=6)
        w.bind('<Return>', ok); w.bind('<Escape>', lambda *_: w.destroy())
        self.style_window(w)
        w.grab_set()
        w.wait_window()
        return result[0] if result else None

    def settings(self):
        tk, ttk = self.tk, self.ttk
        from tkinter import filedialog, messagebox
        w = tk.Toplevel(self.root); w.title('Einstellungen'); w.transient(self.root); w.resizable(False, False)
        f = ttk.Frame(w, padding=12); f.pack()
        keep = tk.IntVar(value=self.conf['keep']); months = tk.IntVar(value=self.conf['months'])
        folder = tk.StringVar(value=self.conf['folder']); hk = tk.StringVar(value=self.conf['hotkey'])
        pack = tk.BooleanVar(value=self.conf['pack']); tray = tk.BooleanVar(value=self.conf['tray'])
        theme = tk.StringVar(value=tr(THEMES[self.conf['theme']])); names = tk.StringVar(value=self.conf['names'])
        lang = tk.StringVar(value=LANGS[self.conf['lang']]); allsaves = tk.BooleanVar(value=self.conf['all_saves'])
        self.stop_hotkey()  # otherwise the current combination never reaches this window
        w.bind('<Destroy>', lambda e: e.widget is w and self.start_hotkey())
        kf = ttk.Frame(f)
        ttk.Label(kf, textvariable=hk, width=18, relief='sunken', padding=(4, 1)).pack(side='left')
        rec = ttk.Button(kf, text='Ändern …')
        rec.pack(side='left', padx=4)
        user32 = ctypes.windll.user32

        def on_key(e):
            vk = e.keycode  # on Windows, Tk reports the virtual-key code
            if vk in MODIFIER_VKS:
                return  # only a modifier so far, wait for the real key
            w.unbind('<KeyPress>')
            rec.config(text='Ändern …', state='normal')
            if vk == 0x1B:  # Esc
                return 'break'
            mods = sum(flag for vks, flag in (((0x11,), 0x2), ((0x12,), 0x1), ((0x10,), 0x4), ((0x5B, 0x5C), 0x8))
                       if any(user32.GetAsyncKeyState(v) & 0x8000 for v in vks))
            problem = hotkey_problem(mods, vk)
            if problem:
                messagebox.showwarning(APP, problem, parent=w)
            else:
                hk.set(hotkey_name(mods, vk))
            return 'break'

        def record():
            rec.config(text='Tasten jetzt drücken … (Esc = abbrechen)', state='disabled')
            w.focus_force()
            w.bind('<KeyPress>', on_key)
        rec.config(command=record)

        def pack_now():
            self.worker.jobs.put(('pack_all',))
            pb.config(text='Wird gepackt … (siehe unten im Hauptfenster)', state='disabled')
        pf = ttk.Frame(f)
        ttk.Checkbutton(pf, text='Neue Stände gepackt speichern (etwa 7× kleiner)', variable=pack).pack(side='left')
        pb = ttk.Button(pf, text='Bestehende jetzt packen', command=pack_now); pb.pack(side='left', padx=8)
        rows = [('Stände je Spiel (markierte zählen nicht):', ttk.Spinbox(f, from_=1, to=500, textvariable=keep, width=8)),
                ('Abstand in Ingame-Monaten (0 = jede Speicherung):', ttk.Spinbox(f, from_=0, to=24, textvariable=months, width=8)),
                ('Tastenkombination zum markierten Sichern:', kf),
                ('Darstellung:', ttk.Combobox(f, values=[tr(v) for v in THEMES.values()], textvariable=theme, state='readonly', width=14)),
                ('Sprache / Language:', ttk.Combobox(f, values=list(LANGS.values()), textvariable=lang, state='readonly', width=18)),
                ('Auch sichern, wenn der Dateiname enthält (Komma trennt):', ttk.Entry(f, textvariable=names, width=30))]
        for i, (t, wid) in enumerate(rows):
            ttk.Label(f, text=t).grid(row=i, column=0, sticky='w', pady=3); wid.grid(row=i, column=1, sticky='w', pady=3)
        pf.grid(row=6, column=0, columnspan=2, sticky='w', pady=(8, 3))
        ttk.Checkbutton(f, text='Alle Spielstände sichern (auch ohne Ironman, nach Land gruppiert)', variable=allsaves) \
            .grid(row=7, column=0, columnspan=2, sticky='w', pady=3)
        ttk.Checkbutton(f, text='Beim Schliessen und Minimieren neben der Uhr weiterlaufen', variable=tray) \
            .grid(row=8, column=0, columnspan=2, sticky='w', pady=3)
        ttk.Label(f, text='Backup-Ordner:').grid(row=9, column=0, sticky='w', pady=(8, 3))
        fr = ttk.Frame(f); fr.grid(row=10, column=0, columnspan=2, sticky='we')
        ttk.Entry(fr, textvariable=folder, width=60).pack(side='left')
        ttk.Button(fr, text='…', width=3, command=lambda: folder.set(filedialog.askdirectory(initialdir=folder.get()) or folder.get())).pack(side='left', padx=4)
        ttk.Label(f, text='Tipp: Den Ordner nicht in OneDrive legen.', style='Muted.TLabel') \
            .grid(row=11, column=0, columnspan=2, sticky='w', pady=(4, 0))

        def ok():
            try:
                k, m = int(keep.get()), int(months.get())
            except (ValueError, tk.TclError):
                return messagebox.showerror(APP, 'Bitte ganze Zahlen eingeben.', parent=w)
            if k < 1 or m < 0:
                return messagebox.showerror(APP, 'Mindestens 1 Stand, Abstand 0 oder mehr.', parent=w)
            old_lang = self.conf['lang']
            self.conf = dict(self.conf, keep=k, months=m, folder=folder.get().strip() or DEFAULTS['folder'], hotkey=hk.get(),
                             pack=pack.get(), tray=tray.get(), names=names.get().strip(), all_saves=allsaves.get(),
                             theme=next(k for k, v in THEMES.items() if tr(v) == theme.get()),
                             lang=next(k for k, v in LANGS.items() if v == lang.get()))
            save_conf(self.conf)
            if self.conf['lang'] != old_lang:
                messagebox.showinfo(APP, tr('Die Sprache wechselt nach einem Neustart des Programms.'), parent=w)
            self.worker.jobs.put(('configure', dict(self.conf)))
            w.destroy()  # closing the window restarts the hotkey with the new combination
            self.apply_theme()
        b = ttk.Frame(f); b.grid(row=12, column=0, columnspan=2, sticky='e', pady=(12, 0))
        ttk.Button(b, text='Abbrechen', command=w.destroy).pack(side='right')
        ttk.Button(b, text='Speichern', command=ok).pack(side='right', padx=6)
        self.style_window(w)
        w.grab_set()

    def run(self):
        self.root.mainloop()


# ------------------------------------------------------------------ self-check
def selftest():
    import tempfile

    def binsave(path, hours, ironman=True, ver=b'Musketeer v1.17.5.2.ef5d (cdcd)'):
        head = (b'HOI4bin' + b'\x35\x2a\x01\x00\x0f\x00\x03\x00GER' + b'\x4a\x28\x01\x00\x0c\x00' + struct.pack('<i', hours)
                + b'\xee\x00\x01\x00\x0f\x00' + struct.pack('<H', len(ver)) + ver)
        if ironman:
            head += b'\x13\x2d\x01\x00\x0f\x00\x04\x00test'
        with open(path, 'wb') as f:
            f.write(head + os.urandom(20000) + bytes(200000))

    def hours(y, m, d, h):
        return ((y + 5000) * 365 + sum(DAYS[:m - 1]) + d - 1) * 24 + h - 1

    # date decoding, checked against a real save name: ita_1939_03_10_06
    assert hours(1939, 3, 10, 6) == 0x039f8a4d
    assert due((1936, 2, 1, 1), (1936, 1, 1, 1), 1) and not due((1936, 1, 20, 1), (1936, 1, 1, 1), 1)
    assert not due((1936, 3, 1, 1), (1936, 1, 1, 1), 3) and due((1936, 4, 1, 1), (1936, 1, 1, 1), 3)
    assert due((1936, 1, 1, 1), (1937, 1, 1, 1), 1)          # loaded an older state
    assert not due((1936, 1, 1, 1), (1936, 1, 1, 1), 1)      # saved twice at the same date
    assert due((1936, 1, 1, 2), None, 1) and due((1936, 1, 1, 2), (1936, 1, 1, 1), 0)
    assert version_key('Operation Postern v1.20.1.0.0fd1 (724a)') == (1, 20, 1)
    assert version_mismatch('Musketeer v1.17.5.2.ef5d (cdcd)', 'Operation Postern v1.20.1.0.0fd1 (724a)')
    assert not version_mismatch('Musketeer v1.17.5.2.ef5d (cdcd)', 'Musketeer v1.17.5.9.aaaa (bbbb)')
    assert not version_mismatch('', 'Musketeer v1.17.5.2') and not version_mismatch('Musketeer v1.17.5.2', '')
    assert fmt_size(83e6) == '83 MB' and fmt_size(1.26e9) == '1,3 GB'

    real_recycle = globals()['recycle']
    globals()['recycle'] = shutil.rmtree  # keep test folders out of the user's recycle bin
    for pack in (True, False):
        with tempfile.TemporaryDirectory() as t:
            save = os.path.join(t, 'Ironman Test.hoi4')
            store = Store(os.path.join(t, 'backups'), keep=3, pack=pack)
            for i, mo in enumerate(range(1, 8)):
                binsave(save, hours(1936, mo, 1, 12))
                os.utime(save, (1e9 + i * 100, 1e9 + i * 100))
                info = read_info(save)
                assert info == Info('GER', (1936, mo, 1, 12), True, 'Musketeer v1.17.5.2.ef5d (cdcd)'), info
                assert fmt_version(info.version) == '1.17.5 Musketeer'
                p = store.add(save, info, marked=(mo == 2))
                if mo == 6:
                    store.set_note(p, 'vor Barbarossa')
            game = store.games()[0]
            bs = Store.backups(game)
            assert len(bs) == 4 and sum(b.marked for b in bs) == 1, bs   # 3 newest + the marked one
            assert all(b.path.endswith('.gz') == pack for b in bs)
            assert read_info(p) == read_info(save) and same_content(p, save) and raw_size(p) == os.path.getsize(save)
            assert abs(os.path.getmtime(p) - os.path.getmtime(save)) < 1
            if pack:
                assert os.path.getsize(p) < os.path.getsize(save) / 3
            assert store.add(save, read_info(save)) == p                # identical file is not copied twice
            os.utime(save, None)                                         # same content, new time (after loading)
            assert store.add(save, read_info(save), marked=True).endswith(MARK + split_name(p)[1])
            p6 = next(b.path for b in Store.backups(game) if b.info.date[1] == 6)
            assert Store.notes(game)[note_key(p6)] == 'vor Barbarossa'
            p6m = set_marked(p6, True)
            assert note_key(p6m) == note_key(p6)                        # the note follows the mark
            store.set_note(p6m, ''); assert note_key(p6) not in Store.notes(game)
            assert Store.source(game) == os.path.abspath(save)
            Store.set_archived(game, True); assert Store.archived(game)
            Store.set_archived(game, False); assert not Store.archived(game)
            # removing a game: gone, and its unchanged save is ignored until the game writes it again
            st = os.stat(save)
            store.forget(game)
            assert not os.path.exists(game) and store.ignored(save, st.st_mtime)
            assert not store.ignored(save, st.st_mtime + 60)
            store.add(save, read_info(save)); assert not store.ignored(save, st.st_mtime)
            binsave(os.path.join(t, 'normal.hoi4'), hours(1936, 1, 1, 12), ironman=False)
            assert read_info(os.path.join(t, 'normal.hoi4')).ironman is False
            # text format (save format "text" in the game settings), as written by HOI4 1.20
            txt = ('HOI4txt\r\nplayer="PRC"\r\nideology=communism\r\ndate="1936.1.15.16"\r\ndifficulty="normal"\r\n'
                   'version="Operation Postern v1.20.1.0.0fd1 (724a)"\r\n{}tutorial=no\r\n')
            for name, line, flag in (('im.hoi4', 'ironman="Ironman China 1"\r\n', True), ('txt.hoi4', '', False)):
                with open(os.path.join(t, name), 'w', newline='') as f:
                    f.write(txt.format(line))
                assert read_info(os.path.join(t, name)) == Info('PRC', (1936, 1, 15, 16), flag,
                                                               'Operation Postern v1.20.1.0.0fd1 (724a)'), name
            # unknown future format: no info, still backed up when the name matches, named after the real time
            odd = os.path.join(t, 'Ironman Zukunft.hoi4')
            with open(odd, 'wb') as f:
                f.write(b'HOI5zip' + os.urandom(5000))
            assert read_info(odd) is None and name_match(odd, 'ironman') and not name_match(odd, 'china, test')
            assert name_match(odd, ' china , zukunft') and not name_match(odd, '')
            q = store.add(odd, None)
            assert os.path.basename(q).startswith('Stand vom ') and same_content(q, odd)
            assert store.add(odd, None) == q
    globals()['recycle'] = real_recycle
    assert is_save('Ironman China 1.hoi4') and is_save('PRC_1936_01_01_12.HOI4')
    assert not is_save('Ironman China 1_temp.hoi4') and not is_save('x.hoi4.tmp') and not is_save('notes.txt')
    for name in ('Strg+Alt+S', 'F9', 'Strg+Shift+Num 5', 'Win+Pos1', 'Alt+F12'):
        assert hotkey_name(*parse_hotkey(name)) == name, name
    assert parse_hotkey('Strg+Ä') is None and parse_hotkey('Hyper+S') is None
    assert hotkey_problem(0, 0x53) and hotkey_problem(0x4, 0x53) and not hotkey_problem(0, 0x78)
    assert not hotkey_problem(0x3, 0x53) and hotkey_problem(0x2, 0xBA)
    assert autostart_cmd().endswith('--minimized')
    set_language('en')
    assert tr('Löschen') == 'Delete' and tr('Fehler: {ex}', ex='x') == 'Error: x' and tr('unbekannt') == 'unbekannt'
    assert hotkey_name(*parse_hotkey('Strg+Alt+S')) == 'Ctrl+Alt+S' and parse_hotkey('Ctrl+Alt+S') == parse_hotkey('Strg+Alt+S')
    assert fmt_size(1.26e9) == '1.3 GB'
    for k, v in EN.items():  # placeholders must match
        assert sorted(re.findall(r'\{(\w+)\}', k)) == sorted(re.findall(r'\{(\w+)\}', v)), k
    set_language('de')
    with tempfile.TemporaryDirectory() as t:  # mods, DLC mask, active playset, grouping of normal saves
        sd = os.path.join(t, 'save games'); os.makedirs(sd); os.makedirs(os.path.join(t, 'mod'))
        with open(os.path.join(sd, 'a.hoi4'), 'w', encoding='latin-1', newline='') as f:
            f.write('HOI4txt\r\nplayer="GER"\r\ndate="1962.1.1.12"\r\nversion="Operation Postern v1.20.1.0.0fd1 (3ba6)"\r\n'
                    'ironman="x"\r\nsave_version=7\r\ndlcs=60927\r\nmods={\r\n\t"The New Order: Last Days of Europe"\r\n\t"B"\r\n}\r\n' + 'x' * 5000)
        i = read_info(os.path.join(sd, 'a.hoi4'))
        assert i.mods == ('The New Order: Last Days of Europe', 'B') and i.dlcs == 60927 and i.ironman and i.country == 'GER', i
        assert active_mods([sd]) is None
        with open(os.path.join(t, 'mod', 'ugc_1.mod'), 'w') as f:
            f.write('version="1"\nname="The New Order: Last Days of Europe"\n')
        with open(os.path.join(t, 'dlc_load.json'), 'w') as f:
            json.dump({'enabled_mods': ['mod/ugc_1.mod'], 'disabled_dlcs': []}, f)
        assert active_mods([sd]) == ['The New Order: Last Days of Europe']
        st = Store(os.path.join(t, 'bk'), 5, False)
        g = st.folder_for(os.path.join(sd, 'PRC_1944_07_18_05.hoi4'), 'Normal saves - PRC')
        assert os.path.basename(g) == 'Normal saves - PRC' and Store.source(g).endswith('Normal saves - PRC (restored).hoi4')
    assert mods_label(None) == '' and mods_label(Info('A', (1, 1, 1, 1), True, '', (), None)) == ''
    assert mods_label(Info('A', (1, 1, 1, 1), True, '', (), 5)) == '–' and mods_label(Info('A', (1, 1, 1, 1), True, '', ('X',), 5)) == 'X'
    assert short_list(['a'] * 7) == 'a, a, a, a, a and 2 more' or LANG == 'de'
    assert process_running(os.path.basename(sys.executable)) and not process_running('gibt-es-nicht.exe')
    assert game_running() in (True, False) and isinstance(installed_version(), str)
    print('Selbsttest ok')


if __name__ == '__main__':
    if '--test' in sys.argv:
        selftest()
    else:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # sharp text on scaled displays
        except OSError:
            pass
        # only one copy (autostart + double-click): a second start brings the running window to the front
        ctypes.windll.kernel32.CreateMutexW(None, False, 'HOI4IronmanSaver_single')
        if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            hwnd = ctypes.windll.user32.FindWindowW(TRAY_CLASS, None)
            if hwnd:
                ctypes.windll.user32.PostMessageW(hwnd, WM_SHOWAPP, 0, 0)
            sys.exit()
        App(minimized='--minimized' in sys.argv).run()
