"""HOI4 Ironman Saver: backs up Hearts of Iron IV Ironman saves automatically, lets you browse and restore them.

Start without arguments for the GUI, with --test for the self-check.
"""
import os, sys, re, json, time, queue, shutil, filecmp, struct, threading, ctypes, winreg, winsound
from collections import namedtuple
from ctypes import wintypes

APP = 'HOI4 Ironman Saver'
STEAM_ID = '394360'
CONF = os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')), 'HOI4IronmanSaver', 'einstellungen.json')
DEFAULTS = dict(keep=20, months=1, hotkey='Strg+Alt+S',
                folder=os.path.join(os.path.expanduser('~'), 'HOI4 Ironman Backups'))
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
POLL = 3          # seconds between folder scans while HOI4 runs
GAME_CHECK = 60   # seconds between checks whether HOI4 runs
AFTER_GAME = 150  # keep scanning this long after the last time HOI4 was seen (exit save)
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]  # HOI4 has no leap years

Info = namedtuple('Info', 'country date ironman version')    # date = (year, month, day, hour)
Backup = namedtuple('Backup', 'path info mtime size marked')


# ------------------------------------------------------------------ save files
def read_info(path):
    """Country, ingame date and Ironman flag from the first bytes of a .hoi4 file, or None."""
    try:
        with open(path, 'rb') as f:
            head = f.read(4096)
    except OSError:
        return None
    if head.startswith(b'HOI4txt'):
        t = head.decode('latin-1')
        d = re.search(r'date="(\d+)\.(\d+)\.(\d+)\.(\d+)"', t)
        p = re.search(r'player="(\w+)"', t)
        v = re.search(r'version="([^"]*)"', t)
        return Info(p.group(1) if p else '?', tuple(map(int, d.groups())), False, v.group(1) if v else '') if d else None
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


def fmt_date(d):
    return f'{d[2]:02d}.{d[1]:02d}.{d[0]} {d[3]:02d}:00' if d else '?'


def due(date, last, months):
    """Is a new backup needed?  Also after loading an older state (date goes back)."""
    if last is None or months <= 0 or date < last:
        return last != date or months <= 0
    return (date[0] * 12 + date[1]) - (last[0] * 12 + last[1]) >= months


def save_dirs():
    """HOI4 save folders: Documents (also when moved to OneDrive) and the Steam Cloud folders."""
    dirs = []
    buf = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:  # CSIDL_PERSONAL
        dirs.append(os.path.join(buf.value, 'Paradox Interactive', 'Hearts of Iron IV', 'save games'))
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k:
            ud = os.path.join(winreg.QueryValueEx(k, 'SteamPath')[0], 'userdata')
        dirs += [os.path.join(ud, u, STEAM_ID, 'remote', 'save games') for u in os.listdir(ud)]
    except OSError:
        pass
    return [os.path.normpath(d) for d in dirs if os.path.isdir(d)]


def key(path):
    """Same file, same key, however the path is spelled."""
    return os.path.normcase(os.path.abspath(path))


def parse_hotkey(name):
    """'Strg+Alt+S' -> (modifier flags, virtual-key code), or None if invalid."""
    *mods, k = name.split('+')
    if k not in KEYS or any(m not in MODS for m in mods):
        return None
    return sum(MODS[m] for m in set(mods)), KEYS[k]


def hotkey_name(mods, vk):
    return '+'.join([m for m, f in MODS.items() if mods & f] + [KEY_NAMES[vk]])


def hotkey_problem(mods, vk):
    """Why a combination can't be used, or None."""
    if vk not in KEY_NAMES:
        return 'Diese Taste geht leider nicht. Bitte einen Buchstaben, eine Zahl oder F1–F24 verwenden.'
    if not 0x70 <= vk <= 0x87 and not mods & 0xB:  # a letter alone would block typing everywhere
        return 'Buchstaben, Zahlen und ähnliche Tasten brauchen zusätzlich Strg, Alt oder Win.'
    return None


def autostart_cmd():
    if getattr(sys, 'frozen', False):
        return f'"{sys.executable}" --minimized'
    pyw = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
    return f'"{pyw}" "{os.path.abspath(sys.argv[0])}" --minimized'


