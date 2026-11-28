"""Oyunlik - Steam, Epic, GOG, Ubisoft ve elle eklenen oyunlar tek yerde.
Sunucu gerektirmez; internet yalnızca güncel Steam kapakları, oyun bilgileri ve başarımlar için kullanılır (kapatılabilir). Windows + Python 3.9+. Kapak resimleri için: pip install pillow"""
import base64
import ctypes
import json
import os
import queue
import re
import secrets
import shlex
import shutil
import struct
import subprocess
import sys
import threading
import time
import tkinter as tk
import uuid
from functools import lru_cache
from importlib.util import find_spec
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, simpledialog
from tkinter import font as tkfont
from urllib.parse import quote

try:
    import winreg
except ImportError:  # Windows dışı
    winreg = None

APP_ID = "oyunlik"  # güncelleme dosyası bu satırdan tanınır
VERSION = "2.6"

APP_FILE = Path(__file__).resolve()
DATA_DIR = Path(os.getenv("APPDATA") or Path.home()) / "Oyunlik"
DATA_FILE = DATA_DIR / "data.json"
CACHE_FILE = DATA_DIR / "cache.json"
LOGO_NAMES = ("logo.ico", "logo.png")  # launcher.pyw ile aynı klasörde aranır

THEMES = {
    "Modern": {"bg": "#121214", "panel": "#1a1a1e", "card": "#28282e", "text": "#f5f5f7", "accent": "#28b4f5"},
    "Gece":   {"bg": "#0f1115", "panel": "#151820", "card": "#222634", "text": "#e8eaf0", "accent": "#7c8cff"},
    "Açık":   {"bg": "#f4f5f7", "panel": "#ffffff", "card": "#e3e6ec", "text": "#1c2030", "accent": "#3b5bdb"},
    "OLED":   {"bg": "#000000", "panel": "#0a0a0a", "card": "#1a1a1a", "text": "#f0f0f0", "accent": "#00d68f"},
    "Neon":   {"bg": "#150a24", "panel": "#1f1035", "card": "#32194f", "text": "#f5e9ff", "accent": "#ff3ea5"},
    "Orman":  {"bg": "#101a14", "panel": "#17251c", "card": "#24382b", "text": "#e4f0e6", "accent": "#8fd16a"},
}
DEFAULTS = {**THEMES["Modern"], "title": "Oyunlik", "font": "Segoe UI", "card_width": 180, "gap": 18,
            "show_hero": True, "steam_art": True, "design": 2,
            "view": "Izgara", "sidebar": "Sol", "show_names": True, "show_source": True,
            "show_playtime": True, "animate": True,
            "sort": "A-Z"}
PROFILE = {"name": "Oyuncu", "bio": "", "avatar": "", "banner": "", "shape": "Daire",
           "name_color": "", "showcase": "", "title": ""}
DISCORD = {"enabled": False, "client_id": "", "details": "{oyun}", "state": "{platform}"}
TICK = 30  # çalışan oyunlar kaç saniyede bir kontrol edilsin

# Oyun olmayan, bilinen Steam programları (diğerleri oyun sayfasından taşınabilir)
PROGRAM_APPIDS = {"1840", "223850", "227260", "250820", "280680", "365670", "382110", "388080",
                  "431730", "431960", "629520", "908520", "993090", "1009850", "1173510",
                  "1325860", "1366800", "1905180"}
PROGRAM_NAMES = {"wallpaperengine", "losslessscaling", "steamvr", "obsstudio", "blender", "soundpad"}

# Tanınan emülatörler: dosya adının başı -> (ad, başlatma komutu, oyun dosyası uzantıları)
SORTS = ["A-Z", "Z-A", "Son oynanan", "En çok oynanan", "En az oynanan", "Platform"]
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
EMOJI_CODE = re.compile(r":(\w+):")

SWITCH = ("nsp", "xci", "nro", "nca", "nso")
EMULATORS = {
    "eden": ("Eden", '-f -g "{rom}"', SWITCH),
    "yuzu": ("yuzu", '-f -g "{rom}"', SWITCH),
    "suyu": ("suyu", '-f -g "{rom}"', SWITCH),
    "citron": ("Citron", '-f -g "{rom}"', SWITCH),
    "ryujinx": ("Ryujinx", '"{rom}"', SWITCH),
    "dolphin": ("Dolphin", '-b -e "{rom}"', ("iso", "rvz", "gcm", "wbfs", "ciso", "wad")),
    "pcsx2": ("PCSX2", '"{rom}"', ("iso", "chd", "cso", "bin")),
    "duckstation": ("DuckStation", '"{rom}"', ("cue", "chd", "pbp", "iso")),
    "ppsspp": ("PPSSPP", '"{rom}"', ("iso", "cso", "pbp", "chd")),
    "cemu": ("Cemu", '-g "{rom}"', ("wua", "wud", "wux", "rpx")),
    "rpcs3": ("RPCS3", '"{rom}"', ("bin", "self")),
}

# (kimlik, simge, ad, açıklama, ölçüt, hedef)
BADGES = [
    ("g1", "🎮", "İlk Adım", "Kütüphanede 1 oyun", "games", 1),
    ("g10", "📚", "Koleksiyoncu", "10 oyun", "games", 10),
    ("g25", "🗃", "Arşivci", "25 oyun", "games", 25),
    ("g50", "🏛", "Müze Müdürü", "50 oyun", "games", 50),
    ("g100", "👑", "Kütüphane Kralı", "100 oyun", "games", 100),
    ("h1", "⏱", "Isınma Turu", "Toplam 1 saat oyna", "hours", 1),
    ("h10", "🔥", "Alıştın", "Toplam 10 saat oyna", "hours", 10),
    ("h100", "⚔", "Tecrübeli", "Toplam 100 saat oyna", "hours", 100),
    ("h500", "🛡", "Usta", "Toplam 500 saat oyna", "hours", 500),
    ("h1000", "🏆", "Efsane", "Toplam 1000 saat oyna", "hours", 1000),
    ("one50", "💎", "Sadık", "Tek bir oyunda 50 saat", "longest", 50),
    ("played10", "🧭", "Kaşif", "10 farklı oyun oyna", "played", 10),
    ("p2", "🔗", "Çift Platform", "2 farklı platform", "platforms", 2),
    ("p4", "🌍", "Her Yerde", "4 farklı platform", "platforms", 4),
    ("fav5", "⭐", "Seçici", "5 favori oyun", "favorites", 5),
    ("style", "🎨", "Tarz Sahibi", "Profil resmi ekle", "avatar", 1),
]

# ---------- yardımcılar ----------
def reg_value(root, key, name):
    if not winreg:
        return None
    try:
        with winreg.OpenKey(getattr(winreg, root), key) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def reg_subkeys(root, key):
    if not winreg:
        return []
    try:
        with winreg.OpenKey(getattr(winreg, root), key) as k:
            return [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
    except OSError:
        return []


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path, value):
    """Yarım kalmış dosya oluşmaması için önce geçici dosyaya yazar."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def upgrade_settings(old):
    """Eski sürümün ayarlarını yeni tasarıma taşır; elle seçilen renklere dokunmaz."""
    old = dict(old)
    if old and old.get("design", 1) < 2:
        if all(old.get(k) == v for k, v in THEMES["Gece"].items()):
            old.update(THEMES["Modern"])
        if old.get("card_width") == 160:
            old["card_width"] = 180
        if old.get("sidebar") == "Gizli":
            old["sidebar"] = "Dar"
        old["design"] = 2
    return {**DEFAULTS, **old}


def day_key(offset=0):
    """Bugünün veya offset gün öncekinin YIL-AY-GÜN anahtarı."""
    return time.strftime("%Y-%m-%d", time.localtime(time.time() - offset * 86400))


WEEKDAYS = ("Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz")
MONTHS = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
          "Eylül", "Ekim", "Kasım", "Aralık")


def date_text(ts):
    if not ts:
        return "—"
    t = time.localtime(ts)
    return f"{t.tm_mday:02d} {MONTHS[t.tm_mon - 1]} {t.tm_year}"


def load_data():
    data = {"manual": [], "favorites": [], "hidden": [], "names": {}, "covers": {}, "settings": {},
            "profile": {}, "playtime": {}, "badges": {},
            "emulators": [], "kind": {}, "fixed": {}, "last_played": {}, "hero": {},
            "folders": {}, "emojis": {}, "discord": {}, "discord_games": {},
            "daily": {}, "progress": {}, "gameinfo": {}, "minfo": {},
            "ach": {}, "ach_custom": {}}
    data.update(read_json(DATA_FILE, {}))
    data["settings"] = upgrade_settings(data["settings"])
    data["profile"] = {**PROFILE, **data["profile"]}
    data["discord"] = {**DISCORD, **data["discord"]}
    for day in sorted(data["daily"])[:-400]:  # ISO tarih: sözlü sıralama eskiden yeniye
        del data["daily"][day]
    return data


def game(source, key, name, target, args="", cwd="", cover="", folder="", minutes=0, last=0,
         hero="", exe=""):
    return {"id": f"{source}:{key}", "source": source, "name": name, "target": target,
            "args": args, "cwd": cwd, "cover": cover, "folder": folder,
            "minutes": minutes, "last": last, "hero": hero, "exe": exe}


# ---------- tarayıcılar ----------
def steam_root():
    path = reg_value("HKEY_CURRENT_USER", r"Software\Valve\Steam", "SteamPath")
    return Path(path or r"C:\Program Files (x86)\Steam")


def steam_cover(root, appid):
    cache = root / "appcache" / "librarycache"
    old = cache / f"{appid}_library_600x900.jpg"
    if old.is_file():
        return str(old)
    for name in ("library_600x900.jpg", "library_capsule.jpg"):
        for found in (cache / appid).rglob(name):
            return str(found)
    return ""


def steam_hero(root, appid):
    cache = root / "appcache" / "librarycache"
    old = cache / f"{appid}_library_hero.jpg"
    if old.is_file():
        return str(old)
    for found in (cache / appid).rglob("library_hero.jpg"):
        return str(found)
    return ""


def parse_vdf(text):
    """Steam'in ayar dosyası biçimini sözlüğe çevirir (anahtarlar küçük harf)."""
    top = {}
    stack, key = [top], None
    for quoted, brace in re.findall(r'"((?:\\.|[^"\\])*)"|([{}])', text):
        if brace == "{":
            child = {}
            stack[-1][key or ""] = child
            stack.append(child)
            key = None
        elif brace == "}":
            if len(stack) > 1:
                stack.pop()
        elif key is None:
            key = quoted.lower()
        else:
            stack[-1][key] = quoted
            key = None
    return top


