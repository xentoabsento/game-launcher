"""
Nebula Launcher (wersja Python / Tkinter)
=========================================
Game launcher w stylistyce fioletowo-czarnej. Wykrywa gry w popularnych
lokalizacjach, pozwala dodawać własne ścieżki i uruchamiać gry.

Wymaga wyłącznie standardowej biblioteki Pythona 3 (Tkinter) - bez instalacji
dodatkowych pakietów.

Uruchomienie:
    python launcher.py
"""

import os
import sys
import json
import hashlib
import threading
import subprocess
import tkinter as tk
from tkinter import filedialog, font as tkfont

# --------------------------------------------------------------------------
#  Motyw (fioletowo-czarny)
# --------------------------------------------------------------------------
COL = {
    "bg":          "#0d0a14",
    "bg_alt":      "#100c1a",
    "sidebar":     "#120d1f",
    "surface":     "#1a142b",
    "surface_hi":  "#241a3d",
    "border":      "#2c2147",
    "border_hi":   "#7c3aed",
    "violet":      "#8b5cf6",
    "violet_br":   "#a780ff",
    "violet_deep": "#6d28d9",
    "magenta":     "#c026d3",
    "text":        "#ece8f6",
    "text_dim":    "#b3a9cf",
    "text_mute":   "#756b94",
    "gold":        "#fbbf24",
    "danger":      "#e0245e",
}

# Paleta akcentów dla "okładek" gier (dobierana po nazwie).
ACCENTS = [
    ("#7c3aed", "#c026d3"),
    ("#6d28d9", "#a855f7"),
    ("#9333ea", "#ec4899"),
    ("#5b21b6", "#8b5cf6"),
    ("#a21caf", "#7c3aed"),
    ("#4c1d95", "#9333ea"),
]

# --------------------------------------------------------------------------
#  Wykrywanie gier
# --------------------------------------------------------------------------
EXE_BLACKLIST = [
    "unins", "setup", "install", "vcredist", "vc_redist", "dxsetup", "dxwebsetup",
    "directx", "dotnet", "redist", "crashpad", "crashhandler", "crashreport",
    "unitycrashhandler", "ueprereqsetup", "prereq", "touchup", "notification_helper",
    "cefprocess", "subprocess", "helper", "handler", "report", "diagnostic",
    "updater", "update", "cleanup", "uninstall", "config", "settings", "editor",
    "benchmark", "server", "dedicated", "eac", "easyanticheat", "battleye",
    "oalinst", "python", "node", "activation", "register",
]
DIR_BLACKLIST = [
    "_commonredist", "directx", "redist", "redistributable", "vcredist",
    "__installer", "dotnet", "support", "soundtrack", "dlc",
]


def detect_drives():
    drives = []
    for c in range(ord("C"), ord("Z") + 1):
        letter = f"{chr(c)}:\\"
        if os.path.exists(letter):
            drives.append(letter)
    return drives or ["C:\\"]