def get_autostart():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return winreg.QueryValueEx(k, APP)[0]
    except OSError:
        return None


def set_autostart(on):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, autostart_cmd())
        else:
            try:
                winreg.DeleteValue(k, APP)
            except FileNotFoundError:
                pass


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
class Store:
    """One folder per Ironman game, inside it one .hoi4 file per backup and quelle.txt (original path)."""

    def __init__(self, root, keep):
        self.root, self.keep = root, keep
        os.makedirs(root, exist_ok=True)

    def games(self):
        out = []
        for n in sorted(os.listdir(self.root), key=str.lower):
            d = os.path.join(self.root, n)
            if os.path.isfile(os.path.join(d, 'quelle.txt')):
                out.append(d)
        return out

    def folder_for(self, save):
        name = re.sub(r'[<>:"/\\|?*]', '_', os.path.splitext(os.path.basename(save))[0]).strip() or 'Spiel'
        d = os.path.join(self.root, name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, 'quelle.txt'), 'w', encoding='utf-8') as f:
            f.write(os.path.abspath(save))
        return d

    @staticmethod
    def source(game):
        with open(os.path.join(game, 'quelle.txt'), encoding='utf-8') as f:
            return f.read().strip()

    @staticmethod
    def backups(game):
        out = []
        for n in os.listdir(game):
            if n.lower().endswith('.hoi4'):
                p = os.path.join(game, n)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                out.append(Backup(p, read_info(p), st.st_mtime, st.st_size, n[:-5].endswith(MARK)))
        return sorted(out, key=lambda b: ((b.info.date if b.info else (0,)), b.mtime), reverse=True)

    def last_date(self, game):
        bs = [b for b in self.backups(game) if b.info]
        return max(bs, key=lambda b: b.mtime).info.date if bs else None

    def add(self, save, info, marked=False):
        """Copy `save` into its game folder.  Returns the backup path (existing one if identical)."""
        game = self.folder_for(save)
        st = os.stat(save)
        for b in self.backups(game):
            # same file already backed up (content check too: a loaded state has a new time)
            if b.size == st.st_size and (abs(b.mtime - st.st_mtime) < 1 or filecmp.cmp(b.path, save, shallow=False)):
                return set_marked(b.path, True) if marked and not b.marked else b.path
        y, m, d, h = info.date
        base = name = f'{y:04d}-{m:02d}-{d:02d} {h:02d}h'
        n = 1
        while any(os.path.exists(os.path.join(game, name + s + '.hoi4')) for s in ('', MARK)):
            n += 1; name = f'{base} ({n})'
        dst = os.path.join(game, name + (MARK if marked else '') + '.hoi4')
        shutil.copy2(save, dst + '.part')  # copy2 keeps the game's save time
        os.replace(dst + '.part', dst)
        self.prune(game)
        return dst

    def prune(self, game):
        """Keep the newest `keep` unmarked backups, marked ones are never deleted."""
        free = sorted((b for b in self.backups(game) if not b.marked), key=lambda b: b.mtime, reverse=True)
        for b in free[self.keep:]:
            os.remove(b.path)


def set_marked(path, marked):
    stem = path[:-5]
    stem = stem[:-len(MARK)] if stem.endswith(MARK) else stem
    new = stem + (MARK if marked else '') + '.hoi4'
    if new != path:
        os.replace(path, new)
    return new