def steam_playtimes(root):
    """Son kullanılan Steam hesabı için {oyun: (dakika, son oynama zamanı)}."""
    try:
        files = list((root / "userdata").glob("*/config/localconfig.vdf"))
        newest = max(files, key=lambda f: f.stat().st_mtime)
        node = parse_vdf(newest.read_text("utf-8", "ignore"))
        for key in ("userlocalconfigstore", "software", "valve", "steam", "apps"):
            node = node[key]
        return {appid: (int(info.get("playtime", 0)), int(info.get("lastplayed", 0)))
                for appid, info in node.items() if isinstance(info, dict)}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def scan_steam(root=None):
    root = root or steam_root()
    libraries = {root}
    try:
        text = (root / "steamapps" / "libraryfolders.vdf").read_text("utf-8", "ignore")
        libraries |= {Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', text)}
    except OSError:
        pass
    games = {}
    minutes = steam_playtimes(root)
    for library in libraries:
        for manifest in (library / "steamapps").glob("appmanifest_*.acf"):
            try:
                text = manifest.read_text("utf-8", "ignore")
            except OSError:
                continue
            info = {k.lower(): v for k, v in re.findall(r'"(\w+)"\s+"([^"]*)"', text)}
            appid, name = info.get("appid"), info.get("name")
            flags = info.get("stateflags", "4")
            if not appid or not name or not (flags.isdigit() and int(flags) & 4):
                continue
            if appid == "228980" or name.startswith(("Proton ", "Steam Linux Runtime")):
                continue
            games[appid] = game("Steam", appid, name, f"steam://rungameid/{appid}",
                            cover=steam_cover(root, appid), hero=steam_hero(root, appid),
                                minutes=minutes.get(appid, (0, 0))[0],
                                last=minutes.get(appid, (0, 0))[1],
                            folder=str(library / "steamapps" / "common" / info["installdir"])
                            if info.get("installdir") else "")
    return list(games.values())


def scan_epic(folder=None):
    games = scan_epic_classic(folder) + scan_epic_new()
    unique = {g["id"]: g for g in games}  # iki launcher da kuruluysa tekrarı önle
    return list(unique.values())


def scan_epic_classic(folder=None):
    folder = folder or Path(os.getenv("PROGRAMDATA", r"C:\ProgramData")) / "Epic/EpicGamesLauncher/Data/Manifests"
    games = []
    for item in folder.glob("*.item"):
        try:
            m = json.loads(item.read_text(encoding="utf-8-sig"))
            app = m["AppName"]
            categories = m.get("AppCategories", [])
            if m.get("bIsIncompleteInstall") or (categories and "games" not in categories):
                continue
            if m.get("MainGameAppName", app) not in ("", app):  # DLC
                continue
            if not Path(m.get("InstallLocation", "")).is_dir():
                continue
            ident = quote(f'{m["CatalogNamespace"]}:{m["CatalogItemId"]}:{app}', safe="")
            url = f"com.epicgames.launcher://apps/{ident}?action=launch&silent=true"
            program = m.get("LaunchExecutable")
            games.append(game("Epic", app, m["DisplayName"], url, folder=m["InstallLocation"],
                              exe=str(Path(m["InstallLocation"]) / program) if program else ""))
        except (OSError, ValueError, KeyError):
            continue
    return games


def scan_epic_new():
    """Yeni (eglv2) launcher: .item dosyası yok, oyunlar %LOCALAPPDATA%\\com.epicgames.eglv2
    altında installations.jsonl günlüğü ve cache/prod/catalog-cache.json ile tutulur."""
    base = Path(os.getenv("LOCALAPPDATA", "")) / "com.epicgames.eglv2"
    log = base / "installations.jsonl"
    if not log.is_file():
        return []
    catalog = {}
    try:
        cache = json.loads((base / "cache" / "prod" / "catalog-cache.json")
                           .read_text(encoding="utf-8-sig"))
        catalog = cache.get("items", {})
    except (OSError, ValueError):
        pass
    installs = {}
    for line in log.read_text("utf-8", "ignore").splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if isinstance(m, dict) and m.get("installationId"):
            installs[m["installationId"]] = m  # günlük dosyası: son satır güncel durumdur
    games = []
    for m in installs.values():
        folder_path = m.get("dir") or ""
        if not folder_path or m.get("parentInstallationId") or not Path(folder_path).is_dir():
            continue  # parentInstallationId: ana oyunla kurulan DLC/ek paket
        item = catalog.get(m.get("itemId") or "") or {}
        item = item.get("item", {}) if isinstance(item, dict) else {}
        cats = [c.get("path") for c in item.get("categories", []) if isinstance(c, dict)]
        if cats and "games" not in cats:
            continue
        name = item.get("title") or Path(folder_path).name
        app = next((r.get("appId") for r in (item.get("releaseInfo") or [])
                    if isinstance(r, dict) and r.get("appId")), m.get("artifactId") or "")
        ident = quote(f'{m.get("namespace", "")}:{m.get("itemId", "")}:{app}', safe="")
        url = f"com.epicgames.launcher://apps/{ident}?action=launch&silent=true"
        games.append(game("Epic", app or m["installationId"][:12], name, url, folder=folder_path))
    return games


def scan_gog():
    base = r"SOFTWARE\WOW6432Node\GOG.com\Games"
    games = []
    for gid in reg_subkeys("HKEY_LOCAL_MACHINE", base):
        def val(n):
            return reg_value("HKEY_LOCAL_MACHINE", f"{base}\\{gid}", n) or ""
        exe, name = val("exe"), val("gameName")
        if name and not val("dependsOn") and Path(exe).is_file():
            games.append(game("GOG", gid, name, exe, val("launchParam"), val("workingDir"),
                              folder=str(Path(exe).parent)))
    return games


def scan_ubisoft():
    base = r"SOFTWARE\WOW6432Node\Ubisoft\Launcher\Installs"
    games = []
    for gid in reg_subkeys("HKEY_LOCAL_MACHINE", base):
        folder = reg_value("HKEY_LOCAL_MACHINE", f"{base}\\{gid}", "InstallDir")
        if folder and Path(folder).is_dir():
            games.append(game("Ubisoft", gid, Path(folder).name, f"uplay://launch/{gid}/0",
                              folder=folder))
    return games


def emulator_preset(path):
    stem = Path(path).stem.casefold()
    return next((value for prefix, value in EMULATORS.items() if stem.startswith(prefix)), None)


def clean_name(stem):
    """'Oyun_Adi [0100ABC][v0] (EU)' -> 'Oyun Adi'"""
    name = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", stem).replace("_", " ")
    return " ".join(name.split()) or stem


def find_roms(folder, extensions):
    """Klasördeki oyun dosyaları; güncelleme ve ek paket olduğu adından belli olanlar atlanır."""
    extra = re.compile(r"\[(upd|update|dlc)\]|\[v[1-9]\d*\]", re.I)
    return sorted(str(p) for p in Path(folder).rglob("*")
                  if p.suffix[1:].casefold() in extensions and not extra.search(p.name) and p.is_file())


def manual_game(m, emulators=()):
    path = m["path"]
    # Elle eklenenlerde yalnızca seçilen .exe izlenir; kısayolların hedefi bilinmez.
    item = game("Diğer", m["key"], m["name"], path, cwd=str(Path(path).parent),
                folder=path if path.lower().endswith(".exe") else "")
    if m.get("emulator"):
        emulator = next((e for e in emulators if e["key"] == m["emulator"]), None)
        item.update(source=emulator["name"] if emulator else "Emülatör", emulator=m["emulator"])
    return item


def scan_all(manual, emulators=()):
    found = []
    for scanner in (scan_steam, scan_epic, scan_gog, scan_ubisoft):
        try:
            found += scanner()
        except Exception:  # bir kaynak bozuksa diğerleri yine gelsin
            pass
    for m in manual:
        found.append(manual_game(m, emulators))
    return found


# ---------- oynama süresi ----------
def running_programs():
    """Çalışan programların tam yollarını döndürür (sadece Windows)."""
    if not hasattr(ctypes, "windll"):
        return []
    from ctypes import wintypes
    kernel, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    ids, used = (wintypes.DWORD * 4096)(), wintypes.DWORD()
    if not psapi.EnumProcesses(ids, ctypes.sizeof(ids), ctypes.byref(used)):
        return []
    paths = []
    buffer = ctypes.create_unicode_buffer(1024)
    for pid in ids[:used.value // ctypes.sizeof(wintypes.DWORD)]:
        handle = kernel.OpenProcess(0x1000, False, pid)  # yalnızca sınırlı bilgi okuma izni
        if handle:
            size = wintypes.DWORD(len(buffer))
            if kernel.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                paths.append(buffer.value)
            kernel.CloseHandle(handle)
    return paths


def running_games(games, programs):
    def norm(path):
        return path.replace("/", "\\").rstrip("\\").casefold()

    folders = [(norm(g["folder"]), g["id"]) for g in games if len(g.get("folder", "")) > 3]
    folders.sort(key=lambda f: len(f[0]), reverse=True)  # en özel klasör önce
    found = set()
    for program in map(norm, programs):
        for folder, gid in folders:
            if program == folder or program.startswith(folder + "\\"):
                found.add(gid)
                break
    return found


def duration(seconds):
    hours, minutes = divmod(int(seconds) // 60, 60)
    return f"{hours} sa {minutes} dk" if hours else f"{minutes} dk"


# ---------- Windows ile başlatma ve dosya konumu ----------
def autostart_command():
    program = Path(sys.executable)
    windowless = program.with_name("pythonw.exe")
    return f'"{windowless if windowless.is_file() else program}" "{APP_FILE}"'


def autostart_enabled():
    return reg_value("HKEY_CURRENT_USER", RUN_KEY, "Oyunlik") is not None


def set_autostart(enabled):
    if not winreg:
        raise OSError("Bu özellik yalnızca Windows'ta çalışır.")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, "Oyunlik", 0, winreg.REG_SZ, autostart_command())
        elif autostart_enabled():
            winreg.DeleteValue(key, "Oyunlik")


def show_in_explorer(path):
    """Dosyaysa klasörünü açıp seçili gösterir, klasörse içini açar."""
    path = os.path.normpath(path)
    if not hasattr(os, "startfile"):
        raise OSError("Bu özellik yalnızca Windows'ta çalışır.")
    if os.path.isfile(path):
        subprocess.Popen(f'explorer /select,"{path}"')
    else:
        os.startfile(path)


# ---------- logo ve kısayol ----------
def find_logo():
    for name in LOGO_NAMES:
        path = APP_FILE.with_name(name)
        if path.is_file():
            return path
    return None


def logo_icon():
    """Kısayol için .ico yolunu döndürür; yalnızca png varsa Pillow ile çevirir."""
    logo = find_logo()
    if not logo or logo.suffix.lower() == ".ico":
        return logo
    target = DATA_DIR / "oyunlik.ico"
    if not target.is_file() or target.stat().st_mtime < logo.stat().st_mtime:
        from PIL import Image, ImageOps
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with Image.open(logo) as image:
            image = ImageOps.contain(image.convert("RGBA"), (256, 256))
            square = Image.new("RGBA", (256, 256), (0, 0, 0, 0))  # kare değilse ortala
            square.paste(image, ((256 - image.width) // 2, (256 - image.height) // 2))
            square.save(target, sizes=[(s, s) for s in (16, 32, 48, 64, 128, 256)])
    return target


def set_app_icon(root):
    """Pencere ve görev çubuğu simgesini logo yapar."""
    logo = find_logo()
    if not logo:
        return
    try:
        if logo.suffix.lower() == ".ico":
            root.iconbitmap(default=str(logo))
        else:
            root.logo_image = tk.PhotoImage(file=str(logo))  # referans tutulmazsa silinir
            root.iconphoto(True, root.logo_image)
    except tk.TclError:
        pass


def create_shortcut(name="Oyunlik"):
    """Masaüstüne logolu kısayol koyar (Gezgin'de Python simgesi yerine logo görünür)."""
    if os.name != "nt":
        raise OSError("Bu özellik yalnızca Windows'ta çalışır.")
    icon = logo_icon()
    program = Path(sys.executable)
    windowless = program.with_name("pythonw.exe")
    program = windowless if windowless.is_file() else program

    def quote(value):
        return str(value).replace("'", "''")

    script = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut("
        f"(Join-Path ([Environment]::GetFolderPath('Desktop')) '{quote(name)}.lnk'));"
        f"$s.TargetPath='{quote(program)}';$s.Arguments='\"{quote(APP_FILE)}\"';"
        f"$s.WorkingDirectory='{quote(APP_FILE.parent)}';"
        + (f"$s.IconLocation='{quote(icon)}';" if icon else "") + "$s.Save()")
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    subprocess.run(["powershell", "-NoProfile", "-EncodedCommand", encoded], check=True,
                   capture_output=True, creationflags=0x08000000)  # pencere açma
    return icon is not None


# ---------- Discord ----------
class DiscordError(Exception):
    pass


def presence_fill(template, values):
    """{oyun}, {platform}, {sure} etiketlerini doldurur; bilinmeyen etiketlere dokunmaz."""
    return re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), m.group(0)), template)


def presence_line(text):
    """Discord satırları 2-128 karakter olmalı; olmayanı boş döndürür."""
    text = " ".join(text.split())[:128]
    return text if len(text) >= 2 else ""


def valid_app_id(text):
    return bool(re.fullmatch(r"\d{15,25}", text))


class DiscordPresence:
    """Discord masaüstü uygulamasının yerel kanalıyla "Oynuyor" durumunu gönderir.
    Ek paket gerekmez; işi arka plandaki bir iş parçacığı yapar."""

    def __init__(self):
        self.status = "Kapalı"
        self.want = None  # (uygulama kimliği, etkinlik) ya da None
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.thread = None

    def set(self, client_id, activity):
        """İstenen durumu bildirir; None verilirse Discord'daki durum kalkar."""
        with self.lock:
            self.want = (client_id, activity) if client_id and activity else None
            if self.want and not self.thread:
                self.thread = threading.Thread(target=self.run, daemon=True)
                self.thread.start()
        self.wake.set()

    @staticmethod
    def send(pipe, opcode, payload):
        body = json.dumps(payload).encode("utf-8")
        pipe.write(struct.pack("<II", opcode, len(body)) + body)

    @staticmethod
    def receive(pipe):
        def read(size):
            data = b""
            while len(data) < size:
                chunk = pipe.read(size - len(data))
                if not chunk:
                    raise OSError("Discord bağlantısı koptu.")
                data += chunk
            return data

        opcode, size = struct.unpack("<II", read(8))
        if size > 1_000_000:
            raise OSError("Beklenmeyen Discord yanıtı.")
        return opcode, json.loads(read(size).decode("utf-8"))

    def connect(self, client_id):
        for number in range(10):
            try:
                pipe = open(rf"\\?\pipe\discord-ipc-{number}", "r+b", buffering=0)
            except OSError:
                continue
            try:
                self.send(pipe, 0, {"v": 1, "client_id": client_id})
                _, reply = self.receive(pipe)
            except (OSError, ValueError, struct.error):
                pipe.close()
                continue
            if reply.get("evt") == "READY":
                return pipe
            pipe.close()
            raise DiscordError("Uygulama kimliği Discord tarafından kabul edilmedi.")
        raise DiscordError("Discord açık değil (masaüstü uygulaması gerekli).")

    def push(self, pipe, activity):
        self.send(pipe, 1, {"cmd": "SET_ACTIVITY", "nonce": str(uuid.uuid4()),
                            "args": {"pid": os.getpid(), "activity": activity}})
        _, reply = self.receive(pipe)
        if reply.get("evt") == "ERROR":
            raise DiscordError(str((reply.get("data") or {}).get("message", "Discord durumu reddetti.")))

    def run(self):
        pipe = pipe_id = sent = None
        while True:
            with self.lock:
                want = self.want
            wait = 60
            try:
                if pipe and (not want or want[0] != pipe_id):
                    pipe.close()  # bağlantı kapanınca Discord durumu temizler
                    pipe = sent = None
                if want:
                    if not pipe:
                        pipe, pipe_id, sent = self.connect(want[0]), want[0], None
                    key = json.dumps(want[1], sort_keys=True)
                    if key != sent:
                        self.push(pipe, want[1])
                        sent = key
                    self.status = "Bağlı · oyun gösteriliyor"
                else:
                    self.status = "Hazır · oyun bekleniyor"
            except (DiscordError, OSError, ValueError, struct.error) as e:
                self.status = str(e) if isinstance(e, DiscordError) else \
                    "Discord ile bağlantı koptu; yeniden denenecek."
                if pipe:
                    try:
                        pipe.close()
                    except OSError:
                        pass
                pipe = sent = None
                wait = 15
            if not self.wake.wait(wait):
                sent = None  # Discord yeniden başlamış olabilir: durumu tekrar gönder
            self.wake.clear()


# ---------- güncelleme ----------
def version_number(text):
    return tuple(map(int, text.split(".")))



BACKUP_DIR = DATA_DIR / "yedek"
PREVIOUS = BACKUP_DIR / "onceki-surum.pyw"


def read_version(path):
    """Dosya geçerli bir Oyunlik sürümüyse sürüm numarasını döndürür."""
    try:
        if Path(path).stat().st_size > 5_000_000:
            raise ValueError("Dosya beklenenden çok büyük.")
        text = Path(path).read_text(encoding="utf-8-sig")
        version = re.search(r'^VERSION = "(\d+(?:\.\d+)*)"', text, re.M)
        if not re.search(r'^APP_ID = "oyunlik"', text, re.M) or not version:
            raise ValueError("Bu dosya bir Oyunlik güncellemesi değil.")
        compile(text, str(path), "exec")
    except (OSError, UnicodeError, SyntaxError) as e:
        raise ValueError(f"Dosya okunamadı ya da bozuk: {e}") from e
    return version.group(1)


def starts_ok(path):
    """Yeni sürümü gizli pencereyle deneme amaçlı açar."""
    try:
        return subprocess.run([sys.executable, str(path), "--check"], capture_output=True,
                              timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def install_update(source, target=APP_FILE, check=starts_ok):
    """Yeni dosyayı dener, eskisini ve verileri yedekler, sonra yerine koyar."""
    read_version(source)
    temp = target.with_name(target.stem + ".yeni.pyw")
    try:
        shutil.copyfile(source, temp)
        if not check(temp):
            raise ValueError("Yeni sürüm açılış denemesini geçemedi. Mevcut sürüm korundu.")
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(target, PREVIOUS)
        if DATA_FILE.is_file():
            shutil.copyfile(DATA_FILE, BACKUP_DIR / "data-yedek.json")
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


# ---------- Steam kapakları ----------
ART_DIR = DATA_DIR / "kapaklar"
ART_FILE = DATA_DIR / "art.json"
ART_HOST = "https://shared.akamai.steamstatic.com/store_item_assets/"
ART_AGE = 24 * 3600  # güncel kapak günde bir kontrol edilir


def download(url, limit=8_000_000):
    from urllib.request import Request, urlopen  # açılışı yavaşlatmasın diye burada
    with urlopen(Request(url, headers={"User-Agent": "Oyunlik"}), timeout=10) as response:
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError("dosya çok büyük")
    return content


@lru_cache(maxsize=4096)
def simple_name(name):
    return re.sub(r"[\W_]|[®™©]", "", name.casefold())


def search_appid(name):
    """Steam mağazasında adı birebir eşleşen oyunu bulur; yanlış kapak koymaz."""
    url = f"https://store.steampowered.com/api/storesearch/?term={quote(name)}&l=english&cc=US"
    for item in json.loads(download(url)).get("items", []):
        if item.get("type") == "app" and simple_name(item.get("name", "")) == simple_name(name):
            return str(item["id"])
    return None


def store_art(appids):
    """Mağazanın güncel kapak ve afiş adreslerini döndürür."""
    query = {"ids": [{"appid": int(a)} for a in appids],
             "context": {"language": "english", "country_code": "US"},
             "data_request": {"include_assets": True}}
    url = "https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json="
    reply = json.loads(download(url + quote(json.dumps(query, separators=(",", ":")))))
    result = {}
    for item in reply.get("response", {}).get("store_items", []):
        assets = item.get("assets") or {}
        pattern = assets.get("asset_url_format", "")
        if "${FILENAME}" not in pattern or "://" in pattern:
            continue
        urls = {}
        for kind, keys in (("cover", ("library_capsule_2x", "library_capsule")),
                           ("hero", ("library_hero", "library_hero_2x"))):
            name = next((assets[k] for k in keys if assets.get(k)), None)
            if name:
                urls[kind] = ART_HOST + pattern.replace("${FILENAME}", name)
        result[str(item.get("appid"))] = urls
    return result


def art_path(gid, kind):
    return ART_DIR / f"{re.sub(r'[^0-9A-Za-z-]', '_', gid)}-{kind}.jpg"


def fetch_art(wanted, index, results):
    """Arka planda çalışır. wanted: [(oyun kimliği, ad, Steam numarası ya da None)]."""
    try:
        ART_DIR.mkdir(parents=True, exist_ok=True)
        for start in range(0, len(wanted), 40):
            batch = []
            for gid, name, appid in wanted[start:start + 40]:
                if not appid:
                    appid = search_appid(name)
                    time.sleep(0.3)
                batch.append((gid, name, appid))
            ids = [a for _, _, a in batch if a]
            found = store_art(ids) if ids else {}
            for gid, name, appid in batch:
                old = index.get(gid, {})
                entry = {"checked": time.time(), "name": name}
                urls = dict(found.get(appid, {}))
                if appid:  # mağaza bilgi vermezse klasik adresler denenir
                    base = f"{ART_HOST}steam/apps/{appid}/"
                    urls.setdefault("cover", base + "library_600x900.jpg")
                    urls.setdefault("hero", base + "library_hero.jpg")
                for kind, url in urls.items():
                    path = art_path(gid, kind)
                    if old.get(kind) == url and path.is_file():
                        entry[kind] = url
                        continue
                    try:
                        content = download(url)
                    except (OSError, ValueError) as e:
                        if getattr(e, "code", None) == 404:
                            continue
                        raise
                    if content[:3] == b"\xff\xd8\xff" or content[:4] == b"\x89PNG":
                        temp = path.with_suffix(".tmp")
                        temp.write_bytes(content)
                        os.replace(temp, path)
                        entry[kind] = url
                results.put((gid, entry))
    except Exception:  # internet yoksa sessizce vazgeç; sonraki açılışta yine denenir
        results.put(("", None))


# ---------- oyun bilgisi ve başarımlar ----------
INFO_AGE = 7 * 24 * 3600  # mağaza bilgisi haftada bir tazelenir
ACH_AGE = 6 * 3600  # başarımlar 6 saatte bir


def steam_id():
    """En son kullanılan Steam hesabının kimliği (başarımlar için)."""
    try:
        text = (steam_root() / "config" / "loginusers.vdf").read_text("utf-8", "ignore")
    except OSError:
        return None
    users = parse_vdf(text).get("users", {})
    recent = [sid for sid, info in users.items() if str(info.get("mostrecent", "")) == "1"]
    return (recent or list(users) or [None])[0]


def xml_text(chunk):
    chunk = chunk.strip()
    if chunk.startswith("<![CDATA[") and chunk.endswith("]]>"):
        chunk = chunk[9:-3]
    return chunk


def fetch_steam_achievements(sid, appid):
    """Topluluk profil sayfasından başarımlar; profil herkese açık olmalı."""
    xml = download(f"https://steamcommunity.com/profiles/{sid}/stats/{appid}?xml=1") \
        .decode("utf-8", "ignore")
    if "<achievement>" not in xml:
        raise ValueError("başarım listesi alınamadı")
    items = []
    for block in re.findall(r"<achievement>(.*?)</achievement>", xml, re.S):
        api = re.search(r"<apiname>(.*?)</apiname>", block, re.S)
        name = re.search(r"<name>(.*?)</name>", block, re.S)
        if not (api and name):
            continue
        closed = re.search(r"<closed>(\d)</closed>", block)
        when = re.search(r"<unlock>(\d+)</unlock>", block)
        items.append({"id": xml_text(api.group(1)), "name": xml_text(name.group(1)),
                      "got": bool(closed and closed.group(1) == "1"),
                      "ts": int(when.group(1)) if when else 0})
    return items


def fetch_steam_info(appid):
    """Mağazadan açıklama, tür, çıkış tarihi, geliştirici ve ekran görüntüleri."""
    reply = json.loads(download(f"https://store.steampowered.com/api/appdetails"
                                f"?appids={appid}&l=english&cc=US"))
    data = (reply.get(str(appid)) or {}).get("data") or {}
    shots = [s.get("path_thumbnail", "") for s in data.get("screenshots", [])[:8]]
    return {"desc": data.get("short_description", ""),
            "genre": ", ".join(x.get("description", "") for x in data.get("genres", [])[:4]),
            "release": data.get("release_date", {}).get("date", ""),
            "developer": ", ".join(data.get("developers", [])),
            "publisher": ", ".join(data.get("publishers", []))}, shots


def fetch_game_data(wanted, sid, results):
    """Arka planda çalışır; wanted: [(oyun kimliği, ad, Steam no|None, bilgi isteniyor, başarım isteniyor)]."""
    for gid, name, appid, need_info, need_ach in wanted:
        try:
            if need_info:
                real = appid or search_appid(name)
                if real:
                    if not appid:
                        time.sleep(0.3)
                    info, shots = fetch_steam_info(real)
                    paths = []
                    for n, url in enumerate(shots):
                        path = art_path(gid, f"shot{n}")
                        try:
                            content = download(url)
                        except (OSError, ValueError):
                            continue
                        if content[:3] == b"\xff\xd8\xff" or content[:4] == b"\x89PNG":
                            temp = path.with_suffix(".tmp")
                            temp.write_bytes(content)
                            os.replace(temp, path)
                            paths.append(str(path))
                    info["screens"] = paths
                    results.put(("info", gid, info))
            if need_ach and sid:
                real = appid or search_appid(name)
                if real:
                    results.put(("ach", gid, fetch_steam_achievements(sid, real)))
        except Exception:  # tek oyunun verisi gelmezse diğerleri etkilenmesin
            continue


# ---------- resimler ----------
def load_frames(path, width, height, radius, bg, mode="", limit=60):
    """Resmi ya da GIF'i karelere çevirir: [(görüntü, süre_ms)].
    mode: "" kırpıp doldurur, "contain" sığdırır, "hero:#renk" kenarları bulanık afiş yapar."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps, ImageSequence, ImageTk
    mask = Image.new("L", (width * 3, height * 3), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width * 3 - 1, height * 3 - 1), radius * 3, fill=255)
    mask = mask.resize((width, height))
    hero = mode.startswith("hero:")
    frames = []
    with Image.open(path) as image:
        if not getattr(image, "is_animated", False):
            image.draft("RGB", (width, height))
        for index, frame in enumerate(ImageSequence.Iterator(image)):
            if index == (1 if hero else limit):
                break
            delay = max(40, int(frame.info.get("duration") or 100))
            frame = frame.convert("RGBA")
            if mode == "contain":
                small = ImageOps.contain(frame, (width, height))
                picture = Image.new("RGBA", (width, height), (0, 0, 0, 0))
                picture.paste(small, ((width - small.width) // 2, (height - small.height) // 2))
            else:
                picture = ImageOps.fit(frame, (width, height))
            base = Image.new("RGBA", (width, height), bg)
            base.alpha_composite(picture)
            if hero:
                base = soft_edges(base, mode[5:], Image, ImageDraw, ImageFilter)
            alpha = picture.getchannel("A") if mode == "contain" else None
            if alpha:
                base = picture
            base.putalpha(ImageChops.multiply(alpha, mask) if alpha else mask)
            frames.append((ImageTk.PhotoImage(base), delay))
    return frames


def soft_edges(picture, color, Image, ImageDraw, ImageFilter):
    """Kenarları bulanıklaştırıp renge karıştırır; solu yazı için koyulaştırır."""
    width, height = picture.size
    inset = max(4, height // 7)
    center = Image.new("L", picture.size, 0)
    ImageDraw.Draw(center).rounded_rectangle((inset, inset, width - inset, height - inset), inset, fill=255)
    center = center.filter(ImageFilter.GaussianBlur(inset * 0.6))
    blurred = picture.filter(ImageFilter.GaussianBlur(max(3, height // 22)))
    result = Image.composite(picture, blurred, center)
    rim = Image.new("RGBA", picture.size, color)
    rim.putalpha(center.point(lambda v: int((255 - v) * 0.6)))
    result.alpha_composite(rim)
    fade = Image.linear_gradient("L").rotate(-90).resize(picture.size)
    dark = Image.new("RGBA", picture.size, mix(color, "#000000", 0.7))
    dark.putalpha(fade.point(lambda v: int(v * 0.85)))
    result.alpha_composite(dark)
    return result


def keep_image(path, kind):
    """Resmi doğrular ve asıl dosya silinse de kalsın diye veri klasörüne kopyalar."""
    from PIL import Image
    with Image.open(path) as image:
        image.verify()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    target = DATA_DIR / f"{kind}-{secrets.token_hex(4)}{Path(path).suffix.lower()}"
    shutil.copyfile(path, target)
    return str(target)


# ---------- arayüz ----------
def mix(a, b, t):
    """İki rengi karıştırır (t=0: a, t=1: b)."""
    pairs = zip(bytes.fromhex(a[1:]), bytes.fromhex(b[1:]))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in pairs)


def readable(color):
    """Verilen zemin üstünde okunacak yazı rengi."""
    r, g, b = bytes.fromhex(color[1:])
    return "#101014" if r * 0.3 + g * 0.6 + b * 0.1 > 140 else "#ffffff"


NAV = [("home", "\u2302", "Ana Sayfa"), ("library", "▦", "Kütüphane"), ("programs", "❖", "Programlar"), ("profile", "☺", "Profil"),
       ("discord", "◆", "Discord"), ("settings", "⚙", "Görünüm"),
       ("update", "⬆", "Güncelle")]


@lru_cache(maxsize=4096)
def alphabetical(text):
    """Türk alfabesine göre sıralama anahtarı (ç, c'den hemen sonra gelir)."""
    letters = "abcçdefgğhıijklmnoöpqrsştuüvwxyz"
    return tuple((1, letters.index(c)) if c in letters else (0 if c < "a" else 2, ord(c))
                 for c in text.casefold())


class App:
    """Tüm sayfalar tek pencerede, tek bir çizim alanına çizilir."""

    def __init__(self, root):
        self.root = root
        self.data = load_data()
        self.games = read_json(CACHE_FILE, [])  # son tarama: pencere bununla anında dolar
        self.art = read_json(ART_FILE, {})
        self.page, self.filter, self.selected = "home", "Tümü", None
        self.scroll = self.max_scroll = 0
        self.hits, self.hover, self.shown = [], None, []
        self.images, self.wanted, self.animated, self.fonts = {}, {}, [], {}
        self.entries, self.used = {}, set()
        self.render_job = self.load_job = self.anim_job = self.toast_job = None
        self.toast, self.confirm, self.draft, self.pending_update = "", None, {}, None
        self.families, self.art_thread = None, None
        self.closed = self.art_again = False
        self.scanning = self.rescan = self.dirty = False
        self.running, self.last_tick = set(), time.monotonic()
        self.timers, self.focus_field = set(), "name"
        self.sessions = {}  # launcher'ın açtığı emülatör süreçleri: oyun kimliği -> süreç
        self.discord, self.rp_start, self.poll_job = DiscordPresence(), {}, None
        self.fitted, self.latest = {}, {}  # kısaltılmış yazılar; her resmin son çizilen hali
        self.resizing, self.resize_job, self.last_size = False, None, None
        self.results, self.art_results = queue.Queue(), queue.Queue()
        self.info_results, self.data_thread = queue.Queue(), None
        self.bump, self.bump_job, self.bump_seen = {}, None, set()  # buton büyüme animasyonları
        self.scale = root.winfo_fpixels("1i") / 96
        root.geometry(f"{self.px(1180)}x{self.px(760)}")
        root.minsize(self.px(820), self.px(540))
        self.canvas = tk.Canvas(root, highlightthickness=0, borderwidth=0, takefocus=1)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self.on_configure)
        self.canvas.bind("<Motion>", self.motion)
        self.canvas.bind("<Leave>", lambda e: self.set_hover(None))
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<Button-3>", self.right_click)
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            root.bind_all(event, self.wheel)
        root.bind_all("<FocusIn>", self.on_focus)
        root.bind("<F5>", lambda e: self.scan())
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", lambda e: self.go("home"))
        root.report_callback_exception = self.report
        self.entry("search").trace_add("write", lambda *_: self.reset_scroll())
        self.entries["search"][0].bind("<Return>", lambda e: self.shown and self.go("game", self.shown[0]))
        self.theme_window()
        self.request()
        root.after(50, self.scan)
        root.after(1000, self.track)
        if not find_spec("PIL"):
            self.say("Kapak resimleri için komut satırında: pip install pillow")

    # ----- temel -----
    def px(self, value):
        return round(value * self.scale)

    def color(self, key):
        s = self.data["settings"]
        if key == "muted":
            return mix(s["text"], s["bg"], 0.42)
        if key == "hover":
            return mix(s["card"], s["text"], 0.12)
        return s[key]

    def font(self, size=13, bold=False):
        # Eksi değer: boyut piksel cinsinden.
        return (self.data["settings"]["font"], -self.px(size), "bold" if bold else "normal")

    def save(self):
        try:
            write_json(DATA_FILE, self.data)
        except OSError as e:
            self.say(f"Kaydedilemedi: {e}")

    def say(self, text):
        self.toast = text
        if self.toast_job:
            self.root.after_cancel(self.toast_job)
        self.toast_job = self.root.after(4000, self.clear_toast)
        self.request()

    def clear_toast(self):
        self.toast = ""
        self.request()

    def report(self, _kind, error, _trace):
        if self.toast != f"Hata: {error}":  # aynı hata sonsuz döngüye girmesin
            self.say(f"Hata: {error}")

    def request(self):
        """Birden çok değişikliği tek çizimde toplar."""
        if not self.render_job and not self.closed:
            if self.resizing:  # boyut değişirken saniyede en çok ~30 çizim
                self.render_job = self.root.after(33, self.render)
            else:
                self.render_job = self.root.after_idle(self.render)

    def on_configure(self, event):
        size = (event.width, event.height)
        if size == self.last_size:
            return
        self.last_size = size
        self.resizing = True  # sürüklerken yeni resim yüklenmez; boyut oturunca yüklenir
        if self.resize_job:
            self.root.after_cancel(self.resize_job)
        self.resize_job = self.root.after(160, self.end_resize)
        self.request()

    def end_resize(self):
        self.resize_job = None
        self.resizing = False
        self.request()

    def reset_scroll(self):
        self.scroll = 0
        self.request()

    def go(self, page, selected=None):
        self.page, self.selected = page, selected
        self.scroll, self.hover, self.confirm = 0, None, None
        if page == "edit":
            self.draft = dict(self.data["profile"])
            self.entry("name").set(self.draft["name"])
            self.entry("bio").set(self.draft["bio"])
        if page == "game":
            self.entry("rename").set(self.name(selected))
            hours, minutes = divmod(int(self.seconds(selected)) // 60, 60)
            self.entry("hours").set(str(hours))
            self.entry("minutes").set(str(minutes))
            mine = self.data["discord_games"].get(selected["id"], {})
            self.entry("dc_details").set(mine.get("details", ""))
            self.entry("dc_state").set(mine.get("state", ""))
            self.entry("dc_app").set(mine.get("client_id", ""))
            info = self.data["minfo"].get(selected["id"], {})
            for key in ("desc", "genre", "release", "dev", "version"):
                self.entry("info_" + key).set(info.get(key, ""))
            self.update_game_data()
        if page == "discord":
            d = self.data["discord"]
            self.entry("dc_id").set(d["client_id"])
            self.entry("dc_ddetails").set(d["details"])
            self.entry("dc_dstate").set(d["state"])
        if page == "settings":
            self.entry("title").set(self.data["settings"]["title"])
        self.canvas.focus_set()
        self.request()

    def theme_window(self):
        s = self.data["settings"]
        self.root.title(s["title"])
        self.canvas.configure(bg=s["bg"])
        for widget, _ in self.entries.values():
            self.style_entry(widget)
        try:  # Windows başlık çubuğunu temaya uydur
            dark = ctypes.c_int(readable(s["bg"]) == "#ffffff")
            handle = ctypes.windll.user32.GetParent(self.root.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(handle, 20, ctypes.byref(dark), 4)
        except (AttributeError, OSError):
            pass

    # ----- çizim araçları -----
    def box(self, x1, y1, x2, y2, fill, radius=8, outline="", width=1):
        r = min(self.px(radius), int(x2 - x1) // 2, int(y2 - y1) // 2)
        points = [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y1 + r,
                  x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2,
                  x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1]
        return self.canvas.create_polygon(points, smooth=True, fill=fill, outline=outline,
                                          width=width, tags="ui")

    def shape(self, x, y, size, fill, circle):
        if circle:
            self.canvas.create_oval(x, y, x + size, y + size, fill=fill, width=0, tags="ui")
        else:
            self.box(x, y, x + size, y + size, fill, size / self.scale / 8)

    def fit(self, text, width, font):
        """Sığmayan yazıyı üç noktayla kısaltır (sonuçlar önbelleğe alınır)."""
        key = (text, int(width), font)
        if key not in self.fitted:
            if len(self.fitted) > 5000:
                self.fitted.clear()
            measure, short = self.measure(font), text
            if measure(short) > width:
                while short and measure(short + "…") > width:
                    short = short[:-1]
                short += "…"
            self.fitted[key] = short
        return self.fitted[key]

    def measure(self, font):
        if font not in self.fonts:  # yazı tipi nesnesi bir kez oluşturulur
            self.fonts[font] = tkfont.Font(font=font)
        return self.fonts[font].measure

    def text(self, x, y, text, size=13, bold=False, color=None, anchor="nw", width=None, wrap=None):
        font = self.font(size, bold)
        if width:
            text = self.fit(text, width, font)
        extra = {"width": wrap} if wrap else {}
        return self.canvas.create_text(x, y, text=text, font=font, anchor=anchor,
                                       fill=color or self.color("text"), tags="ui", **extra)

    def rich(self, x, y, text, size=13, bold=False, color=None, width=10000, lines=1):
        """:ad: biçimindeki özel emojileri resim olarak çizer. Kullanılan yüksekliği döndürür."""
        measure = self.measure(self.font(size, bold))
        emoji, line = self.px(size * 1.35), self.px(size * 1.6)
        tokens, last = [], 0
        for found in EMOJI_CODE.finditer(text):
            path = self.data["emojis"].get(found.group(1))
            if path:
                tokens += re.findall(r"\S+\s*|\s+", text[last:found.start()])
                tokens.append((path,))
                last = found.end()
        tokens += re.findall(r"\S+\s*|\s+", text[last:])
        cx, row = 0, 0
        for token in tokens:
            picture = isinstance(token, tuple)
            w = emoji + self.px(2) if picture else measure(token)
            if cx + w > width:
                if row + 1 < lines and cx:
                    cx, row = 0, row + 1
                elif picture:
                    break
                if cx + w > width:
                    token = self.fit(token, width - cx, self.font(size, bold))
                    if row + 1 >= lines:
                        self.text(x + cx, y + row * line + line / 2, token, size, bold, color, "w")
                        break
                    w = measure(token)
            if picture:
                top = y + row * line + (line - emoji) / 2
                self.image(token[0], x + cx, top, emoji, emoji, 0, mode="contain")
            else:
                self.text(x + cx, y + row * line + line / 2, token, size, bold, color, "w")
            cx += w
        return (row + 1) * line

    def flow(self, x, y, right, buttons):
        """Düğmeleri yan yana dizer, sığmayanı alt satıra alır. Alt kenarı döndürür."""
        start = x
        for key, label, command, *style in buttons:
            w = self.measure(self.font(13, True))(label) + self.px(32)
            if x + w > right and x > start:
                x, y = start, y + self.px(46)
            self.button(key, x, y, label, command, style[0] if style else "normal", w)
            x += w + self.px(8)
        return y + self.px(38)

    def area(self, key, x1, y1, x2, y2, command, context=None):
        """Tıklanabilir alan kaydeder; fare üstündeyse True döner."""
        self.hits.append((x1, y1, x2, y2, key, command, context))
        return self.hover == key

    def button(self, key, x, y, label, command, style="normal", width=None, height=38, size=13):
        """Düğme çizer ve sağ kenarını döndürür."""
        w = width or self.measure(self.font(size, True))(label) + self.px(32)
        h = self.px(height)
        over = self.area(key, x, y, x + w, y + h, command)
        if style == "primary":
            fill = mix(self.color("accent"), "#ffffff", 0.18) if over else self.color("accent")
        elif style == "ghost":
            fill = self.color("card") if over else self.color("bg")
        else:
            fill = self.color("hover") if over else self.color("card")
        self.box(x, y, x + w, y + h, fill, 6)
        self.text(x + w / 2, y + h / 2, label, size, True,
                  readable(fill) if style == "primary" else None, "center", w - self.px(10))
        return x + w

    def choices(self, key, x, y, values, current, command, right=None):
        """Yan yana seçenek düğmeleri; sığmazsa alta geçer. Alt kenarı döndürür."""
        start = x
        for value in values:
            w = self.measure(self.font(12, True))(value) + self.px(28)
            if right and x + w > right and x > start:
                x, y = start, y + self.px(40)
            self.button(f"{key}:{value}", x, y, value, lambda v=value: command(v),
                        "primary" if value == current else "normal", w, 32, 12)
            x += w + self.px(8)
        return y + self.px(32)

    def style_entry(self, widget):
        s = self.data["settings"]
        widget.configure(bg=s["card"], fg=s["text"], insertbackground=s["text"], relief="flat",
                         font=self.font(13), highlightthickness=1, highlightbackground=s["card"],
                         highlightcolor=s["accent"])

    def entry(self, key):
        if key not in self.entries:
            value = tk.StringVar()
            widget = tk.Entry(self.canvas, textvariable=value)
            self.entries[key] = (widget, value)
            self.style_entry(widget)
            self.windows = getattr(self, "windows", {})
            self.windows[key] = self.canvas.create_window(0, 0, window=widget, anchor="nw",
                                                          state="hidden")
            if key in ("name", "bio"):  # emoji eklenecek alanı ve canlı önizlemeyi takip eder
                widget.bind("<FocusIn>", lambda e, k=key: setattr(self, "focus_field", k))
                value.trace_add("write", lambda *_: self.request())
            elif key.startswith("dc_"):  # Discord önizlemesi yazdıkça güncellensin
                value.trace_add("write", lambda *_: self.request())
        return self.entries[key][1]

    def field(self, key, x, y, width, top=0):
        """Metin kutusunu yerleştirir; üst çubuğun altına kayınca gizler."""
        self.entry(key)
        if y < top:
            return
        self.used.add(key)
        self.canvas.coords(self.windows[key], x, y)
        self.canvas.itemconfigure(self.windows[key], state="normal", width=width, height=self.px(38))

    def image(self, path, x, y, w, h, radius=8, bg=None, mode=""):
        """Hazırsa resmi çizer; değilse yükleme sırasına koyup False döner."""
        if not path or w < 2 or h < 2:
            return False
        key = (str(path), int(w), int(h), self.px(radius), bg or self.color("bg"), mode)
        face = (key[0], key[3], key[4], key[5])  # boyuttan bağımsız kimlik
        ready = key in self.images
        if ready:
            frames = self.images[key]
            if not frames:
                return False
            self.images[key] = self.images.pop(key)  # en son kullanılan sona geçer
            self.latest.pop(face, None)
            self.latest[face] = frames
            if len(self.latest) > 400:
                del self.latest[next(iter(self.latest))]
        else:
            if not self.resizing:
                self.wanted[key] = True
            frames = self.latest.get(face)  # yenisi yüklenene kadar eski resim görünür
            if not frames:
                return False
        item = self.canvas.create_image(x, y, image=frames[0][0], anchor="nw", tags="ui")
        if ready and len(frames) > 1:
            self.animated.append((item, key))
        return True

    def load_images(self):
        """Resimleri küçük parçalar halinde yükler; pencere donmaz."""
        self.load_job = None
        start = time.monotonic()
        while self.wanted and time.monotonic() - start < 0.03:
            key = next(iter(self.wanted))
            del self.wanted[key]
            while len(self.images) > 600:  # en eskileri at; hepsini silip titreme yapma
                del self.images[next(iter(self.images))]
            try:
                self.images[key] = load_frames(*key)
            except Exception:  # Pillow yok ya da dosya bozuk: yer tutucu kalır
                self.images[key] = None
        self.request()

    def animate(self, index=0):
        self.anim_job = None
        if not self.animated:
            return
        # Oyun açıkken, pencere arkadayken veya animasyon kapalıyken işlemciyi yorma.
        if not self.data["settings"]["animate"] or self.running or not self.focused() \
                or self.root.state() == "iconic":
            self.anim_job = self.root.after(1000, self.animate, index)
            return
        delay = 100
        for item, key in self.animated:
            frames = self.images.get(key)
            if frames:
                image, delay = frames[index % len(frames)]
                self.canvas.itemconfigure(item, image=image)
        self.anim_job = self.root.after(delay, self.animate, index + 1)

    # ----- yumuşak animasyonlar -----
    def grow(self, key, target):
        """0-1 arasında yumuşak geçiş değeri; fare gelince/gidince butonları büyütür."""
        cur = self.bump.get(key, 0.0)
        if abs(target - cur) < 0.02:
            self.bump.pop(key, None)
            return target
        cur += (target - cur) * 0.28
        self.bump_seen.add(key)
        self.bump[key] = cur
        self.pump()
        return cur

    def pump(self):
        if not self.bump_job and not self.closed:
            self.bump_job = self.root.after(16, self.bump_step)

    def bump_step(self):
        self.bump_job = None
        self.request()

    def play_button(self, key, x, y, label, command, w, h=46, size=14):
        """Oyna düğmesi: fare üstüne gelince yumuşakça büyür."""
        pad = self.px(10)
        over = self.area(key, x - pad, y - pad, x + w + pad, y + h + pad, command)
        t = self.grow(key, 1.0 if over else 0.0)
        gw, gh = w * 0.06 * t, h * 0.06 * t
        fill = mix(self.color("accent"), "#ffffff", 0.18) if over else self.color("accent")
        self.box(x - gw / 2, y - gh / 2, x + w + gw / 2, y + h + gh / 2, fill, 8)
        self.text(x + w / 2, y + h / 2, label, size, True, readable(fill), "center", w)

    # ----- ana çizim -----
    def render(self):
        if self.render_job:
            self.root.after_cancel(self.render_job)
            self.render_job = None
        c, s = self.canvas, self.data["settings"]
        c.delete("ui")
        self.hits, self.animated, self.used = [], [], set()
        self.bump_seen = set()
        self.wanted.clear()  # güncel yerleşimin ihtiyaçları aşağıda yeniden eklenir
        width = max(c.winfo_width(), self.px(820))
        height = max(c.winfo_height(), self.px(540))
        side = self.px(72 if s["sidebar"] == "Dar" else 230)
        left = 0 if s["sidebar"] == "Sağ" else side
        x1, x2 = left + self.px(28), left + width - side - self.px(28)
        top = self.px(132 if self.page == "library" else 68)
        view = (x1, x2, top - self.scroll, top, height)
        bottom = getattr(self, "page_" + self.page)(*view)
        self.max_scroll = max(0, int(bottom + self.scroll + self.px(30) - height))
        if self.scroll > self.max_scroll:
            self.scroll = self.max_scroll
            self.request()
        # Üst çubuk en son çizilir; kayan içerik altında kalır.
        c.create_rectangle(left, 0, left + width - side, top - 1, fill=s["bg"], width=0, tags="ui")
        self.area("block", left, 0, left + width - side, top, None)
        self.header(x1, x2)
        if self.max_scroll:
            track = height - top
            size = max(self.px(40), track * track / (track + self.max_scroll))
            pos = top + (track - size) * self.scroll / self.max_scroll
            edge = left + width - side - self.px(8)
            self.box(edge, pos, edge + self.px(4), pos + size, self.color("hover"), 2)
        self.sidebar(width - side if s["sidebar"] == "Sağ" else 0, side, height)
        if self.toast:
            w = min(self.measure(self.font(13, True))(self.toast) + self.px(44), x2 - x1)
            y = height - self.px(64)
            self.box(x2 - w, y, x2, y + self.px(44), s["accent"])
            self.text(x2 - w / 2, y + self.px(22), self.toast, 13, True, readable(s["accent"]),
                      "center", w - self.px(20))
        for key, item in self.windows.items():
            if key not in self.used:
                c.itemconfigure(item, state="hidden")
        if self.wanted and not self.load_job:
            self.load_job = self.root.after(15, self.load_images)
        if self.animated and not self.anim_job:
            self.anim_job = self.root.after(100, self.animate)
        if self.page == "discord" and not self.poll_job:  # bağlantı durumu canlı görünsün
            self.poll_job = self.root.after(1500, self.poll_discord)
        self.bump = {k: v for k, v in self.bump.items() if k in self.bump_seen}
        if self.bump and not self.bump_job:  # animasyon bitene kadar yumuşakça çiz
            self.bump_job = self.root.after(16, self.bump_step)

    def header(self, x1, x2):
        y = self.px(16)
        if self.page != "library":
            titles = {"home": "Ana Sayfa", "game": "Ayrıntılar", "programs": "Programlar",
                      "add": "Oyun ekle", "profile": "Profil", "edit": "Profili düzenle",
                      "discord": "Discord", "settings": "Görünüm", "update": "Güncelleme"}
            x = x1
            if self.page in ("game", "edit", "add"):
                back = "profile" if self.page == "edit" else "library"
                if self.page == "game" and self.is_program(self.selected):
                    back = "programs"
                x = self.button("back", x1, y, "←  Geri", lambda: self.go(back), "ghost") + self.px(12)
            self.text(x, y + self.px(19), titles[self.page], 22, True, anchor="w")
            return
        w = self.measure(self.font(13, True))("+ Oyun ekle") + self.px(32)
        refresh = self.measure(self.font(13, True))("Yenile") + self.px(32)
        self.button("add", x2 - w, y, "+ Oyun ekle", lambda: self.go("add"), "primary", w)
        self.button("refresh", x2 - w - refresh - self.px(10), y, "Yenile", self.scan, width=refresh)
        search = min(self.px(340), x2 - x1 - w - refresh - self.px(60))
        self.box(x1, y, x1 + search + self.px(40), y + self.px(38), self.color("card"), 19)
        cx, cy, muted = x1 + self.px(16), y + self.px(17), self.color("muted")  # büyüteç
        self.canvas.create_oval(cx - self.px(5), cy - self.px(5), cx + self.px(5), cy + self.px(5),
                                outline=muted, width=self.px(2), tags="ui")
        self.canvas.create_line(cx + self.px(4), cy + self.px(4), cx + self.px(9), cy + self.px(9),
                                fill=muted, width=self.px(2), tags="ui")
        self.field("search", x1 + self.px(32), y, search - self.px(8))
        x = x1
        for name, count in self.filters():
            label = f"{name}  {count}"
            w = self.measure(self.font(12, True))(label) + self.px(26)
            if x + w > x2:
                break
            self.button("filter:" + name, x, self.px(76), label, lambda n=name: self.set_filter(n),
                        "primary" if name == self.filter else "ghost", w, 32, 12)
            x += w + self.px(6)

    def sidebar(self, x, width, height):
        s, p = self.data["settings"], self.data["profile"]
        narrow = s["sidebar"] == "Dar"
        self.canvas.create_rectangle(x, 0, x + width, height, fill=s["panel"], width=0, tags="ui")
        if narrow:
            self.text(x + width / 2, self.px(36), s["title"][:1].upper(), 24, True, s["accent"], "center")
        else:
            self.text(x + self.px(22), self.px(36), s["title"], 22, True, anchor="w",
                      width=width - self.px(30))
        current = {"game": "library", "add": "library", "edit": "profile"}.get(self.page, self.page)
        if self.page == "game" and self.is_program(self.selected):
            current = "programs"
        y = self.px(82)
        for page, icon, label in NAV:
            a, b = x + self.px(12), x + width - self.px(12)
            over = self.area("nav:" + page, a, y, b, y + self.px(44), lambda v=page: self.go(v))
            active = page == current
            if active or over:
                self.box(a, y, b, y + self.px(44), s["card"], 8)
            color = s["text"] if active or over else self.color("muted")
            if active:
                self.box(a, y + self.px(11), a + self.px(4), y + self.px(33), s["accent"], 2)
            self.text(a + self.px(24), y + self.px(22), icon, 17, False, color, "center")
            if not narrow:
                self.text(a + self.px(46), y + self.px(22), label, 14, active, color, "w")
            y += self.px(50)
        y = height - self.px(76)
        if self.area("me", x, y - self.px(8), x + width, height, lambda: self.go("profile")):
            self.canvas.create_rectangle(x, y - self.px(8), x + width, height, fill=s["card"],
                                         width=0, tags="ui")
        bg = s["card"] if self.hover == "me" else s["panel"]
        size = self.px(44)
        left = x + (width - size) / 2 if narrow else x + self.px(16)
        self.avatar(p, left, y + self.px(6), size, bg)
        if not narrow:
            tx = left + size + self.px(12)
            self.rich(tx, y + self.px(6), p["name"], 14, True, p["name_color"] or None,
                      x + width - tx - self.px(8))
            self.text(tx, y + self.px(31), duration(self.total_time()), 12, color=self.color("muted"))

    def avatar(self, p, x, y, size, bg):
        radius = size / self.scale / (2 if p["shape"] == "Daire" else 8)
        if not self.image(p["avatar"], x, y, size, size, radius, bg):
            self.shape(x, y, size, self.color("hover"), p["shape"] == "Daire")
            initial = EMOJI_CODE.sub("", p["name"]).strip()[:1].upper() or "☺"
            self.text(x + size / 2, y + size / 2, initial, int(size / self.scale * 0.42),
                      True, anchor="center")

    # ----- oyun yardımcıları -----
    def name(self, g):
        return self.data["names"].get(g["id"], g["name"])

    def is_program(self, g):
        chosen = self.data["kind"].get(g["id"])
        if chosen:
            return chosen == "program"
        source, key = g["id"].split(":", 1)
        if source == "Steam" and key in PROGRAM_APPIDS:
            return True
        if source == "Diğer" and not g.get("emulator") and g["target"].lower().endswith(".exe") \
                and emulator_preset(g["target"]):
            return True  # elle eklenen emülatörün kendisi bir programdır
        return simple_name(g["name"]) in PROGRAM_NAMES

    def playable(self):
        return [g for g in self.games if not self.is_program(g)]

    def matches(self, g, name):
        hidden = g["id"] in self.data["hidden"]
        if name == "Gizlenenler":
            return hidden
        if hidden or self.is_program(g):
            return False
        if name == "Favoriler":
            return g["id"] in self.data["favorites"]
        return name == "Tümü" or g["source"] == name

    def filters(self):
        names = ["Tümü", "Favoriler"] + sorted({g["source"] for g in self.playable()})
        if self.data["hidden"]:
            names.append("Gizlenenler")
        if self.filter not in names:
            self.filter = "Tümü"
        return [(n, sum(self.matches(g, n) for g in self.games)) for n in names]

    def set_filter(self, name):
        self.filter = name
        self.reset_scroll()

    def cover(self, g, kind="cover"):
        """Öncelik: kendi seçtiğin resim, güncel Steam resmi, bilgisayardaki Steam kapağı."""
        custom = self.data["covers"].get(g["id"])
        if custom:
            return custom
        for name in (kind, "cover"):
            path = art_path(g["id"], name)
            if self.data["settings"]["steam_art"] and path.is_file():
                return str(path)
        return g["cover"]

    def played(self, g):
        if self.is_program(g):
            return "Program"
        seconds = self.seconds(g)
        text = duration(seconds) if seconds >= 60 else "Henüz süre yok"
        return "● Oynanıyor · " + text if g["id"] in self.running else text

    def placeholder(self, g, x, y, w, h, radius=10):
        color = mix(self.color("card"), self.color("accent"), (sum(map(ord, g["id"])) % 6) / 14)
        self.box(x, y, x + w, y + h, color, radius)
        self.text(x + w / 2, y + h / 2, self.name(g)[:1].upper(), int(min(w, h) / self.scale * 0.3),
                  True, anchor="center")

    def picture(self, g, x, y, w, h, radius=10):
        if not self.image(self.cover(g), x, y, w, h, radius):
            self.placeholder(g, x, y, w, h, radius)

    # ----- ana sayfa -----
    def page_home(self, x1, x2, y, top, height):
        s, p = self.data["settings"], self.data["profile"]
        w = int(x2 - x1)
        y += self.px(12)
        t = time.localtime()
        greet = "Günaydın" if t.tm_hour < 12 else ("İyi günler" if t.tm_hour < 18 else "İyi akşamlar")
        self.text(x1, y, f"{greet}, {p['name']}", 24, True, width=w - self.px(280))
        self.text(x2, y + self.px(16), f"{t.tm_mday} {MONTHS[t.tm_mon - 1]} {t.tm_year} · "
                  f"{WEEKDAYS[t.tm_wday]}", 12, color=self.color("muted"), anchor="ne")
        y += self.px(58)
        daily = self.data["daily"].get(day_key(), {})
        stats = self.stats()
        got, total = self.ach_count()
        tiles = [(str(stats["games"]), "Oyun"), (duration(self.total_time()), "Toplam süre"),
                 (duration(daily.get("total", 0)), "Bugün"), (f"{self.streak()} gün", "Seri"),
                 (f"{got}/{total}" if total else "—", "Başarım")]
        tw = (w - self.px(12) * (len(tiles) - 1)) / len(tiles)
        for n, (value, label) in enumerate(tiles):
            x = x1 + n * (tw + self.px(12))
            self.box(x, y, x + tw, y + self.px(76), s["panel"], 10)
            self.text(x + self.px(16), y + self.px(14), value, 21, True, width=tw - self.px(24))
            self.text(x + self.px(16), y + self.px(48), label, 12, color=self.color("muted"))
        y += self.px(104)
        totals = [self.data["daily"].get(day_key(d), {}).get("total", 0) for d in range(13, -1, -1)]
        self.text(x1, y, "Son 14 gün", 16, True)
        y = self.bars_chart(x1, x2, y + self.px(30), totals) + self.px(28)
        y = self.calendar(x1, x2, y) + self.px(28)
        y = self.top_games(x1, x2, y) + self.px(24)
        y = self.continue_row(x1, x2, y) + self.px(24)
        return self.recent_ach(x1, x2, y)

    def compact(self, seconds):
        if seconds >= 3600:
            text = f"{seconds / 3600:.1f}".rstrip("0").rstrip(".").replace(".", ",")
            return text + " sa"
        return f"{seconds // 60} dk"

    def bars_chart(self, x1, x2, y, totals, label_every=1):
        """Günlük oynama sütun grafiği; alt kenarını döndürür."""
        h = self.px(110)
        gap = self.px(5)
        bw = (x2 - x1 - gap * (len(totals) - 1)) / len(totals)
        base = y + h
        peak = max(totals) or 1
        self.box(x1, base, x2, base + self.px(1), self.color("hover"), 0)
        for n, total in enumerate(totals):
            bx = x1 + n * (bw + gap)
            if total:
                bh = max(self.px(3), h * total / peak)
                self.box(bx, base - bh, bx + bw, base, self.data["settings"]["accent"], 4)
                self.text(bx + bw / 2, base - bh - self.px(9), self.compact(total), 9,
                          color=self.color("muted"), anchor="center")
            if len(totals) <= 14 or n % label_every == 0:
                ts = time.localtime(time.time() - (len(totals) - 1 - n) * 86400)
                self.text(bx + bw / 2, base + self.px(12), WEEKDAYS[ts.tm_wday], 9,
                          color=self.color("muted"), anchor="center")
        return base + self.px(26)

    def calendar(self, x1, x2, y):
        """Son 5 haftanın günlük oynama ısı haritası."""
        self.text(x1, y, "Oynama takvimi", 16, True)
        self.text(x2, y + self.px(3), "Koyu renk = çok oynanan gün", 11, color=self.color("muted"),
                  anchor="ne")
        y += self.px(32)
        cell = min(self.px(34), (x2 - x1 - self.px(6) * 6) / 7)
        gap = self.px(6)
        peak = max((v.get("total", 0) for v in self.data["daily"].values()), default=0) or 1
        first = time.localtime(time.time() - 34 * 86400)
        offset = 34 + first.tm_wday  # ızgarayı Pazartesi'ye hizala
        for col, name in enumerate(WEEKDAYS):
            self.text(x1 + col * (cell + gap) + cell / 2, y + self.px(6), name, 9,
                      color=self.color("muted"), anchor="center")
        y += self.px(20)
        for d in range(offset, -1, -1):
            ts = time.localtime(time.time() - d * 86400)
            index = offset - d
            x = x1 + ts.tm_wday * (cell + gap)
            cy = y + (index // 7) * (cell + gap)
            total = self.data["daily"].get(time.strftime("%Y-%m-%d", ts), {}).get("total", 0)
            fill = mix(self.data["settings"]["bg"], self.data["settings"]["accent"],
                       0.12 + 0.78 * (total / peak)) if total else self.color("hover")
            self.box(x, cy, x + cell, cy + cell, fill, 6)
            color = readable(fill) if total > peak * 0.4 else self.color("muted")
            self.text(x + cell / 2, cy + cell / 2, str(ts.tm_mday), 9, False, color, "center")
        rows = offset // 7 + 1
        return y + rows * (cell + gap) + self.px(12)

    def top_games(self, x1, x2, y):
        self.text(x1, y, "En çok oynananlar", 16, True)
        y += self.px(30)
        games = sorted(self.playable(), key=self.seconds, reverse=True)[:6]
        if not games:
            self.text(x1, y, "Henüz oyun yok.", 12, color=self.color("muted"))
            return y + self.px(26)
        peak = max(self.seconds(g) for g in games) or 1
        s = self.data["settings"]
        label_w = min(self.px(190), (x2 - x1) * 0.3)
        for g in games:
            secs = self.seconds(g)
            self.area(f"top:{g['id']}", x1, y, x2, y + self.px(38), lambda g=g: self.go("game", g), g)
            self.text(x1 + self.px(4), y + self.px(19), self.name(g), 12, True, anchor="w",
                      width=label_w - self.px(10))
            barx1, barx2 = x1 + label_w + self.px(12), x2 - self.px(96)
            self.box(barx1, y + self.px(9), barx2, y + self.px(29), self.color("hover"), 5)
            if secs:
                fill = mix(self.color("hover"), s["accent"], 0.25 + 0.6 * secs / peak)
                self.box(barx1, y + self.px(9),
                         barx1 + max(self.px(10), (barx2 - barx1) * secs / peak), y + self.px(29),
                         fill, 5)
            self.text(x2 - self.px(8), y + self.px(19), duration(secs), 12,
                      color=self.color("muted"), anchor="e")
            y += self.px(44)
        return y + self.px(6)

    def continue_row(self, x1, x2, y):
        games = sorted((g for g in self.playable() if self.last_played(g)),
                       key=self.last_played, reverse=True)[:5]
        if not games:
            return y
        self.text(x1, y, "Devam et", 16, True)
        y += self.px(30)
        ch = self.px(150)
        cw = ch * 2 // 3
        gap = self.px(12)
        for g in games:
            self.area(f"cont:{g['id']}", x1, y, x1 + cw, y + ch, lambda g=g: self.go("game", g), g)
            self.picture(g, x1, y, cw, ch, 10)
            x1 += cw + gap
        return y + ch + self.px(10)

    def recent_ach(self, x1, x2, y):
        rows = []
        for g in self.playable():
            for a in self.data["ach"].get(g["id"], {}).get("items", []):
                if a.get("got"):
                    rows.append((a.get("ts", 0), g, a))
            for a in self.data["ach_custom"].get(g["id"], []):
                if a.get("got") and a.get("ts"):
                    rows.append((a["ts"], g, a))
        if not rows:
            return y
        self.text(x1, y, "Son başarımlar", 16, True)
        y += self.px(30)
        for ts, g, a in sorted(rows, key=lambda r: -r[0])[:6]:
            self.area(f"rach:{g['id']}:{a['id']}", x1, y, x2, y + self.px(34),
                      lambda g=g: self.go("game", g), g)
            self.text(x1 + self.px(4), y + self.px(17), "🏆", 13, anchor="w")
            self.text(x1 + self.px(32), y + self.px(17), self.name(g), 12, True, anchor="w",
                      width=(x2 - x1) * 0.32)
            self.text(x1 + self.px(32) + (x2 - x1) * 0.34, y + self.px(17), a["name"], 12,
                      color=self.color("muted"), anchor="w", width=(x2 - x1) * 0.44)
            self.text(x2 - self.px(4), y + self.px(17), date_text(ts), 11,
                      color=self.color("muted"), anchor="e")
            y += self.px(38)
        return y + self.px(10)

    def streak(self):
        days = self.data["daily"]
        n, d = 0, 0 if days.get(day_key(), {}).get("total", 0) >= 60 else 1
        while days.get(day_key(d), {}).get("total", 0) >= 60:
            n, d = n + 1, d + 1
        return n

    def ach_count(self):
        got = total = 0
        for gid in set(list(self.data["ach"]) + list(self.data["ach_custom"])):
            items = self.data["ach"].get(gid, {}).get("items", [])
            got += sum(1 for a in items if a.get("got"))
            total += len(items)
            custom = self.data["ach_custom"].get(gid, [])
            got += sum(1 for a in custom if a.get("got"))
            total += len(custom)
        return got, total

    # ----- kütüphane sayfası -----
    def page_library(self, x1, x2, y, top, height):
        s = self.data["settings"]
        query = self.entry("search").get().casefold()
        self.shown = self.sort_games([g for g in self.games if self.matches(g, self.filter)
                                      and query in self.name(g).casefold()])
        y += self.px(8)
        if s["show_hero"] and not query and self.filter == "Tümü" and self.shown:
            y = self.hero(self.featured(), x1, x2, y, top) + self.px(24)
        self.text(x1, y + self.px(16), "Sırala", 12, True, self.color("muted"), "w")
        y = self.choices("sort", x1 + self.px(56), y, SORTS, s["sort"],
                         lambda v: self.apply_sort(v), x2) + self.px(18)
        if not self.shown:
            message = "Oyunlar taranıyor…" if self.scanning else "Oyun bulunamadı."
            self.text((x1 + x2) / 2, y + self.px(80), message, 16, anchor="center")
            return y + self.px(120)
        return self.grid(self.shown, x1, x2, y, top, height)

    def grid(self, games, x1, x2, y, top, height):
        s = self.data["settings"]
        favorites = set(self.data["favorites"])
        gap = self.px(s["gap"])
        as_list = s["view"] == "Liste"
        if as_list:
            columns, w, h = 1, x2 - x1, self.px(s["card_width"] * 0.45)
            art_h = h
            gap = min(gap, self.px(10))
        else:
            columns = max(1, int((x2 - x1 + gap) // (self.px(s["card_width"]) + gap)))
            w = int((x2 - x1 - gap * (columns - 1)) // columns)  # satırı tam doldur
            art_h = w * 3 // 2
            lines = 24 * s["show_names"] + 19 * s["show_source"] + 19 * s["show_playtime"]
            h = art_h + self.px(lines + 6)
        for i, g in enumerate(games):
            x = x1 + (i % columns) * (w + gap)
            cy = y + (i // columns) * (h + gap)
            if cy + h >= top and cy <= height:  # yalnızca görünen kartlar çizilir
                (self.row if as_list else self.card)(g, x, cy, w, h, art_h, favorites)
        return y + ((len(games) - 1) // columns + 1) * (h + gap)

    def apply_sort(self, value):
        self.data["settings"]["sort"] = value
        self.save()
        self.request()

    def last_played(self, g):
        return max(self.data["last_played"].get(g["id"], 0), g.get("last", 0))

    def sort_games(self, games):
        mode = self.data["settings"]["sort"]
        games = sorted(games, key=lambda g: alphabetical(self.name(g)))
        if mode == "Z-A":
            games.reverse()
        elif mode == "Son oynanan":
            games.sort(key=self.last_played, reverse=True)
        elif mode == "En çok oynanan":
            games.sort(key=self.seconds, reverse=True)
        elif mode == "En az oynanan":
            games.sort(key=self.seconds)
        elif mode == "Platform":
            games.sort(key=lambda g: g["source"].casefold())
        else:  # A-Z görünümünde favoriler başta
            games.sort(key=lambda g: g["id"] not in self.data["favorites"])
        return games

    def featured(self):
        visible = [g for g in self.playable() if g["id"] not in self.data["hidden"]] or self.shown
        for g in visible:
            if g["id"] in self.running:
                return g
        recent = max(visible, key=self.last_played)
        if self.last_played(recent):
            return recent
        return next((g for g in visible if g["id"] == self.data.get("last")),
                    max(visible, key=self.seconds))

    def hero_style(self, g):
        """Devam afişinin resmi ve rengi: kullanıcının seçimi, yoksa Steam afişi."""
        chosen = self.data["hero"].get(g["id"], {})
        color = chosen.get("color") or mix(self.color("panel"), self.color("accent"), 0.16)
        image = chosen.get("image", "")
        if image == "none":
            return "", color
        if not image:
            art = art_path(g["id"], "hero")
            online = self.data["settings"]["steam_art"] and art.is_file()
            image = str(art) if online else g.get("hero", "")
        return image, color

    def backdrop(self, g, x1, y, w, h):
        """Afiş zeminini çizer; resim hazırsa True döner."""
        path, color = self.hero_style(g)
        if self.image(path, x1, y, w, h, 14, mode="hero:" + color):
            return True
        self.box(x1, y, x1 + w, y + h, color, 14)
        return False

    def hero(self, g, x1, x2, y, top):
        w, h = int(x2 - x1), self.px(270)
        if y + h < top:
            return y + h
        self.area("hero", x1, y, x2, y + h, lambda: self.go("game", g), g)
        wide = self.backdrop(g, x1, y, w, h)
        if not wide:
            cw = self.px(150)
            self.picture(g, x2 - cw - self.px(28), y + self.px(22), cw, h - self.px(44))
        white = "#ffffff" if wide else readable(self.hero_style(g)[1])
        tx = x1 + self.px(32)
        label = "ŞU AN OYNANIYOR" if g["id"] in self.running else "KALDIĞIN YERDEN DEVAM ET"
        self.text(tx, y + self.px(92), label, 11, True, white)
        self.text(tx, y + self.px(112), self.name(g), 34, True, white, width=w - self.px(260))
        self.text(tx, y + self.px(162), f"{g['source']}  •  {self.played(g)}", 13, color=white)
        self.play_button("hero:play", tx, y + self.px(196), "▶  OYNA", lambda: self.launch(g),
                         self.px(150), 46, 14)
        self.button("hero:info", tx + self.px(162), y + self.px(196), "Ayrıntılar",
                    lambda: self.go("game", g), height=46)
        return y + h

    def card(self, g, x, y, w, h, art_h, favorites):
        s, key = self.data["settings"], "card:" + g["id"]
        over = self.hover in (key, key + ":play")
        lift = self.px(6) * self.grow(key, 1.0 if over else 0.0)  # yumuşak yükselme
        self.area(key, x, y, x + w, y + h, lambda: self.go("game", g), g)
        self.picture(g, x, y - lift, w, art_h)
        if g["id"] in favorites:
            self.box(x + self.px(8), y + self.px(8) - lift, x + self.px(36), y + self.px(36) - lift,
                     "#101014", 14)
            self.text(x + self.px(22), y + self.px(22) - lift, "★", 15, color="#ffcc4d", anchor="center")
        if over:
            self.box(x, y - lift, x + w, y + art_h - lift, "", 10, s["accent"], 2)
            by = y + art_h - self.px(50) - lift
            self.area(key + ":play", x + self.px(10), by, x + w - self.px(10), by + self.px(40),
                      lambda: self.launch(g), g)
            self.box(x + self.px(10), by, x + w - self.px(10), by + self.px(40), s["accent"], 6)
            action = "▶  AÇ" if self.is_program(g) else "▶  OYNA"
            self.text(x + w / 2, by + self.px(20), action, 13, True, readable(s["accent"]), "center")
        ty = y + art_h + self.px(8)
        if s["show_names"]:
            self.text(x, ty, self.name(g), 14, True, width=w)
            ty += self.px(23)
        if s["show_source"]:
            self.text(x, ty, g["source"], 12, color=self.color("muted"), width=w)
            ty += self.px(19)
        if s["show_playtime"]:
            self.text(x, ty, self.played(g), 12, color=s["accent"], width=w)

    def row(self, g, x, y, w, h, art_h, favorites):
        s, key = self.data["settings"], "card:" + g["id"]
        over = self.hover in (key, key + ":play")
        self.area(key, x, y, x + w, y + h, lambda: self.go("game", g), g)
        bg = s["card"] if over else s["panel"]
        self.box(x, y, x + w, y + h, bg, 10)
        pad = self.px(6)
        art_w = int((h - 2 * pad) * 2 / 3)
        if not self.image(self.cover(g), x + pad, y + pad, art_w, h - 2 * pad, 6, bg):
            self.placeholder(g, x + pad, y + pad, art_w, h - 2 * pad, 6)
        tx = x + art_w + self.px(22)
        parts = [(("★ " if g["id"] in favorites else "") + self.name(g), 14, True, None, "show_names"),
                 (g["source"], 12, False, self.color("muted"), "show_source"),
                 (self.played(g), 12, False, s["accent"], "show_playtime")]
        visible = [p for p in parts if s[p[4]]]
        for n, (text, size, bold, color, _) in enumerate(visible):
            offset = (n - (len(visible) - 1) / 2) * self.px(20)
            self.text(tx, y + h / 2 + offset, text, size, bold, color, "w", w - art_w - self.px(160))
        action = "▶ Aç" if self.is_program(g) else "▶ Oyna"
        self.button(key + ":play", x + w - self.px(110), y + h / 2 - self.px(17), action,
                    lambda: self.launch(g), "primary" if over else "normal", self.px(96), 34)

    # ----- programlar -----
    def page_programs(self, x1, x2, y, top, height):
        y += self.px(12)
        self.button("addprogram", x1, y, "+ Program ekle", lambda: self.add_files("program"), "primary")
        y += self.px(58)
        programs = sorted((g for g in self.games if self.is_program(g)
                           and g["id"] not in self.data["hidden"]), key=lambda g: self.name(g).casefold())
        if not programs:
            self.text(x1, y, "Henüz program yok. Bir oyunun ayrıntılarından da buraya taşıyabilirsin.",
                      14, color=self.color("muted"), wrap=x2 - x1)
            return y + self.px(60)
        return self.grid(programs, x1, x2, y, top, height)

    def set_kind(self, g, kind):
        self.data["kind"][g["id"]] = kind
        if kind == "program":  # programların süresi sayılmaz
            self.running.discard(g["id"])
            self.sessions.pop(g["id"], None)
            self.timers.discard(g["id"])
        self.say("Programlar sekmesine taşındı." if kind == "program" else "Kütüphaneye taşındı.")
        self.refresh()

    # ----- oyun ekleme ve emülatörler -----
    def page_add(self, x1, x2, y, top, height):
        w = x2 - x1
        y += self.px(12)
        self.text(x1, y, "Bilgisayar oyunu veya program", 17, True)
        self.text(x1, y + self.px(28), "Her dosya türü eklenebilir (exe, kısayol, bat…). Süre yalnızca "
                  ".exe dosyalarında ölçülür.", 12, color=self.color("muted"), width=w)
        end = self.button("addgame", x1, y + self.px(54), "Oyun dosyası seç…",
                          lambda: self.add_files("game"), "primary")
        self.button("addprogram", end + self.px(8), y + self.px(54), "Program seç…",
                    lambda: self.add_files("program"))
        y += self.px(124)
        self.text(x1, y, "Emülatör oyunları", 17, True)
        self.text(x1, y + self.px(28), "Önce emülatörün .exe dosyasını bir kez ekle, sonra oyunlarını seç.",
                  12, color=self.color("muted"), width=w)
        self.button("addemu", x1, y + self.px(54), "+ Emülatör ekle (örn. eden.exe)", self.add_emulator,
                    "primary")
        y += self.px(112)
        for emulator in self.data["emulators"]:
            key = emulator["key"]
            count = sum(g.get("emulator") == key for g in self.games)
            self.box(x1, y, x2, y + self.px(200), self.color("panel"), 12)
            left = x1 + self.px(18)
            self.text(left, y + self.px(14), f"{emulator['name']}  •  {count} oyun", 16, True,
                      width=w - self.px(36))
            self.text(left, y + self.px(42), emulator["path"], 11, color=self.color("muted"),
                      width=w - self.px(36))
            a = self.button("roms:" + key, left, y + self.px(68), "Oyun dosyası ekle…",
                            lambda e=emulator: self.add_roms(e), "primary")
            preset = emulator_preset(emulator["path"])
            if preset:
                a = self.button("folder:" + key, a + self.px(8), y + self.px(68), "Klasör tara…",
                                lambda e=emulator: self.add_folder(e))
            sure = self.confirm == "delemu:" + key
            self.button("delemu:" + key, a + self.px(8), y + self.px(68),
                        "Emin misin? Oyunları da gider" if sure else "Kaldır",
                        lambda k=key: self.ask("delemu:" + k, lambda: self.remove_emulator(k)), "ghost")
            self.text(left, y + self.px(118), "Başlatma komutu ({rom} = oyun dosyası)", 11,
                      color=self.color("muted"))
            if "args:" + key not in self.entries:
                self.entry("args:" + key).set(emulator["args"])
            field = min(self.px(360), w - self.px(150))
            self.field("args:" + key, left, y + self.px(140), field, top)
            self.button("save:" + key, left + field + self.px(8), y + self.px(140), "Kaydet",
                        lambda e=emulator: self.save_args(e))
            y += self.px(214)
        return y

    def add_files(self, kind):
        paths = filedialog.askopenfilenames(title="Dosya seç", filetypes=[("Tüm dosyalar", "*.*")])
        added = self.add_items([{"path": p} for p in paths], kind)
        if added:
            self.say(f"{added} öğe eklendi.")

    def add_items(self, items, kind):
        known = {(m["path"], m.get("emulator")) for m in self.data["manual"]}
        added = 0
        for item in items:
            path = str(Path(item["path"]))
            if (path, item.get("emulator")) in known:
                continue
            known.add((path, item.get("emulator")))
            item.update(key=secrets.token_hex(6), name=clean_name(Path(path).stem), path=path)
            self.data["manual"].append(item)
            new = manual_game(item, self.data["emulators"])
            self.data["kind"][new["id"]] = kind
            self.games.append(new)
            added += 1
        if added:
            self.refresh()
            self.scan()
        return added

    def add_emulator(self):
        path = filedialog.askopenfilename(title="Emülatörün programını seç",
                                          filetypes=[("Program", "*.exe"), ("Tüm dosyalar", "*.*")])
        if not path:
            return
        path = str(Path(path))
        if any(e["path"] == path for e in self.data["emulators"]):
            return self.say("Bu emülatör zaten ekli.")
        preset = emulator_preset(path)
        name, args = preset[:2] if preset else (Path(path).stem, '"{rom}"')
        self.data["emulators"].append({"key": secrets.token_hex(4), "name": name, "path": path,
                                       "args": args})
        self.say(f"{name} eklendi. Şimdi oyun dosyalarını seçebilirsin.")
        self.refresh()

    def add_roms(self, emulator):
        preset = emulator_preset(emulator["path"])
        types = [("Tüm dosyalar", "*.*")]
        if preset:
            types.insert(0, ("Oyun dosyaları", " ".join("*." + e for e in preset[2])))
        paths = filedialog.askopenfilenames(title=f"{emulator['name']} oyunları", filetypes=types)
        added = self.add_items([{"path": p, "emulator": emulator["key"]} for p in paths], "game")
        if added:
            self.say(f"{added} oyun eklendi.")

    def add_folder(self, emulator):
        folder = filedialog.askdirectory(title="Oyun klasörünü seç")
        if not folder:
            return
        paths = find_roms(folder, emulator_preset(emulator["path"])[2])
        added = self.add_items([{"path": p, "emulator": emulator["key"]} for p in paths], "game")
        self.say(f"{added} yeni oyun eklendi." if added else "Yeni oyun dosyası bulunamadı.")

    def save_args(self, emulator):
        text = self.entry("args:" + emulator["key"]).get().strip() or '"{rom}"'
        try:
            shlex.split(text)
        except ValueError:
            return self.say("Komutta kapanmamış tırnak var.")
        emulator["args"] = text
        self.say("Komut kaydedildi.")
        self.refresh()

    def remove_emulator(self, key):
        gone = {f"Diğer:{m['key']}" for m in self.data["manual"] if m.get("emulator") == key}
        self.data["manual"] = [m for m in self.data["manual"] if m.get("emulator") != key]
        self.data["emulators"] = [e for e in self.data["emulators"] if e["key"] != key]
        self.games = [g for g in self.games if g["id"] not in gone]
        self.refresh()
        self.scan()

    def start_emulator(self, g):
        emulator = next((e for e in self.data["emulators"] if e["key"] == g["emulator"]), None)
        if not emulator or not Path(emulator["path"]).is_file():
            self.say("Emülatör bulunamadı. Oyun ekle sayfasından kontrol et.")
            return False
        if not Path(g["target"]).is_file():
            self.say("Oyun dosyası bulunamadı.")
            return False
        args = shlex.split(emulator["args"])
        if not any("{rom}" in a for a in args):
            args.append("{rom}")
        command = [emulator["path"]] + [a.replace("{rom}", g["target"]) for a in args]
        try:
            self.sessions[g["id"]] = subprocess.Popen(command, cwd=str(Path(emulator["path"]).parent))
        except OSError as e:
            self.say(f"Emülatör açılamadı: {e}")
            return False
        return True

    # ----- oyun sayfası -----
    def page_game(self, x1, x2, y, top, height):
        g = self.selected
        gid = g["id"]
        program = self.is_program(g)
        cw, ch = self.px(220), self.px(330)
        y += self.px(8)
        self.picture(g, x1, y, cw, ch, 14)
        x = x1 + cw + self.px(28)
        self.text(x, y, self.name(g), 30, True, width=x2 - x)
        self.text(x, y + self.px(46), f"{g['source']}  •  {self.played(g)}", 14,
                  color=self.color("muted"), width=x2 - x)
        self.play_button("play", x, y + self.px(78), "▶  AÇ" if program else "▶  OYNA",
                         lambda: self.launch(g), self.px(200), 48, 15)
        favorite = gid in self.data["favorites"]
        shown = self.data["profile"]["showcase"] == gid
        buttons = [("folderopen", "Dosya konumunu aç", lambda: self.open_location(g)),
                   ("folderpick", "Konumu elle seç…", lambda: self.pick_location(g), "ghost")]
        if g.get("emulator"):
            buttons.insert(1, ("emufolder", "Emülatör klasörü", lambda: self.open_emulator_folder(g)))
        by = self.flow(x, y + self.px(142), x2, buttons)
        path = self.location(g)
        self.text(x, by + self.px(6), path or "Konum bilinmiyor", 11, color=self.color("muted"),
                  width=x2 - x)
        buttons = [("fav", "★ Favoriden çıkar" if favorite else "☆ Favorilere ekle",
                    lambda: self.toggle("favorites", gid)),
                   ("hide", "Göster" if gid in self.data["hidden"] else "Gizle",
                    lambda: self.toggle("hidden", gid))]
        if not program:
            buttons.append(("show", "Vitrinden çıkar" if shown else "Profil vitrinine koy",
                            lambda: self.update_profile(showcase="" if shown else gid)))
        buttons.append(("kind", "Kütüphaneye taşı" if program else "Programlara taşı",
                        lambda: self.set_kind(g, "game" if program else "program"), "ghost"))
        end = self.flow(x, by + self.px(32), x2, buttons)
        y = max(y + ch, end) + self.px(32)

        if not program:
            y = self.info_section(g, x1, x2, y, top)
            y = self.time_section(g, x1, x2, y, top)
            y = self.ach_section(g, x1, x2, y, top)
            y = self.hero_section(g, x1, x2, y)
            y = self.discord_section(g, x1, x2, y, top)

        self.text(x1, y, "Oyunun adı", 16, True)
        field = min(self.px(360), x2 - x1 - self.px(110))
        self.field("rename", x1, y + self.px(30), field, top)
        self.button("rename", x1 + field + self.px(8), y + self.px(30), "Kaydet", lambda: self.rename(g))
        y += self.px(100)
        self.text(x1, y, "Kapak resmi", 16, True)
        y = self.flow(x1, y + self.px(30), x2,
                      [("cover", "Kendi resmini seç…", lambda: self.pick_cover(gid)),
                       ("steam", "Güncel Steam kapağını getir", lambda: self.steam_cover_again(g))])
        y += self.px(24)
        if gid.startswith("Diğer:"):
            sure = self.confirm == "remove"
            self.button("remove", x1, y, "Emin misin? Tekrar tıkla" if sure else "Listeden kaldır",
                        lambda: self.ask("remove", lambda: self.remove(g)))
            y += self.px(46)
        return y

    def time_section(self, g, x1, x2, y, top):
        fixed = g["id"] in self.data["fixed"]
        self.text(x1, y, "Oynama süresi", 16, True)
        source = "Launcher / elle ayarlanmış" if fixed else "Otomatik (Steam kaydı veya launcher)"
        self.text(x1, y + self.px(28), f"{duration(self.seconds(g))}  •  Kaynak: {source}", 12,
                  color=self.color("muted"), width=x2 - x1)
        y += self.px(56)
        x = x1
        for key, label in (("hours", "saat"), ("minutes", "dakika")):
            self.field(key, x, y, self.px(80), top)
            self.text(x + self.px(88), y + self.px(19), label, 13, anchor="w")
            x += self.px(160)
        self.button("settime", x, y, "Süreyi kaydet", lambda: self.set_time(g), "primary")
        timing = g["id"] in self.timers
        buttons = [("timer", "■ Sayacı durdur" if timing else "● Sayacı elle başlat",
                    lambda: self.toggle_timer(g)),
                   ("own", "Yalnızca launcher saysın", lambda: self.launcher_time(g))]
        if fixed:
            buttons.append(("auto", "Otomatiğe dön", lambda: self.auto_time(g), "ghost"))
        y = self.flow(x1, y + self.px(50), x2, buttons) + self.px(28)
        totals = [self.data["daily"].get(day_key(d), {}).get("games", {}).get(g["id"], 0)
                  for d in range(29, -1, -1)]
        if any(totals):
            self.text(x1, y, "Son 30 günde bu oyun", 16, True)
            y = self.bars_chart(x1, x2, y + self.px(30), totals, label_every=7) + self.px(20)
        return y + self.px(12)

    def hero_section(self, g, x1, x2, y):
        self.text(x1, y, "“Kaldığın yerden devam et” afişi", 16, True)
        y += self.px(30)
        w, h = int(min(x2 - x1, self.px(720))), self.px(180)
        wide = self.backdrop(g, x1, y, w, h)
        color = "#ffffff" if wide else readable(self.hero_style(g)[1])
        self.text(x1 + self.px(24), y + h / 2, self.name(g), 24, True, color, "w", w - self.px(48))
        y = self.flow(x1, y + h + self.px(10), x2,
                      [("heroimage", "Afiş resmi seç…", lambda: self.pick_hero(g)),
                       ("heronone", "Yalnızca renk", lambda: self.set_hero(g, image="none")),
                       ("heroreset", "Varsayılan (Steam)", lambda: self.reset_hero(g), "ghost")])
        colors = {"Tema": "", "Lacivert": "#14213d", "Mor": "#3c1c63", "Kırmızı": "#5c1620",
                  "Yeşil": "#12482f", "Turuncu": "#6b3610", "Başka…": None}
        chosen = self.data["hero"].get(g["id"], {}).get("color", "")
        current = next((n for n, v in colors.items() if v == chosen), "Başka…")
        return self.choices("herocolor", x1, y + self.px(10), list(colors), current,
                            lambda n: self.hero_color(g, colors[n]), x2) + self.px(36)

    def set_hero(self, g, **changes):
        self.data["hero"].setdefault(g["id"], {}).update(changes)
        self.refresh()

    def reset_hero(self, g):
        self.data["hero"].pop(g["id"], None)
        self.refresh()

    def hero_color(self, g, value):
        if value is None:
            current = self.data["hero"].get(g["id"], {}).get("color") or self.color("accent")
            value = colorchooser.askcolor(current, parent=self.root)[1]
        if value is not None:
            self.set_hero(g, color=value)

    def pick_hero(self, g):
        path = filedialog.askopenfilename(title="Afiş resmi",
                                          filetypes=[("Resim", "*.jpg *.jpeg *.png *.webp *.bmp *.gif")])
        if path:
            self.set_hero(g, image=path)

    # ----- süre düzenleme -----
    def set_time(self, g):
        try:
            hours = int(self.entry("hours").get().strip() or 0)
            minutes = int(self.entry("minutes").get().strip() or 0)
            if not (0 <= hours <= 100000 and 0 <= minutes < 60):
                raise ValueError
        except ValueError:
            return self.say("Saat sayı olmalı, dakika 0–59 arasında olmalı.")
        self.credit(set(self.running))
        self.data["fixed"][g["id"]] = {"base": hours * 3600 + minutes * 60,
                                       "from": self.data["playtime"].get(g["id"], 0)}
        self.say("Süre kaydedildi. Launcher bunun üstüne saymaya devam eder.")
        self.refresh()

    def launcher_time(self, g):
        self.data["fixed"][g["id"]] = {"base": 0, "from": 0}
        self.say("Artık yalnızca launcher'ın saydığı süre gösteriliyor.")
        self.show_time(g)

    def auto_time(self, g):
        self.data["fixed"].pop(g["id"], None)
        self.show_time(g)

    def show_time(self, g):
        hours, minutes = divmod(int(self.seconds(g)) // 60, 60)
        self.entry("hours").set(str(hours))
        self.entry("minutes").set(str(minutes))
        self.refresh()

    def toggle_timer(self, g):
        """Algılanamayan oyunlar (kısayol vb.) için elle süre sayacı."""
        gid = g["id"]
        self.credit(set(self.running))
        if gid in self.timers:
            self.timers.discard(gid)
            self.running.discard(gid)
            self.say("Sayaç durdu.")
        else:
            self.timers.add(gid)
            self.running.add(gid)
            self.data["last_played"][gid] = time.time()
            self.say("Sayaç başladı. Launcher açık kaldıkça sayar.")
        self.refresh()

    # ----- oyun bilgileri, durum ve başarımlar -----
    def info_section(self, g, x1, x2, y, top):
        gid = g["id"]
        manual = self.data["minfo"].get(gid, {})
        fetched = self.data["gameinfo"].get(gid, {})
        w = int(x2 - x1)
        self.text(x1, y, "Oyun bilgileri", 16, True)
        if manual:
            self.text(x2, y + self.px(3), "Elle girilen bilgiler Steam'i geçer", 11,
                      color=self.color("muted"), anchor="ne")
        y += self.px(30)
        desc = manual.get("desc") or fetched.get("desc", "")
        if desc:
            y = self.note(x1, y, desc, w, 12) + self.px(10)
        rows = [("Tür", manual.get("genre") or fetched.get("genre", "")),
                ("Çıkış tarihi", manual.get("release") or fetched.get("release", "")),
                ("Geliştirici", manual.get("dev") or fetched.get("developer", "")),
                ("Yayıncı", fetched.get("publisher", "")),
                ("Sürüm", manual.get("version", ""))]
        shown = [r for r in rows if r[1]]
        for n, (label, value) in enumerate(shown):
            ly = y + n * self.px(26)
            self.text(x1, ly, label, 12, True, self.color("muted"))
            offset = self.measure(self.font(12, True))(label + "  ")
            self.text(x1 + offset, ly, value, 12, width=w - offset - self.px(8))
        y += self.px(26) * len(shown) + self.px(14)
        progress = self.data["progress"].get(gid, {})
        if progress.get("finished"):
            durum = f"✓ Tamamlandı · {date_text(progress['finished'])}"
            color = self.color("accent")
        elif progress.get("started"):
            durum = f"● Başlandı · {date_text(progress['started'])}"
            color = None
        else:
            durum, color = "○ Başlanmadı", self.color("muted")
        self.text(x1, y, "Durum: " + durum, 13, True, color)
        y += self.px(32)
        buttons = [("pstart", "Başladım", lambda: self.set_progress(g, "started")),
                   ("pfinish", "Bitirdim", lambda: self.set_progress(g, "finished"))]
        if progress:
            buttons.append(("p_reset", "Sıfırla", lambda: self.set_progress(g, "reset"), "ghost"))
        y = self.flow(x1, y, x2, buttons)
        shots = fetched.get("screens", [])
        if shots:
            self.text(x1, y, "Ekran görüntüleri", 13, True)
            y += self.px(24)
            sw, sh, gap = self.px(200), self.px(112), self.px(10)
            columns = max(1, int((w + gap) // (sw + gap)))
            for n, path in enumerate(shots[:8]):
                x = x1 + (n % columns) * (sw + gap)
                sy = y + (n // columns) * (sh + gap)
                if not self.image(path, x, sy, sw, sh, 8):
                    self.box(x, sy, x + sw, sy + sh, self.color("hover"), 8)
            y += ((min(len(shots), 8) - 1) // columns + 1) * (sh + gap) + self.px(16)
        self.text(x1, y, "Elle bilgi gir", 13, True)
        self.text(x1, y + self.px(20), "Boş bıraktığın alan Steam'den gelen bilgiyle doldurulur.",
                  11, color=self.color("muted"), width=w)
        y += self.px(44)
        field = min(self.px(460), w - self.px(120))
        self.field("info_desc", x1, y, field, top)
        self.text(x1 + field + self.px(12), y + self.px(19), "Açıklama", 12, anchor="w")
        y += self.px(50)
        half = (min(self.px(220), w // 2 - self.px(20)))
        self.field("info_genre", x1, y, half, top)
        self.text(x1 + half + self.px(12), y + self.px(19), "Tür", 12, anchor="w")
        self.field("info_release", x1 + half + self.px(80), y, half, top)
        self.text(x1 + 2 * half + self.px(92), y + self.px(19), "Çıkış", 12, anchor="w")
        y += self.px(50)
        self.field("info_dev", x1, y, field, top)
        self.text(x1 + field + self.px(12), y + self.px(19), "Geliştirici", 12, anchor="w")
        y += self.px(50)
        self.field("info_version", x1, y, half, top)
        self.text(x1 + half + self.px(12), y + self.px(19), "Sürüm", 12, anchor="w")
        end = self.button("infosave", x1 + 2 * half + self.px(80), y, "Kaydet",
                          lambda: self.save_info(g), "primary")
        if manual:
            self.button("inforeset", end + self.px(8), y, "Elle girilenleri temizle",
                        lambda: self.clear_info(g), "ghost")
        return y + self.px(50)

    def set_progress(self, g, action):
        gid = g["id"]
        if action == "reset":
            self.data["progress"].pop(gid, None)
        else:
            entry = self.data["progress"].setdefault(gid, {})
            if action == "started" and not entry.get("started"):
                entry["started"] = time.time()
            elif action == "finished":
                entry.setdefault("started", time.time())
                entry["finished"] = time.time()
        self.say("Durum kaydedildi.")
        self.refresh()

    def save_info(self, g):
        values = {k: self.entry("info_" + k).get().strip()[:400]
                  for k in ("desc", "genre", "release", "dev", "version")}
        values = {k: v for k, v in values.items() if v}
        if values:
            self.data["minfo"][g["id"]] = values
        else:
            self.data["minfo"].pop(g["id"], None)
        self.say("Bilgiler kaydedildi.")
        self.refresh()

    def clear_info(self, g):
        self.data["minfo"].pop(g["id"], None)
        for key in ("desc", "genre", "release", "dev", "version"):
            self.entry("info_" + key).set("")
        self.say("Elle girilen bilgiler temizlendi.")
        self.refresh()

    def ach_section(self, g, x1, x2, y, top):
        gid = g["id"]
        steam_items = self.data["ach"].get(gid, {}).get("items") or []
        custom = self.data["ach_custom"].get(gid, [])
        items = steam_items + custom
        got = sum(1 for a in items if a.get("got"))
        self.text(x1, y, "Başarımlar", 16, True)
        if items:
            self.text(x2, y + self.px(3), f"{got} / {len(items)}", 13, True,
                      self.data["settings"]["accent"], anchor="ne")
        y += self.px(30)
        end = self.button("achadd", x1, y, "+ Başarım ekle", lambda: self.add_custom_ach(g), "primary")
        if g["source"] == "Steam":
            self.button("achrefresh", end + self.px(8), y,
                        "Steam'den yenile" if steam_items else "Steam'den getir",
                        lambda: self.refresh_ach(g))
        y += self.px(46)
        if not items:
            return self.note(x1, y, "Steam profilin herkese açıksa başarımlar otomatik gelir. "
                             "Emülatör, korsan veya diğer platform oyunları için “+ Başarım ekle” ile "
                             "kendi listeni oluştur; satıra tıklayınca açılmış olur.", int(x2 - x1)) \
                + self.px(24)
        a, b = x1, x2
        self.box(a, y, b, y + self.px(8), self.color("hover"), 4)
        if got:
            self.box(a, y, a + max(self.px(6), (b - a) * got / len(items)), y + self.px(8),
                     self.data["settings"]["accent"], 4)
        y += self.px(22)
        s = self.data["settings"]
        cw, ch, gap = self.px(240), self.px(52), self.px(8)
        columns = max(1, int((x2 - x1 + gap) // (cw + gap)))
        for n, item in enumerate(items):
            x = x1 + (n % columns) * (cw + gap)
            cy = y + (n // columns) * (ch + gap)
            custom_item = n >= len(steam_items)
            earned = item.get("got")
            key = f"ach:{gid}:{n}"
            over = self.area(key, x, cy, x + cw, cy + ch,
                             (lambda it=item: self.toggle_custom_ach(g, it)) if custom_item else None)
            bg = mix(s["card"], s["accent"], 0.16) if earned else s["panel"]
            self.box(x, cy, x + cw, cy + ch, bg, 8, s["accent"] if earned else "", 1)
            self.text(x + self.px(12), cy + ch / 2, "✓" if earned else "🔒", 13, anchor="w",
                      color=None if earned else self.color("muted"))
            self.text(x + self.px(38), cy + ch / 2, item["name"], 12, earned,
                      None if earned else self.color("muted"), "w", cw - self.px(76))
            if custom_item and over:
                self.area("delach:" + item["id"], x + cw - self.px(28), cy + self.px(6),
                          x + cw - self.px(6), cy + self.px(26),
                          lambda it=item: self.ask("delach", lambda: self.delete_custom_ach(g, it)))
                self.text(x + cw - self.px(17), cy + self.px(16), "✕", 10,
                          color=self.color("muted"), anchor="center")
        return y + ((len(items) - 1) // columns + 1) * (ch + gap) + self.px(28)

    def add_custom_ach(self, g):
        name = simpledialog.askstring("Başarım ekle", "Başarımın adı:", parent=self.root)
        if not name or not name.strip():
            return
        items = self.data["ach_custom"].setdefault(g["id"], [])
        items.append({"id": secrets.token_hex(4), "name": name.strip()[:80], "got": False, "ts": 0})
        self.say("Başarım eklendi. Listeden tıklayarak açılmış yapabilirsin.")
        self.refresh()

    def toggle_custom_ach(self, g, item):
        item["got"] = not item.get("got")
        item["ts"] = time.time() if item["got"] else 0
        self.refresh()

    def delete_custom_ach(self, g, item):
        items = self.data["ach_custom"].get(g["id"], [])
        self.data["ach_custom"][g["id"]] = [a for a in items if a["id"] != item["id"]]
        self.confirm = None
        self.say("Başarım silindi.")
        self.refresh()

    def refresh_ach(self, g):
        if g["source"] != "Steam":
            return self.say("Otomatik başarım yalnızca Steam'de; diğerlerine kendi başarımlarını ekle.")
        self.data["ach"].pop(g["id"], None)
        self.save()
        self.say("Steam'den başarımlar isteniyor… (profilin herkese açık olmalı)")
        self.update_game_data()

    # ----- dosya konumu -----
    def location(self, g):
        chosen = self.data["folders"].get(g["id"])
        if chosen:
            return chosen
        if g["source"] == "GOG" or g["id"].startswith("Diğer:"):
            return g["target"]
        return g.get("exe") or g.get("folder", "")

    def open_location(self, g):
        path = self.location(g)
        if path and not os.path.exists(path):
            path = g.get("folder", "")
        if not path or not os.path.exists(path):
            return self.say("Konum bulunamadı. “Konumu elle seç” ile göster.")
        try:
            show_in_explorer(path)
        except OSError as e:
            self.say(str(e))

    def pick_location(self, g):
        path = filedialog.askopenfilename(title="Oyunun exe dosyasını seç",
                                          filetypes=[("Program", "*.exe"), ("Tüm dosyalar", "*.*")])
        if path:
            self.data["folders"][g["id"]] = str(Path(path))
            self.refresh()

    def open_emulator_folder(self, g):
        emulator = next((e for e in self.data["emulators"] if e["key"] == g["emulator"]), None)
        if not emulator:
            return self.say("Emülatör bulunamadı.")
        try:
            show_in_explorer(emulator["path"])
        except OSError as e:
            self.say(str(e))

    def ask(self, key, action):
        """İkinci tıklamada işlemi yapar."""
        if self.confirm == key:
            self.confirm = None
            action()
        else:
            self.confirm = key
        self.request()

    # ----- profil sayfası -----
    def page_profile(self, x1, x2, y, top, height):
        s, p = self.data["settings"], self.data["profile"]
        w = int(x2 - x1)
        y += self.px(8)
        if not self.image(p["banner"], x1, y, w, self.px(190), 14):
            self.box(x1, y, x2, y + self.px(190), mix(s["panel"], s["accent"], 0.22), 14)
        size = self.px(118)
        ay = y + self.px(128)
        self.shape(x1 + self.px(20), ay, size + self.px(12), s["bg"], p["shape"] == "Daire")
        self.avatar(p, x1 + self.px(26), ay + self.px(6), size, s["bg"])
        tx = x1 + size + self.px(50)
        self.rich(tx, y + self.px(198), p["name"], 28, True, p["name_color"] or None,
                  x2 - tx - self.px(120))
        badge = next((b for b in BADGES if b[0] == p["title"]), None)
        if badge:
            self.text(tx, y + self.px(240), f"{badge[1]} {badge[2]}", 13, True, s["accent"])
        self.button("edit", x2 - self.px(110), y + self.px(204), "✎ Düzenle", lambda: self.go("edit"),
                    width=self.px(110))
        y += self.px(272)
        if p["bio"]:
            y += self.rich(x1, y, p["bio"], 13, width=w, lines=5) + self.px(18)
        stats = self.stats()
        tiles = [(str(stats["games"]), "Oyun"), (duration(self.total_time()), "Toplam süre"),
                 (f"{len(self.data['badges'])}/{len(BADGES)}", "Rozet")]
        tw = (w - self.px(24)) / 3
        for n, (value, label) in enumerate(tiles):
            x = x1 + n * (tw + self.px(12))
            self.box(x, y, x + tw, y + self.px(76), s["panel"], 10)
            self.text(x + self.px(18), y + self.px(14), value, 22, True, width=tw - self.px(24))
            self.text(x + self.px(18), y + self.px(48), label, 12, color=self.color("muted"))
        y += self.px(100)
        showcase = next((g for g in self.playable() if g["id"] == p["showcase"]), None)
        ranked = sorted((g for g in self.playable() if self.seconds(g) >= 60), key=self.seconds,
                        reverse=True)[:5]
        if showcase:
            y = self.showcase(showcase, x1, x2, y) + self.px(28)
        for title, games in (("En çok oynananlar", ranked),):
            if not games:
                continue
            self.text(x1, y, title, 16, True)
            y += self.px(30)
            for g in games:
                over = self.area(f"{title}:{g['id']}", x1, y, x2, y + self.px(56),
                                 lambda g=g: self.go("game", g))
                bg = s["card"] if over else s["panel"]
                self.box(x1, y, x2, y + self.px(56), bg, 8)
                if not self.image(self.cover(g), x1 + self.px(8), y + self.px(5), self.px(31),
                                  self.px(46), 4, bg):
                    self.placeholder(g, x1 + self.px(8), y + self.px(5), self.px(31), self.px(46), 4)
                self.text(x1 + self.px(54), y + self.px(28), self.name(g), 14, True, anchor="w",
                          width=w - self.px(220))
                self.text(x2 - self.px(16), y + self.px(28), duration(self.seconds(g)), 13,
                          color=s["accent"], anchor="e")
                y += self.px(62)
            y += self.px(16)
        self.text(x1, y, "Rozetler", 16, True)
        self.text(x2, y + self.px(3), "Kazandığına tıkla: unvanın olsun", 12,
                  color=self.color("muted"), anchor="ne")
        y += self.px(32)
        columns = max(2, int(w // self.px(200)))
        bw, bh, gap = (w - self.px(10) * (columns - 1)) / columns, self.px(112), self.px(10)
        for n, (key, icon, name, text, metric, goal) in enumerate(BADGES):
            x = x1 + (n % columns) * (bw + gap)
            by = y + (n // columns) * (bh + gap)
            earned = key in self.data["badges"]
            over = self.area("badge:" + key, x, by, x + bw, by + bh, lambda k=key: self.set_title(k))
            self.box(x, by, x + bw, by + bh, s["card"] if earned or over else s["panel"], 10,
                     s["accent"] if p["title"] == key else "", 2)
            self.text(x + self.px(14), by + self.px(12), icon if earned else "🔒", 22)
            self.text(x + self.px(14), by + self.px(46), name, 13, True,
                      None if earned else self.color("muted"), width=bw - self.px(20))
            self.text(x + self.px(14), by + self.px(66), text, 11, color=self.color("muted"),
                      width=bw - self.px(20))
            done = 1 if earned else min(stats[metric] / goal, 1)
            a, b = x + self.px(14), x + bw - self.px(14)
            self.box(a, by + self.px(92), b, by + self.px(98), self.color("hover"), 3)
            if done > 0:
                self.box(a, by + self.px(92), a + max(self.px(6), (b - a) * done), by + self.px(98),
                         s["accent"], 3)
        return y + ((len(BADGES) - 1) // columns + 1) * (bh + gap)

    def showcase(self, g, x1, x2, y):
        self.text(x1, y, "Vitrin", 16, True)
        y += self.px(30)
        w, h = int(x2 - x1), self.px(320)
        self.area("showcase", x1, y, x2, y + h, lambda: self.go("game", g), g)
        wide = self.backdrop(g, x1, y, w, h)
        color = "#ffffff" if wide else readable(self.hero_style(g)[1])
        cw, ch = self.px(190), self.px(285)
        self.picture(g, x1 + self.px(18), y + self.px(18), cw, ch, 12)
        tx = x1 + cw + self.px(42)
        room = x2 - tx - self.px(16)
        self.text(tx, y + self.px(74), self.name(g), 30, True, color, width=room)
        self.text(tx, y + self.px(120), g["source"], 13, color=color)
        self.text(tx, y + self.px(152), duration(self.seconds(g)), 26, True, color, width=room)
        self.play_button("showplay", tx, y + self.px(206), "▶  OYNA", lambda: self.launch(g),
                         self.px(160), 46, 14)
        return y + h

    def set_title(self, key):
        if key in self.data["badges"]:
            self.update_profile(title="" if self.data["profile"]["title"] == key else key)

    def update_profile(self, **changes):
        self.data["profile"].update(changes)
        self.save()
        used = {self.data["profile"]["avatar"], self.data["profile"]["banner"]}
        for kind in ("avatar", "banner"):  # kullanılmayan eski kopyaları sil
            for old in DATA_DIR.glob(f"{kind}-*"):
                if str(old) not in used:
                    old.unlink(missing_ok=True)
        self.check_badges()
        self.request()

    # ----- profil düzenleme -----
    def page_edit(self, x1, x2, y, top, height):
        d = self.draft
        field = min(self.px(460), x2 - x1)
        y += self.px(12)
        for key, label in (("name", "Kullanıcı adı"), ("bio", "Hakkında")):
            self.text(x1, y, label, 13, True)
            self.field(key, x1, y + self.px(24), field, top)
            y += self.px(82)
        self.text(x1, y - self.px(8), "Önizleme", 11, True, self.color("muted"))
        y += self.px(12)
        y += self.rich(x1, y, self.entry("name").get(), 22, True, d["name_color"] or None, x2 - x1)
        y += self.rich(x1, y, self.entry("bio").get(), 13, width=x2 - x1, lines=5) + self.px(18)
        y = self.emoji_section(x1, x2, y) + self.px(26)
        for key, label, w in (("avatar", "Profil resmi (GIF olabilir)", 90),
                              ("banner", "Afiş (GIF olabilir)", 270)):
            self.text(x1, y, label, 13, True)
            y += self.px(24)
            if not self.image(d[key], x1, y, self.px(w), self.px(90), 10):
                self.box(x1, y, x1 + self.px(w), y + self.px(90), self.color("panel"), 10)
                self.text(x1 + self.px(w) / 2, y + self.px(45), "Yok", 12,
                          color=self.color("muted"), anchor="center")
            a = x1 + self.px(w + 16)
            a = self.button("pick:" + key, a, y + self.px(26), "Seç…", lambda k=key: self.pick_image(k))
            self.button("clear:" + key, a + self.px(8), y + self.px(26), "Kaldır",
                        lambda k=key: self.change_draft(k, ""), "ghost")
            y += self.px(112)
        self.text(x1, y, "Resim şekli", 13, True)
        y = self.choices("shape", x1, y + self.px(24), ["Daire", "Kare"], d["shape"],
                         lambda v: self.change_draft("shape", v)) + self.px(22)
        self.text(x1, y, "Ad rengi", 13, True)
        colors = {"Temaya uy": "", "Altın": "#ffcc4d", "Pembe": "#ff5fa2", "Yeşil": "#52e08a",
                  "Mavi": "#4cc2ff", "Mor": "#a98bff", "Başka…": None}
        current = next((n for n, v in colors.items() if v == d["name_color"]), "Başka…")
        y = self.choices("color", x1, y + self.px(24), list(colors), current,
                         lambda n: self.name_color(colors[n]), x2) + self.px(32)
        end = self.button("save", x1, y, "Kaydet", self.save_profile, "primary", self.px(160), 44)
        self.button("cancel", end + self.px(10), y, "Vazgeç", lambda: self.go("profile"), height=44)
        return y + self.px(44)

    def emoji_section(self, x1, x2, y):
        self.text(x1, y, "Özel emojiler", 13, True)
        self.text(x1, y + self.px(22), "Emojiye tıklayınca son yazdığın alana :adı: olarak eklenir. "
                  "GIF de olabilir.", 11, color=self.color("muted"), width=x2 - x1)
        self.button("addemoji", x1, y + self.px(46), "+ Emoji ekle", self.add_emoji, "primary")
        y += self.px(96)
        size, gap = self.px(84), self.px(8)
        columns = max(1, int((x2 - x1 + gap) // (size + gap)))
        for n, (name, path) in enumerate(self.data["emojis"].items()):
            x = x1 + (n % columns) * (size + gap)
            cy = y + (n // columns) * (self.px(112) + gap)
            over = self.area("emoji:" + name, x, cy, x + size, cy + self.px(80),
                             lambda v=name: self.insert_emoji(v))
            bg = self.color("hover") if over else self.color("panel")
            self.box(x, cy, x + size, cy + self.px(80), bg, 10)
            self.image(path, x + self.px(20), cy + self.px(8), self.px(44), self.px(44), 0, bg, "contain")
            self.text(x + size / 2, cy + self.px(66), name, 10, anchor="center", width=size - self.px(8))
            sure = self.confirm == "delemoji:" + name
            self.button("delemoji:" + name, x, cy + self.px(84), "Emin?" if sure else "Sil",
                        lambda v=name: self.ask("delemoji:" + v, lambda: self.delete_emoji(v)),
                        "ghost", size, 28, 11)
        count = len(self.data["emojis"])
        return y + ((count + columns - 1) // columns) * (self.px(112) + gap)

    def add_emoji(self):
        paths = filedialog.askopenfilenames(title="Emoji resmi seç",
                                            filetypes=[("Resim / GIF", "*.gif *.png *.jpg *.jpeg *.webp")])
        for path in paths:
            base = re.sub(r"\W+", "_", Path(path).stem).strip("_").lower()[:20] or "emoji"
            name, number = base, 2
            while name in self.data["emojis"]:
                name, number = f"{base}{number}", number + 1
            try:
                self.data["emojis"][name] = keep_image(path, "emoji")
            except ImportError:
                return self.say("Resimler için komut satırında: pip install pillow")
            except Exception:
                self.say("Bu resim açılamadı.")
        self.refresh()

    def insert_emoji(self, name):
        value = self.entry(self.focus_field)
        self.entries[self.focus_field][0].insert("insert", f":{name}:")
        value.set(value.get())
        self.request()

    def delete_emoji(self, name):
        path = Path(self.data["emojis"].pop(name, ""))
        if path.name.startswith("emoji-") and path.parent == DATA_DIR:
            path.unlink(missing_ok=True)
        self.refresh()

    def change_draft(self, key, value):
        self.draft[key] = value
        self.request()

    def name_color(self, value):
        if value is None:
            value = colorchooser.askcolor(self.draft["name_color"] or "#ffffff", parent=self.root)[1]
        if value is not None:
            self.change_draft("name_color", value)

    def pick_image(self, key):
        path = filedialog.askopenfilename(title="Resim seç",
                                          filetypes=[("Resim / GIF", "*.gif *.png *.jpg *.jpeg *.webp")])
        if path:
            self.change_draft(key, path)

    def save_profile(self):
        d, p = dict(self.draft), self.data["profile"]
        for key in ("avatar", "banner"):
            if d[key] and d[key] != p[key]:
                try:
                    d[key] = keep_image(d[key], key)
                except ImportError:
                    return self.say("Resimler için komut satırında: pip install pillow")
                except Exception:
                    return self.say("Bu resim açılamadı.")
        d.update(name=self.entry("name").get().strip() or "Oyuncu",
                 bio=self.entry("bio").get().strip()[:300])
        self.update_profile(**{k: d[k] for k in ("name", "bio", "avatar", "banner", "shape",
                                                 "name_color")})
        self.go("profile")

    # ----- görünüm sayfası -----
    def page_settings(self, x1, x2, y, top, height):
        s = self.data["settings"]
        y += self.px(12)

        def heading(label):
            self.text(x1, y, label, 13, True)
            return y + self.px(26)

        y = heading("Launcher adı")
        field = min(self.px(320), x2 - x1 - self.px(110))
        self.field("title", x1, y, field, top)
        self.button("title", x1 + field + self.px(8), y, "Kaydet",
                    lambda: self.apply(title=self.entry("title").get().strip() or "Oyunlik"))
        y += self.px(62)
        y = heading("Başlangıç")
        enabled = autostart_enabled()
        self.switch("autostart", x1, y, "Windows açılınca Oyunlik'i başlat", enabled,
                    lambda: self.toggle_autostart(not enabled))
        y += self.px(44)
        self.button("shortcut", x1, y, "Masaüstü kısayolu oluştur", self.make_shortcut)
        y += self.px(46)
        self.text(x1, y, "Logo için launcher.pyw'nin yanına logo.png veya logo.ico koy.", 11,
                  color=self.color("muted"), width=x2 - x1)
        y += self.px(36)
        y = heading("Hazır temalar")
        current = next((n for n, t in THEMES.items() if all(s[k] == v for k, v in t.items())), None)
        y = self.choices("theme", x1, y, list(THEMES), current,
                         lambda n: self.apply(**THEMES[n]), x2) + self.px(24)
        y = heading("Renkler (tıkla ve değiştir)")
        for n, (key, label) in enumerate((("bg", "Arka plan"), ("panel", "Panel"), ("card", "Kart"),
                                          ("text", "Yazı"), ("accent", "Vurgu"))):
            x = x1 + n * self.px(96)
            over = self.area("swatch:" + key, x, y, x + self.px(80), y + self.px(66),
                             lambda k=key: self.pick_color(k))
            self.box(x, y, x + self.px(80), y + self.px(44), s[key], 8,
                     s["accent"] if over else self.color("muted"))
            self.text(x + self.px(40), y + self.px(58), label, 11, anchor="center")
        y += self.px(92)
        y = heading("Yazı tipi")
        y = self.choices("font", x1, y, ["Segoe UI", "Bahnschrift", "Calibri", "Verdana", "Consolas"],
                         s["font"], lambda v: self.apply(font=v), x2) + self.px(10)
        a = self.button("font:prev", x1, y, "‹", lambda: self.step_font(-1), width=self.px(36), height=32)
        self.text(a + self.px(120), y + self.px(16), s["font"], 13, anchor="center", width=self.px(220))
        self.button("font:next", a + self.px(240), y, "›", lambda: self.step_font(1),
                    width=self.px(36), height=32)
        y += self.px(58)
        for key, label, values in (("view", "Kütüphane görünümü", ["Izgara", "Liste"]),
                                   ("sidebar", "Yan menü", ["Sol", "Sağ", "Dar"])):
            y = heading(label)
            y = self.choices(key, x1, y, values, s[key], lambda v, k=key: self.apply(**{k: v})) + self.px(24)
        for key, label, low, high, step in (("card_width", "Kart boyutu", 120, 300, 20),
                                            ("gap", "Kart arası boşluk", 8, 48, 4)):
            self.text(x1, y + self.px(16), label, 13, True, anchor="w")
            a = x1 + self.px(190)
            for sign, mark, bx in ((-1, "−", a), (1, "+", a + self.px(96))):
                value = min(high, max(low, s[key] + sign * step))
                self.button(f"{key}:{mark}", bx, y, mark, lambda k=key, v=value: self.apply(**{k: v}),
                            width=self.px(36), height=32)
            self.text(a + self.px(66), y + self.px(16), str(s[key]), 14, True, anchor="center")
            y += self.px(44)
        y += self.px(14)
        for key, label in (("show_hero", "Üstte büyük afiş göster"), ("show_names", "Oyun adları"),
                           ("show_source", "Platform adı"), ("show_playtime", "Oynama süresi"),
                           ("animate", "Hareketli GIF"),
                           ("steam_art", "Steam'den kapak, oyun bilgisi ve başarım indir (internet kullanır)")):
            on = s[key]
            self.switch("toggle:" + key, x1, y, label, on,
                        lambda k=key, v=on: self.apply(**{k: not v}))
            y += self.px(40)
        sure = self.confirm == "reset"
        self.button("reset", x1, y + self.px(16),
                    "Emin misin? Tekrar tıkla" if sure else "Varsayılan görünüme dön",
                    lambda: self.ask("reset", self.reset_settings))
        return y + self.px(60)

    def switch(self, key, x, y, label, on, command):
        self.area(key, x, y, x + self.px(440), y + self.px(32), command)
        self.box(x, y + self.px(4), x + self.px(46), y + self.px(28),
                 self.color("accent") if on else self.color("hover"), 12)
        knob = x + self.px(25 if on else 3)
        self.box(knob, y + self.px(7), knob + self.px(18), y + self.px(25), "#ffffff", 9)
        self.text(x + self.px(60), y + self.px(16), label, 13, anchor="w")

    def make_shortcut(self):
        try:
            has_logo = create_shortcut()
        except ImportError:
            return self.say("Logo çevirmek için komut satırında: pip install pillow")
        except (OSError, subprocess.SubprocessError) as e:
            return self.say(f"Kısayol oluşturulamadı: {e}")
        self.say("Masaüstüne kısayol eklendi." if has_logo
                 else "Kısayol eklendi. Logo bulunamadı (logo.png / logo.ico).")

    def toggle_autostart(self, enabled):
        try:
            set_autostart(enabled)
        except OSError as e:
            return self.say(str(e))
        self.say("Windows ile başlatma açıldı." if enabled else "Windows ile başlatma kapatıldı.")

    def apply(self, **changes):
        self.data["settings"].update(changes)
        self.save()
        self.images.clear()
        self.fonts.clear()
        self.fitted.clear()
        self.theme_window()
        if changes.get("steam_art"):
            self.update_art()
        self.request()

    def reset_settings(self):
        self.apply(**DEFAULTS)
        self.entry("title").set(DEFAULTS["title"])

    def pick_color(self, key):
        color = colorchooser.askcolor(self.data["settings"][key], parent=self.root)[1]
        if color:
            self.apply(**{key: color})

    def step_font(self, direction):
        if self.families is None:
            self.families = sorted({f for f in tkfont.families() if not f.startswith("@")})
        if self.families:
            current = self.data["settings"]["font"]
            index = self.families.index(current) if current in self.families else 0
            self.apply(font=self.families[(index + direction) % len(self.families)])

    # ----- güncelleme sayfası -----
    def page_update(self, x1, x2, y, top, height):
        w = min(self.px(620), x2 - x1)
        y += self.px(12)
        self.box(x1, y, x1 + w, y + self.px(170), self.color("panel"), 14)
        self.text(x1 + self.px(24), y + self.px(20), f"Yüklü sürüm {VERSION}", 22, True)
        self.text(x1 + self.px(24), y + self.px(58), "Yeni launcher.pyw dosyasını seç. Profilin, sürelerin, "
                  "rozetlerin ve ayarların korunur. Dosya bilgisayarında kod çalıştırır; yalnızca "
                  "güvendiğin kaynaktan aldığın güncellemeyi ekle.", 13, color=self.color("muted"),
                  wrap=w - self.px(48))
        y += self.px(190)
        if self.pending_update:
            path, new = self.pending_update
            older = version_number(new) <= version_number(VERSION)
            self.text(x1, y, f"Seçilen: sürüm {new}  ({Path(path).name})", 15, True, width=w)
            if older:
                self.text(x1, y + self.px(26), "Dikkat: bu dosya yüklü sürümden yeni değil.", 13,
                          color="#ffcc4d")
            end = self.button("install", x1, y + self.px(56), "Kur ve yeniden başlat",
                              lambda: self.apply_update(path), "primary", height=44)
            self.button("nope", end + self.px(10), y + self.px(56), "Vazgeç", self.cancel_update, height=44)
            return y + self.px(110)
        self.button("choose", x1, y, "Güncelleme dosyası seç…", self.pick_update, "primary", height=44)
        if PREVIOUS.is_file():
            sure = self.confirm == "back"
            self.button("rollback", x1, y + self.px(58),
                        "Emin misin? Tekrar tıkla" if sure else "Önceki sürüme dön",
                        lambda: self.ask("back", self.rollback))
        return y + self.px(100)

    def cancel_update(self):
        self.pending_update = None
        self.request()

    def pick_update(self):
        path = filedialog.askopenfilename(title="Güncelleme dosyası",
                                          filetypes=[("Oyunlik güncellemesi", "*.pyw *.py")])
        if path:
            try:
                self.pending_update = (path, read_version(path))
            except ValueError as e:
                self.say(str(e))
        self.request()

    def rollback(self):
        # Kurulum sırasında yedeğin üzerine yazılacağı için önce kopyasını alır.
        copy = BACKUP_DIR / "geri-donus.pyw"
        try:
            shutil.copyfile(PREVIOUS, copy)
        except OSError as e:
            return self.say(str(e))
        self.apply_update(copy)

    def apply_update(self, path):
        self.save()
        self.toast = "Güncelleme deneniyor…"
        self.render()
        self.root.update_idletasks()
        try:
            install_update(path)
        except (OSError, ValueError) as e:
            return self.say(str(e))
        try:
            subprocess.Popen([sys.executable, str(APP_FILE)])
        except OSError:
            return self.say("Güncellendi. Uygulamayı kapatıp yeniden aç.")
        self.closed = True
        self.root.destroy()

    # ----- Discord -----
    def poll_discord(self):
        self.poll_job = None
        if self.page == "discord":
            self.request()

    def note(self, x, y, text, width, size=12):
        """Açıklama yazısını çizer; kapladığı alanın altını döndürür."""
        lines = int(-(-self.measure(self.font(size))(text) // (width * 0.9))) or 1
        self.text(x, y, text, size, color=self.color("muted"), wrap=width)
        return y + self.px(size * 1.6) * lines + self.px(8)

    def presence_texts(self, g, details=None, state=None):
        """Oyunun Discord satırları. details/state verilirse kayıtlı değer yerine onlar denenir."""
        d, mine = self.data["discord"], self.data["discord_games"].get(g["id"], {})
        values = {"oyun": self.name(g), "platform": g["source"], "sure": duration(self.seconds(g))}
        texts = []
        for given, saved, default in ((details, mine.get("details"), d["details"]),
                                      (state, mine.get("state"), d["state"])):
            template = (saved if given is None else given) or default
            texts.append(presence_line(presence_fill(template, values)))
        if not any(texts):
            texts[0] = presence_line(self.name(g))
        return texts

    def sync_presence(self, running=None):
        """Çalışan oyuna göre Discord durumunu günceller (oyun yoksa kaldırır)."""
        d = self.data["discord"]
        if not d["enabled"] or not d["client_id"]:
            self.discord.set(None, None)
            return
        playable = {g["id"] for g in self.playable()}
        if running is None:
            try:
                running = running_games(self.games, running_programs())
            except OSError:
                running = set()
            running = (running | set(self.sessions) | self.timers) & playable
        for gid in list(self.rp_start):
            if gid not in running:
                del self.rp_start[gid]
        shown = [g for g in self.games if g["id"] in running
                 and self.data["discord_games"].get(g["id"], {}).get("show", True)]
        if not shown:
            self.discord.set(None, None)
            return
        for g in shown:
            self.rp_start.setdefault(g["id"], time.time())
        g = max(shown, key=lambda x: self.rp_start[x["id"]])  # en son açılan oyun
        mine = self.data["discord_games"].get(g["id"], {})
        details, state = self.presence_texts(g)
        activity = {k: v for k, v in (("details", details), ("state", state)) if v}
        if mine.get("time", True):
            activity["timestamps"] = {"start": int(self.rp_start[g["id"]])}
        self.discord.set(mine.get("client_id") or d["client_id"], activity)

    def discord_toggle(self, on):
        if on and not self.data["discord"]["client_id"]:
            self.say("Önce Discord uygulama kimliğini yazıp kaydet.")
        self.data["discord"]["enabled"] = on
        self.refresh()
        self.sync_presence()

    def save_discord(self):
        client_id = self.entry("dc_id").get().strip()
        if client_id and not valid_app_id(client_id):
            return self.say("Uygulama kimliği yalnızca rakamlardan oluşur (17-19 hane).")
        self.data["discord"].update(
            client_id=client_id,
            details=self.entry("dc_ddetails").get().strip() or DISCORD["details"],
            state=self.entry("dc_dstate").get().strip() or DISCORD["state"])
        self.say("Discord ayarları kaydedildi.")
        self.refresh()
        self.sync_presence()

    def test_discord(self):
        d = self.data["discord"]
        if not d["enabled"] or not valid_app_id(d["client_id"]):
            return self.say("Önce Discord'u aç ve geçerli bir uygulama kimliği kaydet.")
        self.discord.set(d["client_id"], {"details": "Bağlantı testi", "state": "Oyunlik çalışıyor",
                                          "timestamps": {"start": int(time.time())}})
        self.say("Test durumu gönderildi; Discord profilinde birkaç saniye görünür.")
        self.root.after(12000, self.sync_presence)

    def page_discord(self, x1, x2, y, top, height):
        d, w = self.data["discord"], int(x2 - x1)
        field = min(self.px(460), w)
        y += self.px(12)
        self.switch("dc:on", x1, y, "Oynadığım oyunu Discord'da göster", d["enabled"],
                    lambda: self.discord_toggle(not d["enabled"]))
        y += self.px(44)
        if not d["enabled"]:
            status = "Kapalı"
        elif not d["client_id"]:
            status = "Uygulama kimliği gerekli"
        else:
            status = self.discord.status
        self.text(x1, y, "Durum: " + status, 12, True,
                  self.color("accent") if status.startswith("Bağlı") else self.color("muted"), width=w)
        y += self.px(40)
        self.text(x1, y, "Discord uygulama kimliği", 13, True)
        y += self.px(24)
        y = self.note(x1, y, "discord.com/developers/applications adresinde “New Application” ile bir "
                      "uygulama oluştur. Uygulamanın adı Discord'da “Oynuyor …” yanında görünür. "
                      "“Application ID” değerini aşağıya yapıştır.", w)
        self.field("dc_id", x1, y, field, top)
        y += self.px(62)
        self.text(x1, y, "Varsayılan satırlar", 13, True)
        y += self.px(24)
        y = self.note(x1, y, "Etiketler: {oyun} oyunun adı, {platform} Steam/Epic gibi kaynak, "
                      "{sure} toplam oynama süresi. Her oyun için ayrı metni oyunun sayfasından yazabilirsin.", w)
        for key, label in (("dc_ddetails", "Ayrıntı satırı (üst)"), ("dc_dstate", "Durum satırı (alt)")):
            self.text(x1, y, label, 12, True)
            self.field(key, x1, y + self.px(22), field, top)
            y += self.px(76)
        end = self.button("dcsave", x1, y, "Kaydet", self.save_discord, "primary")
        self.button("dctest", end + self.px(8), y, "Bağlantıyı dene", self.test_discord)
        y += self.px(62)
        y = self.note(x1, y, "Not: Discord masaüstü uygulaması açık olmalı (tarayıcı sürümü çalışmaz). "
                      "Discord'da Etkinlik Gizliliği ayarında etkinlik paylaşımı açık değilse durum görünmez.", w)
        return y + self.px(20)

    def discord_section(self, g, x1, x2, y, top):
        """Oyun sayfasındaki 'Discord'da görünüm' bölümü."""
        w = int(x2 - x1)
        field = min(self.px(460), w)
        mine = self.data["discord_games"].get(g["id"], {})
        show = mine.get("show", True)
        self.text(x1, y, "Discord'da görünüm", 16, True)
        y += self.px(34)
        if not self.data["discord"]["enabled"]:
            y = self.note(x1, y, "Discord paylaşımı genel olarak kapalı. Sol menüdeki Discord sayfasından aç.", w)
        self.switch("dcshow", x1, y, "Bu oyunu Discord'da göster", show,
                    lambda: self.discord_game(g, show=not show))
        y += self.px(44)
        if not show:
            return y + self.px(24)
        on = mine.get("time", True)
        self.switch("dctime", x1, y, "Geçen süreyi göster", on, lambda: self.discord_game(g, time=not on))
        y += self.px(48)
        y = self.note(x1, y, "Boş bıraktığın satır Discord sayfasındaki varsayılanı kullanır. "
                      "Etiketler: {oyun} {platform} {sure}", w)
        for key, label in (("dc_details", "Ayrıntı satırı (üst)"), ("dc_state", "Durum satırı (alt)"),
                           ("dc_app", "Özel Discord uygulama kimliği (isteğe bağlı)")):
            self.text(x1, y, label, 12, True)
            self.field(key, x1, y + self.px(22), field, top)
            y += self.px(76)
        y = self.note(x1, y - self.px(8), "Discord'da “Oynuyor” yanındaki ad uygulama adıdır. Oyunun kendi adı "
                      "görünsün istersen o adla ayrı bir uygulama oluşturup kimliğini yukarı yaz.", w)
        end = self.button("dcgsave", x1, y, "Kaydet", lambda: self.save_discord_game(g), "primary")
        self.button("dcgreset", end + self.px(8), y, "Varsayılana dön",
                    lambda: self.reset_discord_game(g), "ghost")
        y += self.px(58)
        return self.presence_preview(g, x1, x2, y) + self.px(36)

    def presence_preview(self, g, x1, x2, y):
        """Discord profilinde nasıl görüneceğinin küçük önizlemesi."""
        details, state = self.presence_texts(g, self.entry("dc_details").get().strip(),
                                             self.entry("dc_state").get().strip())
        mine = self.data["discord_games"].get(g["id"], {})
        w, h = int(min(self.px(440), x2 - x1)), self.px(112)
        pad = self.px(16)
        self.text(x1, y, "Önizleme", 12, True, self.color("muted"))
        y += self.px(24)
        self.box(x1, y, x1 + w, y + h, self.color("panel"), 12)
        self.text(x1 + pad, y + self.px(14), "OYNUYOR", 10, True, self.color("muted"))
        rows = [(details, 14, True, None), (state, 13, False, None)]
        if mine.get("time", True):
            rows.append(("00:12 geçti", 12, False, self.color("accent")))
        ty = y + self.px(34)
        for text, size, bold, color in rows:
            if text:
                self.text(x1 + pad, ty, text, size, bold, color, width=w - 2 * pad)
                ty += self.px(size + 10)
        return y + h

    def save_discord_game(self, g):
        client_id = self.entry("dc_app").get().strip()
        if client_id and not valid_app_id(client_id):
            return self.say("Uygulama kimliği yalnızca rakamlardan oluşur (17-19 hane).")
        self.data["discord_games"].setdefault(g["id"], {}).update(
            details=self.entry("dc_details").get().strip(),
            state=self.entry("dc_state").get().strip(), client_id=client_id)
        self.say("Discord ayarı kaydedildi.")
        self.refresh()
        self.sync_presence()

    def discord_game(self, g, **changes):
        self.data["discord_games"].setdefault(g["id"], {}).update(changes)
        self.refresh()
        self.sync_presence()

    def reset_discord_game(self, g):
        self.data["discord_games"].pop(g["id"], None)
        for key in ("dc_details", "dc_state", "dc_app"):
            self.entry(key).set("")
        self.say("Bu oyun için Discord ayarları varsayılana döndü.")
        self.refresh()
        self.sync_presence()

    # ----- fare -----
    def hit_at(self, x, y):
        for hit in reversed(self.hits):
            if hit[0] <= x <= hit[2] and hit[1] <= y <= hit[3]:
                return hit
        return None

    def set_hover(self, key):
        if key != self.hover:
            self.hover = key
            self.request()

    def motion(self, event):
        hit = self.hit_at(event.x, event.y)
        clickable = hit and hit[5]
        self.canvas.configure(cursor="hand2" if clickable else "")
        self.set_hover(hit[4] if clickable else None)

    def click(self, event):
        self.canvas.focus_set()
        hit = self.hit_at(event.x, event.y)
        if hit and hit[5]:
            if not hit[4].startswith(("remove", "reset", "rollback", "del")):
                self.confirm = None
            hit[5]()
            self.request()

    def right_click(self, event):
        hit = self.hit_at(event.x, event.y)
        if hit and hit[6]:
            self.go("game", hit[6])

    def wheel(self, event):
        up = event.num == 4 or event.delta > 0
        new = min(self.max_scroll, max(0, self.scroll + self.px(-80 if up else 80)))
        if new != self.scroll:
            self.scroll, self.hover = new, None
            self.request()

    # ----- işlemler -----
    def launch(self, g):
        if g.get("emulator"):
            if not self.start_emulator(g):
                return
        elif not hasattr(ctypes, "windll"):
            return self.say("Oyun başlatma sadece Windows'ta çalışır.")
        elif ctypes.windll.shell32.ShellExecuteW(
                None, "open", g["target"], g["args"] or None, g["cwd"] or None, 1) <= 32:
            return self.say("Açılamadı. Launcher kurulu mu? Oyun dosyasıysa emülatörle ekle.")
        if not self.is_program(g):
            self.data["last"] = g["id"]
            self.data["last_played"][g["id"]] = time.time()
            self.save()
        if not self.is_program(g):
            self.root.after(10000, self.sync_presence)  # oyun açılınca Discord'a bildir
        self.say(f"{self.name(g)} başlatılıyor…")

    def refresh(self):
        self.save()
        self.check_badges()
        self.request()

    def toggle(self, key, gid):
        items = self.data[key]
        items.remove(gid) if gid in items else items.append(gid)
        self.refresh()

    def rename(self, g):
        new = self.entry("rename").get().strip()
        if new and new != g["name"]:
            self.data["names"][g["id"]] = new
        else:
            self.data["names"].pop(g["id"], None)
        self.entry("rename").set(self.name(g))
        self.say("Ad kaydedildi.")
        self.refresh()
        self.update_art()

    def pick_cover(self, gid):
        path = filedialog.askopenfilename(title="Kapak resmi",
                                          filetypes=[("Resim", "*.jpg *.jpeg *.png *.webp *.bmp *.gif")])
        if not path:
            return
        try:
            import PIL  # noqa: F401
        except ImportError:
            return self.say("Resimler için komut satırında: pip install pillow")
        self.data["covers"][gid] = path
        self.images.clear()
        self.refresh()

    def steam_cover_again(self, g):
        if not self.data["settings"]["steam_art"]:
            return self.say("Önce Görünüm sayfasından Steam kapak indirmeyi aç.")
        self.data["covers"].pop(g["id"], None)
        self.art.pop(g["id"], None)
        self.images.clear()
        self.save()
        self.say("Steam'den güncel kapak isteniyor…")
        self.art_again = True
        self.update_art()

    def remove(self, g):
        self.data["manual"] = [m for m in self.data["manual"] if f'Diğer:{m["key"]}' != g["id"]]
        self.games = [x for x in self.games if x["id"] != g["id"]]
        self.go("programs" if self.is_program(g) else "library")
        self.refresh()
        self.scan()

    # ----- güncel kapaklar -----
    def update_art(self):
        if not self.data["settings"]["steam_art"] or (self.art_thread and self.art_thread.is_alive()):
            return
        wanted = []
        for g in self.games:
            old = self.art.get(g["id"], {})
            if g["id"] in self.data["covers"] or (
                    old.get("name") == self.name(g) and time.time() - old.get("checked", 0) < ART_AGE):
                continue
            appid = g["id"].split(":", 1)[1] if g["source"] == "Steam" else None
            wanted.append((g["id"], self.name(g), appid))
        if wanted:
            self.art_thread = threading.Thread(
                target=fetch_art, args=(wanted, dict(self.art), self.art_results), daemon=True)
            self.art_thread.start()
            self.root.after(300, self.check_art)

    def check_art(self):
        alive = self.art_thread.is_alive()
        changed = False
        while not self.art_results.empty():
            gid, entry = self.art_results.get()
            if entry is None:
                self.say("Steam'e ulaşılamadı; kayıtlı kapaklar kullanılıyor.")
                continue
            self.art[gid] = entry
            paths = {str(art_path(gid, kind)) for kind in ("cover", "hero")}
            for key in [k for k in self.images if k[0] in paths]:
                del self.images[key]
            changed = True
        if changed:
            try:
                write_json(ART_FILE, self.art)
            except OSError:
                pass
            self.request()
        if alive:
            self.root.after(300, self.check_art)
        elif self.art_again:  # indirme sürerken yeni istek geldiyse bir tur daha
            self.art_again = False
            self.update_art()

    # ----- oyun bilgisi ve başarım indirme (arka planda) -----
    def update_game_data(self):
        if not self.data["settings"]["steam_art"] or (self.data_thread and self.data_thread.is_alive()):
            return
        wanted = []
        sid = steam_id()
        now = time.time()
        for g in self.playable():
            gid = g["id"]
            info = self.data["gameinfo"].get(gid)
            ach = self.data["ach"].get(gid)
            appid = g["id"].split(":", 1)[1] if g["source"] == "Steam" else None
            need_info = not info or now - info.get("checked", 0) > INFO_AGE
            need_ach = g["source"] == "Steam" and (not ach or now - ach.get("checked", 0) > ACH_AGE)
            if need_info or need_ach:
                wanted.append((gid, self.name(g), appid, need_info, need_ach))
        if wanted:
            self.data_thread = threading.Thread(
                target=fetch_game_data, args=(wanted, sid, self.info_results), daemon=True)
            self.data_thread.start()
            self.root.after(300, self.check_game_data)

    def check_game_data(self):
        alive = self.data_thread.is_alive()
        changed = False
        while not self.info_results.empty():
            kind, gid, payload = self.info_results.get()
            if kind == "info":
                payload["checked"] = time.time()
                self.data["gameinfo"][gid] = payload
                prefix = art_path(gid, "shot").name.split("-shot")[0]
                for key in [k for k in self.images if prefix in k[0]]:
                    del self.images[key]
                changed = True
            elif kind == "ach":
                self.data["ach"][gid] = {"checked": time.time(), "items": payload}
                changed = True
        if changed:
            self.save()
            self.request()
        if alive:
            self.root.after(300, self.check_game_data)

    # ----- tarama (arka planda) -----
    def scan(self):
        if self.scanning:
            self.rescan = True
            return
        self.scanning = True
        self.request()
        manual, emulators = list(self.data["manual"]), list(self.data["emulators"])
        threading.Thread(target=lambda: self.results.put(scan_all(manual, emulators)),
                         daemon=True).start()
        self.root.after(50, self.check_scan)

    def check_scan(self):
        try:
            found = self.results.get_nowait()
        except queue.Empty:
            self.root.after(50, self.check_scan)
            return
        self.scanning = False
        if self.rescan:
            self.rescan = False
            return self.scan()
        key = lambda g: g["id"]
        if sorted(found, key=key) != sorted(self.games, key=key):
            self.games = found
            if self.selected:
                self.selected = next((g for g in found if g["id"] == self.selected["id"]),
                                     self.selected)
            try:
                write_json(CACHE_FILE, found)
            except OSError:
                pass
        self.check_badges()
        self.update_art()
        self.update_game_data()
        self.request()

    # ----- süre ve rozetler -----
    def seconds(self, g):
        """Elle ayarlandıysa o değer ve sonrası; yoksa Steam ile launcher'dan büyük olanı."""
        fixed = self.data["fixed"].get(g["id"])
        if fixed:
            counted = self.data["playtime"].get(g["id"], 0) - fixed["from"]
            return fixed["base"] + max(0, counted)
        return max(self.data["playtime"].get(g["id"], 0), g.get("minutes", 0) * 60)

    def total_time(self):
        return sum(map(self.seconds, self.playable()))

    def credit(self, games):
        """Son kontrolden beri geçen süreyi verilen oyunlara ve günlük kayda ekler."""
        now = time.monotonic()
        passed = min(now - self.last_tick, TICK * 2)  # uyku süresini sayma
        self.last_tick = now
        if not games or passed <= 0:
            return
        day = self.data["daily"].setdefault(day_key(), {"total": 0, "games": {}})
        for gid in games:
            self.data["playtime"][gid] = self.data["playtime"].get(gid, 0) + passed
            day["total"] = day.get("total", 0) + passed
            day["games"][gid] = day["games"].get(gid, 0) + passed

    def close(self):
        self.discord.set(None, None)
        if self.running:
            self.credit(self.running)
            self.save()
        self.closed = True
        self.root.destroy()

    def track(self):
        try:
            running = running_games(self.games, running_programs())
        except OSError:
            running = set()
        self.sessions = {k: p for k, p in self.sessions.items() if p.poll() is None}
        running |= set(self.sessions) | self.timers
        running &= {g["id"] for g in self.playable()}  # programlar "oynanıyor" sayılmaz
        # Süre, iki kontrolde de açık görünen oyunlara eklenir.
        self.credit(running & self.running)
        changed, closed = running != self.running, self.running - running
        counted = bool(running & self.running)
        for gid in running:
            self.data["last_played"][gid] = time.time()
        self.running = running
        self.sync_presence(running)
        if counted or changed:
            self.save()
            self.check_badges()
            self.dirty = True
            if self.focused():
                self.on_focus()
        if closed:
            self.root.after(5000, self.scan)  # Steam süresini güncellesin
        self.root.after(TICK * 1000, self.track)

    def focused(self):
        try:
            return self.root.focus_displayof() is not None
        except (KeyError, tk.TclError):
            return True

    def on_focus(self, _event=None):
        if self.dirty:  # pencere arkadayken ertelenen yenileme
            self.dirty = False
            self.request()

    def stats(self):
        games = self.playable()
        times = [self.seconds(g) for g in games]
        return {"games": len(games), "hours": sum(times) / 3600,
                "longest": max(times, default=0) / 3600, "played": sum(t >= 60 for t in times),
                "platforms": len({g["source"] for g in games}),
                "favorites": len({g["id"] for g in games} & set(self.data["favorites"])),
                "avatar": int(bool(self.data["profile"]["avatar"]))}

    def check_badges(self):
        """Hedefi geçilen rozetleri kalıcı olarak kaydeder."""
        stats = self.stats()
        new = [b for b in BADGES if b[0] not in self.data["badges"] and stats[b[4]] >= b[5]]
        for badge in new:
            self.data["badges"][badge[0]] = time.time()
        if new:
            self.save()
            self.say("Yeni rozet: " + ", ".join(f"{b[1]} {b[2]}" for b in new))


def main():
    try:  # görev çubuğunda Python yerine kendi simgesi görünsün
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Oyunlik.GameLauncher")
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # yüksek çözünürlükte net görüntü
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    set_app_icon(root)
    if "--check" in sys.argv:  # güncelleme denemesi: kur, çiz, hata yoksa hemen çık
        root.withdraw()
        try:
            app = App(root)
            for page, *_ in NAV:
                app.go(page)
                app.render()
        except Exception:
            sys.exit(1)
        root.destroy()
        return
    try:
        App(root)
    except Exception as e:  # .pyw konsolu olmadığı için hatayı pencerede göster
        messagebox.showerror("Oyunlik açılamadı", repr(e))
        raise
    root.mainloop()


if __name__ == "__main__":
    main()