def get_steam_libraries(drives):
    result = []
    candidates = []
    for d in drives:
        candidates.append(os.path.join(d, "Program Files (x86)", "Steam", "steamapps", "libraryfolders.vdf"))
        candidates.append(os.path.join(d, "Program Files", "Steam", "steamapps", "libraryfolders.vdf"))
    import re
    for vdf in candidates:
        try:
            if not os.path.isfile(vdf):
                continue
            with open(vdf, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            for m in re.finditer(r'"path"\s*"([^"]+)"', content):
                lib = m.group(1).replace("\\\\", "\\")
                result.append(os.path.join(lib, "steamapps", "common"))
        except Exception:
            pass
    return result


def get_default_locations():
    drives = detect_drives()
    locs = []

    def add(path, source):
        locs.append({"dir": path, "source": source})

    for d in drives:
        add(os.path.join(d, "Program Files (x86)", "Steam", "steamapps", "common"), "Steam")
        add(os.path.join(d, "Program Files", "Steam", "steamapps", "common"), "Steam")
        add(os.path.join(d, "SteamLibrary", "steamapps", "common"), "Steam")
        add(os.path.join(d, "Steam", "steamapps", "common"), "Steam")
        add(os.path.join(d, "Program Files", "Epic Games"), "Epic Games")
        add(os.path.join(d, "Program Files (x86)", "Epic Games"), "Epic Games")
        add(os.path.join(d, "Epic Games"), "Epic Games")
        add(os.path.join(d, "Program Files (x86)", "GOG Galaxy", "Games"), "GOG")
        add(os.path.join(d, "GOG Games"), "GOG")
        add(os.path.join(d, "Program Files (x86)", "Ubisoft", "Ubisoft Game Launcher", "games"), "Ubisoft")
        add(os.path.join(d, "Program Files", "Ubisoft", "Ubisoft Game Launcher", "games"), "Ubisoft")
        add(os.path.join(d, "Program Files", "EA Games"), "EA")
        add(os.path.join(d, "Program Files (x86)", "EA Games"), "EA")
        add(os.path.join(d, "Program Files", "Origin Games"), "Origin")
        add(os.path.join(d, "Program Files (x86)", "Origin Games"), "Origin")
        add(os.path.join(d, "Riot Games"), "Riot")
        add(os.path.join(d, "Program Files (x86)", "Battle.net"), "Battle.net")
        add(os.path.join(d, "XboxGames"), "Xbox")

    for lib in get_steam_libraries(drives):
        locs.append({"dir": lib, "source": "Steam"})

    seen = set()
    out = []
    for loc in locs:
        key = loc["dir"].lower()
        if key in seen:
            continue
        seen.add(key)
        if os.path.isdir(loc["dir"]):
            out.append(loc)
    return out


def _normalize(name):
    return "".join(ch for ch in name.lower() if ch.isalnum())


def _is_blacklisted_exe(name):
    low = name.lower()
    return any(kw in low for kw in EXE_BLACKLIST)


def _collect_executables(root, max_depth=3):
    found = []

    def walk(d, depth):
        if depth > max_depth:
            return
        try:
            entries = list(os.scandir(d))
        except Exception:
            return
        for e in entries:
            try:
                if e.is_dir():
                    low = e.name.lower()
                    if any(b == low or b in low for b in DIR_BLACKLIST):
                        continue
                    walk(e.path, depth + 1)
                elif e.is_file() and e.name.lower().endswith(".exe"):
                    if _is_blacklisted_exe(e.name):
                        continue
                    try:
                        size = e.stat().st_size
                    except Exception:
                        size = 0
                    found.append({"path": e.path, "name": e.name, "depth": depth, "size": size})
            except Exception:
                continue

    walk(root, 0)
    return found


def _pick_best_executable(game_dir, game_name):
    exes = _collect_executables(game_dir)
    if not exes:
        return None
    norm_game = _normalize(game_name)
    best, best_score = None, float("-inf")
    for exe in exes:
        base = exe["name"][:-4]
        norm_exe = _normalize(base)
        score = 0
        if norm_exe and norm_exe == norm_game:
            score += 120
        elif norm_game and norm_game in norm_exe:
            score += 90
        elif norm_exe and norm_exe in norm_game:
            score += 70
        score -= exe["depth"] * 15
        score += min(exe["size"] / (1024 * 1024), 60)
        if score > best_score:
            best_score, best = score, exe
    return best["path"] if best else None


def _make_id(exe_path):
    return hashlib.md5(exe_path.lower().encode("utf-8")).hexdigest()[:16]


def scan_games(custom_paths):
    results = []
    seen_exe = set()
    locations = get_default_locations()

    def handle_game_dir(game_dir, game_name, source):
        exe = _pick_best_executable(game_dir, game_name)
        if not exe:
            return
        low = exe.lower()
        if low in seen_exe:
            return
        seen_exe.add(low)
        results.append({
            "id": _make_id(exe),
            "name": game_name,
            "exePath": exe,
            "installDir": game_dir,
            "source": source,
        })

    # Domyślne lokalizacje (każdy podkatalog = gra)
    for loc in locations:
        try:
            for e in os.scandir(loc["dir"]):
                if not e.is_dir():
                    continue
                if e.name.lower() in DIR_BLACKLIST:
                    continue
                handle_game_dir(e.path, e.name, loc["source"])
        except Exception:
            continue

    # Własne ścieżki
    for cp in custom_paths:
        if not os.path.isdir(cp):
            continue
        direct = [e for e in _collect_executables(cp, 1) if e["depth"] == 0]
        if direct:
            handle_game_dir(cp, os.path.basename(cp.rstrip("\\/")) or cp, "Własne")
        else:
            try:
                for e in os.scandir(cp):
                    if e.is_dir() and e.name.lower() not in DIR_BLACKLIST:
                        handle_game_dir(e.path, e.name, "Własne")
            except Exception:
                pass

    results.sort(key=lambda g: g["name"].lower())
    return results


# --------------------------------------------------------------------------
#  Konfiguracja
# --------------------------------------------------------------------------
def config_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "NebulaLauncher")