# ------------------------------------------------------------------ background work
class Worker(threading.Thread):
    """Scans the save folders, makes backups, handles hotkey and restore requests."""

    def __init__(self, conf, ui):
        super().__init__(daemon=True)
        self.conf, self.ui = conf, ui
        self.jobs = queue.Queue()
        self.dirs = save_dirs()
        self.seen, self.pending = {}, {}
        self.store = Store(conf['folder'], conf['keep'])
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
                    self.log(f'Spielprüfung fehlgeschlagen ({ex}), überwache sicherheitshalber.')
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
                self.log(f'Fehler: {ex}')
                self.ui.put(('error', str(ex)))

    def configure(self, conf):
        self.conf = conf
        self.store = Store(conf['folder'], conf['keep'])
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
                if not n.lower().endswith('.hoi4'):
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
                info = read_info(p)
                if info and info.ironman and due(info.date, self.store.last_date(self.store.folder_for(p)), self.conf['months']):
                    self.store.add(p, info)
                    self.log(f'Gesichert: {n[:-5]}  {info.country} {fmt_date(info.date)}')
                    self.ui.put(('refresh',))

    def newest_ironman(self):
        files = [os.path.join(d, n) for d in self.dirs for n in os.listdir(d) if n.lower().endswith('.hoi4')]
        for p in sorted(files, key=os.path.getmtime, reverse=True):
            info = read_info(p)
            if info and info.ironman:
                return p, info
        return None, None

    def hotkey(self):
        p, info = self.newest_ironman()
        if not p:
            winsound.MessageBeep(winsound.MB_ICONHAND)
            return self.log('Kein Ironman-Spielstand gefunden.')
        for _ in range(30):  # wait while the game is still writing
            a = os.stat(p); time.sleep(1); b = os.stat(p)
            if (a.st_mtime, a.st_size) == (b.st_mtime, b.st_size):
                break
        info = read_info(p) or info
        self.store.add(p, info, marked=True)
        self.seen[key(p)] = (b.st_mtime, b.st_size)
        winsound.MessageBeep(winsound.MB_OK)
        self.log(f'Markiert gesichert: {os.path.basename(p)[:-5]}  {fmt_date(info.date)}')
        self.ui.put(('refresh',))

    def restore(self, backup, start):
        if game_running():
            raise RuntimeError('HOI4 läuft noch. Bitte das Spiel zuerst beenden, sonst überschreibt es den Stand wieder.')
        target = Store.source(os.path.dirname(backup))
        if os.path.exists(target):  # keep the current state too, in case loading was a mistake
            info = read_info(target)
            if info:
                self.store.add(target, info)
        tmp = target + '.part'
        shutil.copyfile(backup, tmp)
        os.replace(tmp, target)
        now = time.time()
        os.utime(target, (now, now))  # newer than the Steam Cloud copy, so Steam keeps this one
        st = os.stat(target)
        self.seen[key(target)] = (st.st_mtime, st.st_size)
        info = read_info(backup)
        self.log(f'Geladen: {os.path.basename(target)[:-5]}  {fmt_date(info.date if info else None)}')
        self.ui.put(('refresh',))
        if start:
            self.start_game()

    def wake(self, seconds=AFTER_GAME):
        self.active_until = max(self.active_until, time.time() + seconds)

    def start_game(self):
        os.startfile(f'steam://rungameid/{STEAM_ID}')
        self.wake()  # watch right away, the minute check then keeps it going


class Hotkey(threading.Thread):
    """System-wide hotkey (works while the game has focus)."""

    def __init__(self, name, callback, ui):
        super().__init__(daemon=True)
        self.name, self.callback, self.ui = name, callback, ui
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


# ------------------------------------------------------------------ GUI
def load_conf():
    conf = dict(DEFAULTS)
    try:
        with open(CONF, encoding='utf-8') as f:
            conf.update(json.load(f))
    except (OSError, ValueError):
        pass
    if not parse_hotkey(conf['hotkey']):
        conf['hotkey'] = DEFAULTS['hotkey']
    return conf


def save_conf(conf):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF, 'w', encoding='utf-8') as f:
        json.dump(conf, f, indent=2, ensure_ascii=False)


class App:
    def __init__(self, minimized=False):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk
        self.conf = load_conf()
        self.ui = queue.Queue()
        self.worker = Worker(self.conf, self.ui)
        self.backups = []

        r = self.root = tk.Tk()
        r.title(APP)
        r.geometry('1100x650')
        r.minsize(800, 450)
        ttk.Style().configure('Treeview', rowheight=24)

        top = ttk.Frame(r, padding=(8, 8, 8, 0)); top.pack(fill='x')
        self.status = ttk.Label(top); self.status.pack(side='left')
        ttk.Button(top, text='Einstellungen', command=self.settings).pack(side='right')
        if get_autostart() and get_autostart() != autostart_cmd():
            set_autostart(True)  # the program was moved: point the entry to the new place
        self.autostart = tk.BooleanVar(value=bool(get_autostart()))
        ttk.Checkbutton(top, text='Mit Windows starten', variable=self.autostart,
                        command=lambda: set_autostart(self.autostart.get())).pack(side='right', padx=(0, 10))
        ttk.Button(top, text='HOI4 starten', command=lambda: self.worker.jobs.put(('start_game',))).pack(side='right', padx=6)

        pane = ttk.PanedWindow(r, orient='horizontal'); pane.pack(fill='both', expand=True, padx=8, pady=8)

        left = ttk.Frame(pane); pane.add(left, weight=2)
        ttk.Label(left, text='Spiele', font=('Segoe UI', 11, 'bold')).pack(anchor='w')
        self.games = ttk.Treeview(left, columns=('land', 'stand', 'ver', 'n'), selectmode='browse')
        for c, t, w in (('#0', 'Spiel', 190), ('land', 'Land', 45), ('stand', 'Neuester Stand', 115),
                        ('ver', 'Spielversion', 125), ('n', 'Stände', 50)):
            self.games.heading(c, text=t, anchor='w'); self.games.column(c, width=w, anchor='w', stretch=c == '#0')
        self.games.pack(fill='both', expand=True)
        self.games.bind('<<TreeviewSelect>>', lambda e: self.show_game())

        right = ttk.Frame(pane); pane.add(right, weight=5)
        bar = ttk.Frame(right); bar.pack(fill='x')
        self.title = ttk.Label(bar, text='Stände', font=('Segoe UI', 11, 'bold')); self.title.pack(side='left')
        self.only_marked = tk.BooleanVar()
        ttk.Checkbutton(bar, text='nur ★', variable=self.only_marked, command=self.fill_saves).pack(side='right')
        self.search = tk.StringVar()
        self.search.trace_add('write', lambda *a: self.fill_saves())
        ttk.Entry(bar, textvariable=self.search, width=22).pack(side='right', padx=6)
        ttk.Label(bar, text='Suche (z. B. 1940 oder 05.1940):').pack(side='right')

        self.line = tk.Canvas(right, height=74, bg='white', highlightthickness=1, highlightbackground='#ccc')
        self.line.pack(fill='x', pady=(6, 6))
        self.line.bind('<Button-1>', self.timeline_click)
        self.line.bind('<Configure>', lambda e: self.draw_timeline())

        self.saves = ttk.Treeview(right, columns=('mark', 'datum', 'zeit', 'ver', 'mb'), show='headings', selectmode='browse')
        for c, t, w in (('mark', '★', 30), ('datum', 'Ingame-Datum', 140), ('zeit', 'Gespeichert am', 140),
                        ('ver', 'Spielversion', 150), ('mb', 'Grösse', 70)):
            self.saves.heading(c, text=t, anchor='w'); self.saves.column(c, width=w, anchor='w', stretch=c == 'zeit')
        self.saves.tag_configure('marked', background='#fff4c2')
        self.saves.pack(fill='both', expand=True)
        self.saves.bind('<<TreeviewSelect>>', lambda e: self.draw_timeline())
        self.saves.bind('<Double-1>', lambda e: self.load(True))

        btn = ttk.Frame(right); btn.pack(fill='x', pady=(6, 0))
        ttk.Button(btn, text='▶  Laden und HOI4 starten', command=lambda: self.load(True)).pack(side='left')
        ttk.Button(btn, text='Nur laden', command=lambda: self.load(False)).pack(side='left', padx=6)
        ttk.Button(btn, text='★ Markieren an/aus', command=self.toggle_mark).pack(side='left')
        ttk.Button(btn, text='Löschen', command=self.delete).pack(side='left', padx=6)
        ttk.Button(btn, text='Ordner öffnen', command=self.open_folder).pack(side='right')

        bottom = ttk.Frame(r, padding=(8, 0, 8, 6)); bottom.pack(fill='x')
        self.state = ttk.Label(bottom, foreground='#555'); self.state.pack(side='right')
        self.logline = ttk.Label(bottom, foreground='#555'); self.logline.pack(side='left')

        self.hotkey = None
        self.start_hotkey()
        self.worker.start()
        self.refresh()
        r.after(300, self.pump)
        if minimized:
            r.iconify()

    # -- helpers
    def stop_hotkey(self):
        if self.hotkey:
            self.hotkey.stop()
            self.hotkey = None

    def start_hotkey(self):
        self.stop_hotkey()
        self.hotkey = Hotkey(self.conf['hotkey'], lambda: self.worker.jobs.put(('hotkey',)), self.ui)
        self.hotkey.start()
        self.hotkey.started.wait(2)
        hk = self.conf['hotkey'] if self.hotkey.ok else f'⚠ {self.conf["hotkey"]} ist belegt'
        self.status.config(text=f'Überwacht {len(self.worker.dirs)} Spielstand-Ordner  ·  alle {self.conf["months"]} Ingame-Monat(e)  ·  '
                                f'{self.conf["keep"]} Stände je Spiel  ·  {hk} = aktuellen Stand markiert sichern')
        if not self.hotkey.ok:
            from tkinter import messagebox
            messagebox.showwarning(APP, f'Die Tastenkombination {self.conf["hotkey"]} benutzt schon ein anderes Programm.\n\n'
                                        'Bitte unter Einstellungen eine andere wählen.')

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
                elif kind == 'error':
                    from tkinter import messagebox
                    messagebox.showerror(APP, rest[0])
        except queue.Empty:
            pass
        self.root.after(300, self.pump)

    def refresh(self):
        sel = self.games.selection()
        self.games.delete(*self.games.get_children())
        for g in self.worker.store.games():
            bs = Store.backups(g)
            newest = bs[0].info if bs and bs[0].info else None
            self.games.insert('', 'end', iid=g, text=os.path.basename(g),
                              values=(newest.country if newest else '', fmt_date(newest.date) if newest else '',
                                      fmt_version(newest.version) if newest else '', len(bs)))
        kids = self.games.get_children()
        keep = sel[0] if sel and sel[0] in kids else (kids[0] if kids else None)
        if keep:
            self.games.selection_set(keep)
        self.show_game()

    def show_game(self):
        sel = self.games.selection()
        self.backups = Store.backups(sel[0]) if sel else []
        self.title.config(text=os.path.basename(sel[0]) if sel else 'Stände')
        self.fill_saves()

    def visible(self):
        q = self.search.get().strip().lower()
        out = []
        for b in self.backups:
            d = b.info.date if b.info else None
            ver = fmt_version(b.info.version) if b.info else ''
            text = f'{os.path.basename(b.path)} {fmt_date(d)} {time.strftime("%d.%m.%Y %H:%M", time.localtime(b.mtime))} {ver}'.lower()
            if (not self.only_marked.get() or b.marked) and (not q or q in text):
                out.append(b)
        return out

    def fill_saves(self):
        sel = self.saves.selection()
        self.saves.delete(*self.saves.get_children())
        for b in self.visible():
            self.saves.insert('', 'end', iid=b.path, tags=('marked',) if b.marked else (),
                              values=('★' if b.marked else '', fmt_date(b.info.date if b.info else None),
                                      time.strftime('%d.%m.%Y %H:%M', time.localtime(b.mtime)),
                                      fmt_version(b.info.version) if b.info else '?', f'{b.size / 1e6:.0f} MB'))
        if sel and self.saves.exists(sel[0]):
            self.saves.selection_set(sel[0])
        self.draw_timeline()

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
        c = self.line
        c.delete('all')
        pts, rng = self.timeline_x()
        if not pts:
            c.create_text(10, 37, anchor='w', text='Noch keine Stände.', fill='#888')
            return
        y0, y1, w = rng
        c.create_line(20, 44, w - 20, 44, fill='#999')
        for y in range(y0, y1 + 1):
            x = 20 + (y - y0) / (y1 - y0) * (w - 40)
            c.create_line(x, 40, x, 48, fill='#999')
            c.create_text(x, 60, text=str(y), fill='#555', font=('Segoe UI', 8))
        sel = self.saves.selection()
        for b, x in pts:
            if sel and b.path == sel[0]:
                continue
            if b.marked:
                c.create_text(x, 30, text='★', fill='#e0a800', font=('Segoe UI', 14))
            else:
                c.create_oval(x - 4, 40, x + 4, 48, fill='#3b7dd8', outline='')
        for b, x in pts:
            if sel and b.path == sel[0]:
                c.create_oval(x - 7, 37, x + 7, 51, fill='#d83b3b', outline='white', width=2)
                c.create_text(x, 20, text=fmt_date(b.info.date), fill='#d83b3b', font=('Segoe UI', 8, 'bold'))

    def timeline_click(self, e):
        pts, _ = self.timeline_x()
        if pts:
            b, _ = min(pts, key=lambda p: abs(p[1] - e.x))
            self.saves.selection_set(b.path)
            self.saves.see(b.path)

    # -- actions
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
        if messagebox.askyesno(APP, f'„{os.path.basename(game)}“ auf den Stand {fmt_date(info.date if info else None)} zurücksetzen?\n\n'
                                    'Der aktuelle Stand wird vorher noch gesichert.'):
            self.worker.jobs.put(('restore', p, start))

    def toggle_mark(self):
        p = self.selected()
        if p:
            new = set_marked(p, not p[:-5].endswith(MARK))
            self.show_game()
            self.saves.selection_set(new)

    def delete(self):
        from tkinter import messagebox
        p = self.selected()
        if p and messagebox.askyesno(APP, 'Diesen Stand endgültig löschen?'):
            os.remove(p)
            self.refresh()

    def open_folder(self):
        sel = self.games.selection()
        os.startfile(sel[0] if sel else self.worker.store.root)

    def settings(self):
        tk, ttk = self.tk, self.ttk
        from tkinter import filedialog, messagebox
        w = tk.Toplevel(self.root); w.title('Einstellungen'); w.transient(self.root); w.grab_set(); w.resizable(False, False)
        f = ttk.Frame(w, padding=12); f.pack()
        keep = tk.IntVar(value=self.conf['keep']); months = tk.IntVar(value=self.conf['months'])
        folder = tk.StringVar(value=self.conf['folder']); hk = tk.StringVar(value=self.conf['hotkey'])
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
        rows = [('Stände je Spiel (markierte zählen nicht):', ttk.Spinbox(f, from_=1, to=500, textvariable=keep, width=8)),
                ('Abstand in Ingame-Monaten (0 = jede Speicherung):', ttk.Spinbox(f, from_=0, to=24, textvariable=months, width=8)),
                ('Tastenkombination zum markierten Sichern:', kf)]
        for i, (t, wid) in enumerate(rows):
            ttk.Label(f, text=t).grid(row=i, column=0, sticky='w', pady=3); wid.grid(row=i, column=1, sticky='w', pady=3)
        ttk.Label(f, text='Backup-Ordner:').grid(row=3, column=0, sticky='w', pady=3)
        fr = ttk.Frame(f); fr.grid(row=4, column=0, columnspan=2, sticky='we')
        ttk.Entry(fr, textvariable=folder, width=55).pack(side='left')
        ttk.Button(fr, text='…', width=3, command=lambda: folder.set(filedialog.askdirectory(initialdir=folder.get()) or folder.get())).pack(side='left', padx=4)
        ttk.Label(f, text='Tipp: Den Ordner nicht in OneDrive legen, jeder Stand ist 40–120 MB gross.',
                  foreground='#777').grid(row=5, column=0, columnspan=2, sticky='w', pady=(4, 0))

        def ok():
            try:
                k, m = int(keep.get()), int(months.get())
            except (ValueError, tk.TclError):
                return messagebox.showerror(APP, 'Bitte ganze Zahlen eingeben.', parent=w)
            if k < 1 or m < 0:
                return messagebox.showerror(APP, 'Mindestens 1 Stand, Abstand 0 oder mehr.', parent=w)
            self.conf = dict(self.conf, keep=k, months=m, folder=folder.get().strip() or DEFAULTS['folder'], hotkey=hk.get())
            save_conf(self.conf)
            self.worker.jobs.put(('configure', dict(self.conf)))
            w.destroy()  # closing the window restarts the hotkey with the new combination
        b = ttk.Frame(f); b.grid(row=6, column=0, columnspan=2, sticky='e', pady=(12, 0))
        ttk.Button(b, text='Abbrechen', command=w.destroy).pack(side='right')
        ttk.Button(b, text='Speichern', command=ok).pack(side='right', padx=6)

    def run(self):
        self.root.mainloop()