def config_path():
    return os.path.join(config_dir(), "config.json")


DEFAULT_CONFIG = {"customPaths": [], "favorites": [], "hidden": [], "lastPlayed": {}}


def load_config():
    try:
        with open(config_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        cfg = dict(DEFAULT_CONFIG)
        cfg.update(data)
        return cfg
    except Exception:
        return dict(DEFAULT_CONFIG)


def save_config(cfg):
    try:
        os.makedirs(config_dir(), exist_ok=True)
        with open(config_path(), "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print("Nie udało się zapisać konfiguracji:", e)


# --------------------------------------------------------------------------
#  Ciemny pasek tytułowy (Windows)
# --------------------------------------------------------------------------
def enable_dark_titlebar(window):
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        value = ctypes.c_int(1)
        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20 (lub 19 na starszych buildach)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)
            )
    except Exception:
        pass


# --------------------------------------------------------------------------
#  Aplikacja
# --------------------------------------------------------------------------
def plural(n):
    if n == 1:
        return "grę"
    m10, m100 = n % 10, n % 100
    if 2 <= m10 <= 4 and not (10 <= m100 < 20):
        return "gry"
    return "gier"


class NebulaLauncher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Nebula Launcher")
        self.geometry("1180x760")
        self.minsize(880, 560)
        self.configure(bg=COL["bg"])

        self.config_data = load_config()
        self.games = []
        self.filter = "all"
        self.search = ""
        self.toast_after = None

        self._init_fonts()
        self._build_ui()

        self.after(60, lambda: enable_dark_titlebar(self))
        self.after(150, self.scan)

    # ---------- czcionki ----------
    def _init_fonts(self):
        self.f_brand = tkfont.Font(family="Segoe UI Semibold", size=15)
        self.f_brand_sub = tkfont.Font(family="Segoe UI", size=9)
        self.f_h = tkfont.Font(family="Segoe UI Semibold", size=12)
        self.f_btn = tkfont.Font(family="Segoe UI Semibold", size=11)
        self.f_body = tkfont.Font(family="Segoe UI", size=10)
        self.f_small = tkfont.Font(family="Segoe UI", size=9)
        self.f_card = tkfont.Font(family="Segoe UI Semibold", size=11)
        self.f_tile = tkfont.Font(family="Segoe UI", size=34, weight="bold")

    # ---------- budowa interfejsu ----------
    def _build_ui(self):
        # Pasek górny (marka)
        topbar = tk.Frame(self, bg=COL["bg_alt"], height=52)
        topbar.pack(side="top", fill="x")
        topbar.pack_propagate(False)
        orb = tk.Canvas(topbar, width=18, height=18, bg=COL["bg_alt"], highlightthickness=0)
        orb.create_oval(2, 2, 16, 16, fill=COL["violet"], outline=COL["magenta"])
        orb.pack(side="left", padx=(18, 8), pady=16)
        tk.Label(topbar, text="NEBULA", font=self.f_brand, fg=COL["violet_br"], bg=COL["bg_alt"]).pack(side="left")
        tk.Label(topbar, text="  LAUNCHER", font=self.f_brand_sub, fg=COL["text_mute"], bg=COL["bg_alt"]).pack(side="left")

        body = tk.Frame(self, bg=COL["bg"])
        body.pack(side="top", fill="both", expand=True)

        self._build_sidebar(body)
        self._build_content(body)
        self._build_toast()

    def _build_sidebar(self, parent):
        sidebar = tk.Frame(parent, bg=COL["sidebar"], width=256)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        # przycisk skanowania
        scan_btn = self._accent_button(sidebar, "\u21bb  Skanuj gry", self.scan)
        scan_btn.pack(fill="x", padx=14, pady=(16, 14))

        # nawigacja / filtry
        self.nav_buttons = {}
        self.nav_counts = {}
        for key, label, dot in [
            ("all", "Wszystkie gry", COL["violet"]),
            ("favorites", "Ulubione", COL["gold"]),
            ("hidden", "Ukryte", COL["text_mute"]),
        ]:
            row = tk.Frame(sidebar, bg=COL["sidebar"], cursor="hand2")
            row.pack(fill="x", padx=10, pady=1)
            dotc = tk.Canvas(row, width=10, height=10, bg=COL["sidebar"], highlightthickness=0)
            dotc.create_oval(1, 1, 9, 9, fill=dot, outline="")
            dotc.pack(side="left", padx=(8, 8), pady=9)
            lbl = tk.Label(row, text=label, font=self.f_body, fg=COL["text_dim"], bg=COL["sidebar"])
            lbl.pack(side="left")
            cnt = tk.Label(row, text="0", font=self.f_small, fg=COL["text_mute"], bg=COL["sidebar"])
            cnt.pack(side="right", padx=10)
            self.nav_buttons[key] = (row, lbl, dotc)
            self.nav_counts[key] = cnt
            for w in (row, lbl, dotc, cnt):
                w.bind("<Button-1>", lambda e, k=key: self.set_filter(k))
        self._highlight_nav()

        # własne ścieżki
        hdr = tk.Frame(sidebar, bg=COL["sidebar"])
        hdr.pack(fill="x", padx=16, pady=(18, 4))
        tk.Label(hdr, text="WŁASNE ŚCIEŻKI", font=self.f_small, fg=COL["text_mute"], bg=COL["sidebar"]).pack(side="left")
        add_btn = tk.Label(hdr, text=" + ", font=self.f_btn, fg=COL["text_dim"], bg=COL["surface"], cursor="hand2")
        add_btn.pack(side="right")
        add_btn.bind("<Button-1>", lambda e: self.add_path())
        self._hover_bg(add_btn, COL["violet_deep"], COL["surface"], fg_hover="#ffffff", fg_normal=COL["text_dim"])

        self.paths_frame = tk.Frame(sidebar, bg=COL["sidebar"])
        self.paths_frame.pack(fill="x", padx=12)

        # info o lokalizacjach (na dole)
        self.loc_label = tk.Label(
            sidebar, text="", font=("Segoe UI", 8), fg=COL["text_mute"], bg=COL["sidebar"],
            justify="left", anchor="nw", wraplength=224,
        )
        self.loc_label.pack(side="bottom", fill="x", padx=14, pady=12)

        self._render_paths()

    def _build_content(self, parent):
        content = tk.Frame(parent, bg=COL["bg"])
        content.pack(side="left", fill="both", expand=True)

        # górny pasek: szukaj + statystyki
        top = tk.Frame(content, bg=COL["bg"])
        top.pack(fill="x", padx=20, pady=(16, 10))

        search_wrap = tk.Frame(top, bg=COL["surface"], highlightbackground=COL["border"], highlightthickness=1)
        search_wrap.pack(side="left")
        tk.Label(search_wrap, text="\U0001F50D", bg=COL["surface"], fg=COL["text_mute"]).pack(side="left", padx=(10, 4), pady=6)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self.on_search())
        entry = tk.Entry(
            search_wrap, textvariable=self.search_var, width=34, bd=0,
            bg=COL["surface"], fg=COL["text"], insertbackground=COL["violet_br"],
            font=self.f_body, highlightthickness=0,
        )
        entry.pack(side="left", padx=(0, 12), pady=7)

        self.title_label = tk.Label(top, text="Biblioteka", font=self.f_h, fg=COL["text"], bg=COL["bg"])
        self.title_label.pack(side="right")
        self.stats_label = tk.Label(top, text="", font=self.f_small, fg=COL["text_mute"], bg=COL["bg"])
        self.stats_label.pack(side="right", padx=(0, 14))

        # obszar przewijany z siatką
        wrap = tk.Frame(content, bg=COL["bg"])
        wrap.pack(fill="both", expand=True, padx=(14, 6), pady=(0, 10))
        self.wrap = wrap

        self.canvas = tk.Canvas(wrap, bg=COL["bg"], highlightthickness=0)
        self.scrollbar = tk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        self.grid_frame = tk.Frame(self.canvas, bg=COL["bg"])

        self.grid_window = self.canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.grid_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        # etykieta stanu (skanowanie / pusto)
        self.status_label = tk.Label(wrap, text="", font=self.f_h, fg=COL["text_dim"],
                                     bg=COL["bg"], justify="center")

    def _build_toast(self):
        self.toast = tk.Label(
            self, text="", font=self.f_body, bg=COL["surface_hi"], fg=COL["text"],
            padx=18, pady=10, bd=0,
        )

    # ---------- pomocnicze widżety ----------
    def _accent_button(self, parent, text, command):
        btn = tk.Label(parent, text=text, font=self.f_btn, fg="#ffffff", bg=COL["violet_deep"],
                       padx=14, pady=10, cursor="hand2")
        btn.bind("<Button-1>", lambda e: command())
        self._hover_bg(btn, COL["violet"], COL["violet_deep"])
        return btn

    def _hover_bg(self, widget, hover, normal, fg_hover=None, fg_normal=None):
        def on_enter(_):
            widget.configure(bg=hover)
            if fg_hover:
                widget.configure(fg=fg_hover)
        def on_leave(_):
            widget.configure(bg=normal)
            if fg_normal:
                widget.configure(fg=fg_normal)
        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)

    # ---------- nawigacja / filtry ----------
    def set_filter(self, key):
        self.filter = key
        self._highlight_nav()
        self.render()

    def _highlight_nav(self):
        for key, (row, lbl, dotc) in self.nav_buttons.items():
            active = key == self.filter
            bg = COL["surface"] if active else COL["sidebar"]
            row.configure(bg=bg)
            lbl.configure(bg=bg, fg=(COL["text"] if active else COL["text_dim"]))
            dotc.configure(bg=bg)

    def on_search(self):
        self.search = self.search_var.get().strip().lower()
        self.render()

    # ---------- ścieżki ----------
    def _render_paths(self):
        for w in self.paths_frame.winfo_children():
            w.destroy()
        paths = self.config_data.get("customPaths", [])
        if not paths:
            tk.Label(self.paths_frame, text="Brak własnych ścieżek", font=self.f_small,
                     fg=COL["text_mute"], bg=COL["sidebar"]).pack(anchor="w", padx=4, pady=4)
            return
        for p in paths:
            row = tk.Frame(self.paths_frame, bg=COL["surface"])
            row.pack(fill="x", pady=3)
            short = p if len(p) <= 30 else "..." + p[-27:]
            lbl = tk.Label(row, text=short, font=self.f_small, fg=COL["text_dim"], bg=COL["surface"], anchor="w")
            lbl.pack(side="left", fill="x", expand=True, padx=8, pady=6)
            rm = tk.Label(row, text="\u2715", font=self.f_small, fg=COL["text_mute"], bg=COL["surface"], cursor="hand2")
            rm.pack(side="right", padx=8)
            rm.bind("<Button-1>", lambda e, path=p: self.remove_path(path))
            self._hover_bg(rm, COL["surface"], COL["surface"], fg_hover=COL["danger"], fg_normal=COL["text_mute"])

    def add_path(self):
        folder = filedialog.askdirectory(title="Wybierz folder z grami")
        if not folder:
            return
        folder = os.path.normpath(folder)
        paths = self.config_data.setdefault("customPaths", [])
        if folder.lower() not in [x.lower() for x in paths]:
            paths.append(folder)
            save_config(self.config_data)
            self._render_paths()
            self.show_toast("Dodano ścieżkę. Skanuję ponownie...")
            self.scan()

    def remove_path(self, path):
        paths = self.config_data.get("customPaths", [])
        self.config_data["customPaths"] = [x for x in paths if x.lower() != path.lower()]
        save_config(self.config_data)
        self._render_paths()
        self.scan()

    # ---------- skanowanie ----------
    def scan(self):
        self._show_status("Przeszukuję dyski w poszukiwaniu gier...")
        custom = list(self.config_data.get("customPaths", []))

        def worker():
            try:
                games = scan_games(custom)
                locs = get_default_locations()
            except Exception as e:
                games, locs = [], []
                print("Błąd skanowania:", e)
            self.after(0, lambda: self._on_scan_done(games, locs))

        threading.Thread(target=worker, daemon=True).start()

    def _on_scan_done(self, games, locs):
        self.games = games
        if locs:
            txt = f"Wykryte lokalizacje ({len(locs)}):\n" + "\n".join(
                f"• {l['source']}: {l['dir']}" for l in locs[:8]
            )
            if len(locs) > 8:
                txt += f"\n… i {len(locs) - 8} więcej"
        else:
            txt = "Nie wykryto popularnych launcherów na dyskach."
        self.loc_label.configure(text=txt)
        self.render()
        self.show_toast(f"Znaleziono {len(games)} {plural(len(games))}.")

    # ---------- renderowanie ----------
    def _visible_games(self):
        fav = self.config_data.get("favorites", [])
        hidden = self.config_data.get("hidden", [])
        out = []
        for g in self.games:
            if self.filter == "favorites" and g["id"] not in fav:
                continue
            if self.filter == "hidden" and g["id"] not in hidden:
                continue
            if self.filter != "hidden" and g["id"] in hidden:
                continue
            if self.search and self.search not in g["name"].lower():
                continue
            out.append(g)
        return out

    def render(self):
        fav = self.config_data.get("favorites", [])
        hidden = self.config_data.get("hidden", [])
        self.nav_counts["all"].configure(text=str(len([g for g in self.games if g["id"] not in hidden])))
        self.nav_counts["favorites"].configure(text=str(len(fav)))
        self.nav_counts["hidden"].configure(text=str(len(hidden)))

        titles = {"all": "Wszystkie gry", "favorites": "Ulubione", "hidden": "Ukryte gry"}
        self.title_label.configure(text=titles.get(self.filter, "Biblioteka"))

        for w in self.grid_frame.winfo_children():
            w.destroy()

        games = self._visible_games()
        self.stats_label.configure(text=f"{len(games)} {plural(len(games))}")

        if not self.games:
            self._show_status("Brak wykrytych gier.\nKliknij „Skanuj gry” lub dodaj własną ścieżkę.")
            return
        if not games:
            self._show_status("Brak gier spełniających kryteria.")
            return

        self._hide_status()
        self._cards = games
        self._relayout_cards()

    def _relayout_cards(self):
        if not hasattr(self, "_cards"):
            return
        for w in self.grid_frame.winfo_children():
            w.destroy()
        width = self.canvas.winfo_width() or 800
        card_w = 184
        cols = max(1, width // card_w)
        for i in range(cols):
            self.grid_frame.grid_columnconfigure(i, weight=1, uniform="card")
        for idx, game in enumerate(self._cards):
            r, c = divmod(idx, cols)
            self._build_card(self.grid_frame, game).grid(
                row=r, column=c, padx=8, pady=8, sticky="nsew"
            )

    def _accent_for(self, name):
        h = int(hashlib.md5(name.encode("utf-8")).hexdigest(), 16)
        return ACCENTS[h % len(ACCENTS)]

    def _build_card(self, parent, game):
        fav = game["id"] in self.config_data.get("favorites", [])
        hidden = game["id"] in self.config_data.get("hidden", [])

        card = tk.Frame(parent, bg=COL["surface"], highlightbackground=COL["border"],
                        highlightthickness=1, cursor="hand2")

        # "okładka" - kolorowy kafelek z dużą literą
        c1, c2 = self._accent_for(game["name"])
        art = tk.Canvas(card, height=120, bg=c1, highlightthickness=0)
        art.pack(fill="x")
        art.bind("<Configure>", lambda e, cv=art, cc1=c1, cc2=c2, g=game: self._draw_art(cv, cc1, cc2, g))

        # przyciski akcji (na okładce)
        fav_btn = tk.Label(card, text=("\u2605" if fav else "\u2606"),
                           font=self.f_body, bg=c1, fg=(COL["gold"] if fav else "#ffffff"), cursor="hand2")
        fav_btn.place(x=8, y=6)
        fav_btn.bind("<Button-1>", lambda e, g=game: self.toggle_fav(g["id"]))

        hide_btn = tk.Label(card, text=("\U0001F441" if hidden else "\u2298"),
                            font=self.f_small, bg=c1, fg="#ffffff", cursor="hand2")
        hide_btn.place(relx=1.0, x=-26, y=8)
        hide_btn.bind("<Button-1>", lambda e, g=game: self.toggle_hide(g["id"]))

        # nazwa + źródło
        body = tk.Frame(card, bg=COL["surface"])
        body.pack(fill="x", padx=10, pady=(8, 4))
        name = game["name"] if len(game["name"]) <= 22 else game["name"][:21] + "…"
        tk.Label(body, text=name, font=self.f_card, fg=COL["text"], bg=COL["surface"],
                 anchor="w").pack(fill="x")
        tag = tk.Label(body, text=" " + game["source"] + " ", font=("Segoe UI", 8),
                       fg=COL["violet_br"], bg=COL["surface_hi"])
        tag.pack(anchor="w", pady=(4, 0))

        # przycisk Graj
        play = tk.Label(card, text="\u25B6  Graj", font=self.f_btn, fg="#ffffff",
                        bg=COL["violet_deep"], pady=7, cursor="hand2")
        play.pack(fill="x", padx=10, pady=(6, 10))
        play.bind("<Button-1>", lambda e, g=game: self.launch(g))
        self._hover_bg(play, COL["violet"], COL["violet_deep"])

        # podświetlenie ramki przy najechaniu
        def enter(_):
            card.configure(highlightbackground=COL["border_hi"])
        def leave(_):
            card.configure(highlightbackground=COL["border"])
        for w in (card, art, body):
            w.bind("<Enter>", enter)
            w.bind("<Leave>", leave)

        # dwuklik = uruchom
        for w in (card, art):
            w.bind("<Double-Button-1>", lambda e, g=game: self.launch(g))

        # prawy przycisk = otwórz folder
        for w in (card, art, body):
            w.bind("<Button-3>", lambda e, g=game: self.open_folder(g))

        return card

    def _draw_art(self, canvas, c1, c2, game):
        canvas.delete("art")
        w = canvas.winfo_width()
        h = canvas.winfo_height()
        # prosty "gradient" pionowy
        steps = 24
        for i in range(steps):
            ratio = i / (steps - 1)
            color = self._mix(c1, c2, ratio)
            y0 = int(h * i / steps)
            y1 = int(h * (i + 1) / steps) + 1
            canvas.create_rectangle(0, y0, w, y1, fill=color, outline=color, tags="art")
        letter = (game["name"].strip()[:1] or "?").upper()
        canvas.create_text(w // 2, h // 2, text=letter, font=self.f_tile, fill="#ffffff", tags="art")

    @staticmethod
    def _mix(c1, c2, t):
        a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
        b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
        m = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
        return f"#{m[0]:02x}{m[1]:02x}{m[2]:02x}"

    # ---------- akcje ----------
    def launch(self, game):
        exe = game["exePath"]
        if not os.path.exists(exe):
            self.show_toast("Plik gry nie istnieje (mógł zostać przeniesiony).", error=True)
            return
        self.show_toast(f"Uruchamiam: {game['name']}...")
        try:
            if sys.platform == "win32":
                os.startfile(exe)  # type: ignore[attr-defined]
            else:
                subprocess.Popen([exe], cwd=os.path.dirname(exe))
            self.config_data.setdefault("lastPlayed", {})[game["id"]] = True
            save_config(self.config_data)
        except Exception as e:
            self.show_toast(f"Nie udało się uruchomić: {e}", error=True)

    def open_folder(self, game):
        try:
            if sys.platform == "win32":
                os.startfile(game["installDir"])  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", game["installDir"]])
        except Exception:
            pass

    def toggle_fav(self, gid):
        fav = self.config_data.setdefault("favorites", [])
        if gid in fav:
            fav.remove(gid)
        else:
            fav.append(gid)
        save_config(self.config_data)
        self.render()

    def toggle_hide(self, gid):
        hidden = self.config_data.setdefault("hidden", [])
        if gid in hidden:
            hidden.remove(gid)
        else:
            hidden.append(gid)
        save_config(self.config_data)
        self.render()

    # ---------- stany / toast ----------
    def _show_status(self, text):
        self.canvas.pack_forget()
        self.scrollbar.pack_forget()
        self.status_label.configure(text=text)
        self.status_label.pack(expand=True)

    def _hide_status(self):
        self.status_label.pack_forget()
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

    def show_toast(self, text, error=False):
        self.toast.configure(text=text, bg=(COL["danger"] if error else COL["surface_hi"]))
        self.toast.place(relx=0.5, rely=1.0, anchor="s", y=-20)
        if self.toast_after:
            self.after_cancel(self.toast_after)
        self.toast_after = self.after(3200, self.toast.place_forget)

    # ---------- zdarzenia ----------
    def _on_canvas_resize(self, event):
        self.canvas.itemconfig(self.grid_window, width=event.width)
        self._relayout_cards()

    def _on_mousewheel(self, event):
        try:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass


if __name__ == "__main__":
    app = NebulaLauncher()
    app.mainloop()