# ------------------------------------------------------------------ self-check
def selftest():
    import tempfile
    def binsave(path, hours, ironman=True):
        ver = b'Musketeer v1.17.5.2.ef5d (cdcd)'
        head = (b'HOI4bin' + b'\x35\x2a\x01\x00\x0f\x00\x03\x00GER' + b'\x4a\x28\x01\x00\x0c\x00' + struct.pack('<i', hours)
                + b'\xee\x00\x01\x00\x0f\x00' + struct.pack('<H', len(ver)) + ver)
        if ironman:
            head += b'\x13\x2d\x01\x00\x0f\x00\x04\x00test'
        with open(path, 'wb') as f:
            f.write(head + b'\0' * 1000)

    def hours(y, m, d, h):
        return ((y + 5000) * 365 + sum(DAYS[:m - 1]) + d - 1) * 24 + h - 1

    # date decoding, checked against a real save name: ita_1939_03_10_06
    assert hours(1939, 3, 10, 6) == 0x039f8a4d
    assert due((1936, 2, 1, 1), (1936, 1, 1, 1), 1) and not due((1936, 1, 20, 1), (1936, 1, 1, 1), 1)
    assert not due((1936, 3, 1, 1), (1936, 1, 1, 1), 3) and due((1936, 4, 1, 1), (1936, 1, 1, 1), 3)
    assert due((1936, 1, 1, 1), (1937, 1, 1, 1), 1)          # loaded an older state
    assert not due((1936, 1, 1, 1), (1936, 1, 1, 1), 1)      # saved twice at the same date
    assert due((1936, 1, 1, 2), None, 1) and due((1936, 1, 1, 2), (1936, 1, 1, 1), 0)

    with tempfile.TemporaryDirectory() as t:
        save = os.path.join(t, 'Ironman Test.hoi4')
        store = Store(os.path.join(t, 'backups'), keep=3)
        for i, mo in enumerate(range(1, 8)):
            binsave(save, hours(1936, mo, 1, 12))
            os.utime(save, (1e9 + i * 100, 1e9 + i * 100))
            info = read_info(save)
            assert info == Info('GER', (1936, mo, 1, 12), True, 'Musketeer v1.17.5.2.ef5d (cdcd)'), info
            assert fmt_version(info.version) == '1.17.5 Musketeer'
            p = store.add(save, info, marked=(mo == 2))
        game = store.games()[0]
        bs = Store.backups(game)
        assert len(bs) == 4 and sum(b.marked for b in bs) == 1, bs   # 3 newest + the marked one
        assert store.add(save, read_info(save)) == p                # identical file is not copied twice
        assert set_marked(p, True).endswith(MARK + '.hoi4')
        assert Store.source(game) == os.path.abspath(save)
        binsave(os.path.join(t, 'normal.hoi4'), hours(1936, 1, 1, 12), ironman=False)
        assert read_info(os.path.join(t, 'normal.hoi4')).ironman is False
    for name in ('Strg+Alt+S', 'F9', 'Strg+Shift+Num 5', 'Win+Pos1', 'Alt+F12'):
        assert hotkey_name(*parse_hotkey(name)) == name, name
    assert parse_hotkey('Strg+Ä') is None and parse_hotkey('Hyper+S') is None
    assert hotkey_problem(0, 0x53) and hotkey_problem(0x4, 0x53) and not hotkey_problem(0, 0x78)
    assert not hotkey_problem(0x3, 0x53) and hotkey_problem(0x2, 0xBA)
    assert autostart_cmd().endswith('--minimized')
    assert process_running(os.path.basename(sys.executable)) and not process_running('gibt-es-nicht.exe')
    assert game_running() in (True, False)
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
            hwnd = ctypes.windll.user32.FindWindowW(None, APP)
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                ctypes.windll.user32.SetForegroundWindow(hwnd)
            sys.exit()
        App(minimized='--minimized' in sys.argv).run()
