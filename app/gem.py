"""Gem on a player's computer, the same program for Windows, macOS and Linux: puts our files into Dota, keeps the three local services running, updates itself.
python gem.py setup|install|check|run|start|restart|update|stop|uninstall

root/gem.json    the version that is in use: a signed list of packs            root/entry      "<runtime pack> <code pack>", read by the launcher
root/packs/      name-hash, each never changed after it is there                root/home/      plays the part of the home folder for the services: looks, settings, caches
root/state.json  where Dota is and what we did to it                            root/update.json  what the panel shows about updates; update.go = the player pressed the button"""
import ctypes, glob, hashlib, json, os, re, shutil, subprocess, sys, tarfile, threading, time, urllib.request

CODE = os.path.dirname(os.path.abspath(__file__)); WIN, MAC = os.name == "nt", sys.platform == "darwin"; POSIX = not WIN
VAR = "USERPROFILE" if WIN else "HOME"; REAL = os.environ.get("GEM_USER") or os.environ[VAR]
ROOT = os.environ.get("GEM_ROOT") or (os.path.join(os.environ["LOCALAPPDATA"], "Gem") if WIN else REAL + "/Library/Application Support/Gem" if MAC else os.path.join(os.environ.get("XDG_DATA_HOME") or REAL + "/.local/share", "dota-gem"))
HOME, PACKS, LOGS = (os.path.join(ROOT, x) for x in ("home", "packs", "logs")); STATE, PID, LIST, NEWS, GO = (os.path.join(ROOT, x) for x in ("state.json", "run.pid", "gem.json", "update.json", "update.go"))
HIDE = 0x08000000; QUIET = {"creationflags": HIDE} if WIN else {}
import platform
OS = "windows-x86_64" if WIN else ("macos-" if MAC else "linux-") + {"aarch64": "arm64", "AMD64": "x86_64"}.get(platform.machine(), platform.machine())
KEY = "@KEY@"                          # the public half of the key that signs releases; release.py puts it in
AGENT, UNIT, AUTO = REAL + "/Library/LaunchAgents/local.dota-gem.plist", REAL + "/.config/systemd/user/dota-gem.service", REAL + "/.config/autostart/dota-gem.desktop"
SERVICES = [["panel/serve.py"], ["shop/d2pt_shop.py"], ["draft/draft.py"]]; PORTS = (27140, 27120, 27130)
JOBS = [(1800, [["draft/sync.py"]]), (86400, [["draft/bulk.py"], ["draft/matrix.py"]])]      # seconds between runs, scripts one after another
MINE = ("pak65_dir.vpk", "pak66_dir.vpk", "pak66_000.vpk", "pak67_dir.vpk")
GSI = "cfg/gamestate_integration/gamestate_integration_gem.cfg"
if POSIX and "SSL_CERT_FILE" not in os.environ:      # the Python we bring does not know where this system keeps its certificates
    for _p in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem"):
        if os.path.exists(_p): os.environ["SSL_CERT_FILE"] = _p; break


def say(text, ask=False):
    """A message, or a question with yes and no. Without a screen it goes to the terminal, and the answer is no."""
    if os.environ.get("GEM_QUIET"): print(text); return False
    if WIN: return ctypes.windll.user32.MessageBoxW(None, text, "Gem", (0x24 if ask else 0x40) | 0x10000) == 6
    print(text, flush=True)
    if MAC:
        b = '{"Позже", "Да"} default button 2' if ask else '{"OK"} default button 1'
        return b"\xd0\x94\xd0\xb0" in subprocess.run(["osascript", "-e", "on run a", "-e", f'display dialog (item 1 of a) with title "Gem" buttons {b}', "-e", "end run", text], capture_output=True).stdout
    for c in (["zenity", "--question" if ask else "--info", "--no-markup", "--title=Gem", "--text=" + text], ["kdialog", "--title", "Gem", "--yesno" if ask else "--msgbox", text]):
        if shutil.which(c[0]): return subprocess.run(c, capture_output=True).returncode == 0
    if shutil.which("notify-send"): subprocess.run(["notify-send", "-a", "Gem", "Gem", text + ("\nОбновить: dota-gem update" if ask else "")])
    return False


def log(*a):
    os.makedirs(LOGS, exist_ok=True)
    with open(os.path.join(LOGS, "gem.log"), "a") as f: print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, file=f)


def load(path):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return {}


def save(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f, indent=1, ensure_ascii=False)
    for n in range(20):
        try: return os.replace(path + ".tmp", path)
        except PermissionError:                    # Windows: somebody is reading it right now
            if n == 19: raise
            time.sleep(.1)


def drop(path):
    try: os.remove(path)
    except FileNotFoundError: pass


def state(**new):
    s = load(STATE)
    if new: s.update(new); save(STATE, s)
    return s


# ---- Steam and Dota ----

def steams():
    """Folders of Steam, the likely one first."""
    if os.environ.get("GEM_STEAM"): return [os.environ["GEM_STEAM"]]
    known = [s] if (s := state().get("steam")) else []
    if MAC: return known + [REAL + "/Library/Application Support/Steam"]
    if POSIX: return known + [REAL + x for x in ("/.local/share/Steam", "/.steam/steam", "/.steam/debian-installation", "/.var/app/com.valvesoftware.Steam/.local/share/Steam", "/snap/steam/common/.local/share/Steam")]
    import winreg; out = known
    for root, key, name in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"), (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")):
        try:
            with winreg.OpenKey(root, key) as k: out.append(winreg.QueryValueEx(k, name)[0])
        except OSError: pass
    return out


def find():
    """(Steam's folder, Dota's folder, the language Dota starts in)."""
    seen = False
    for steam in steams():
        if not os.path.isdir(os.path.join(steam, "steamapps")): continue
        seen, libs = True, [steam]
        try:
            with open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f: libs += [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', f.read())]
        except OSError: pass
        for lib in libs:
            note, dota = os.path.join(lib, "steamapps", "appmanifest_570.acf"), os.path.join(lib, "steamapps", "common", "dota 2 beta")
            if os.path.exists(note) and os.path.exists(os.path.join(dota, "game", "dota", "pak01_dir.vpk")):
                with open(note, encoding="utf-8", errors="replace") as f: m = re.search(r'"language"\s+"(\w+)"', f.read())
                for p in accounts(steam)[:1]:                                   # the player's own -language wins over Steam's setting, unless it is the one we have put there
                    with open(p, encoding="utf-8", errors="surrogateescape") as f: o = re.search(r"-language\s+(\w+)", vdf(f.read())[0] or "")
                    if o and not (state().get("borrowed") and o[1] == state().get("tongue")): m = o
                return os.path.realpath(steam), os.path.normpath(dota), m[1].lower() if m else "english"
    raise SystemExit("Dota 2 не найдена ни в одной библиотеке Steam." if seen else "Steam не найден.")


def accounts(steam):
    """Settings of the Steam accounts on this computer that have Dota, the last used first."""
    l = [p for p in glob.glob(glob.escape(steam) + "/userdata/*/config/localconfig.vdf") if os.path.isdir(os.path.join(os.path.dirname(os.path.dirname(p)), "570"))]
    return sorted(l, key=os.path.getmtime, reverse=True)


def vdf(t):
    """Dota's launch options in Steam's localconfig.vdf: (their text or None, start, end, what has to stand around a new text there). Start is None when the file has no list of games."""
    path, name, want, apps = [], None, ["userlocalconfigstore", "software", "valve", "steam", "apps"], None
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|([{}])', t):
        here = [x.lower() for x in path]
        if m[2] == "{":
            path.append(name or ""); name = None
            if [x.lower() for x in path] == want: apps = m.end()
        elif m[2] == "}":
            if here == [*want, "570"]: return None, m.start(), m.start(), '\t"LaunchOptions"\t\t"%s"\n\t\t\t\t\t'
            if path: path.pop()
            name = None
        elif name is None: name = m[1]
        else:
            if here == [*want, "570"] and name.lower() == "launchoptions": return m[1], m.start(1), m.end(1), "%s"
            name = None
    return None, apps, apps, '\n\t\t\t\t\t"570"\n\t\t\t\t\t{\n\t\t\t\t\t\t"LaunchOptions"\t\t"%s"\n\t\t\t\t\t}'


def wanted(old, tongue):
    """The player's own launch options with ours behind them. tongue: the language to start in, None = it stays."""
    if tongue: old = re.sub(r"-language\s+english\b", f"-language {tongue}", old)      # English has no folder of its own
    add = [f"-language {tongue}"] * bool(tongue and not re.search(r"-language\s", old)) + ["-gamestateintegration"] * ("-gamestateintegration" not in old)
    return " ".join([old, *add]).strip()


def options(on):
    """Puts our launch options into Steam, so that its own Play button starts Dota with the panels, or takes them out. Steam keeps these settings in memory and writes them when it ends, so False while it is running; False also when no account has them."""
    if steam_runs(): return False
    s = state(); done = dict(s.get("options") or {}); ours = s["tongue"] if s["borrowed"] else None; good = 0; l = accounts(s["steam"]) if on else list(done)
    for p in l:
        try:
            with open(p, encoding="utf-8", errors="surrogateescape", newline="") as f: t = f.read()
            text, a, b, frame = vdf(t); was, put_, tongue = done.get(p) or (None, None, None)
            if a is None: continue
            old = text or ""; own = was if put_ is not None and old == put_ else re.sub(rf"\s*-language {tongue}\b", "", old).strip() if tongue else old      # the player's own options: what was there before ours, or what the player has made of it since
            new = wanted(own, ours) if on else own
            if new != old:
                if on and not os.path.exists(p + ".before-gem"): shutil.copyfile(p, p + ".before-gem")
                with open(p + ".gem", "w", encoding="utf-8", errors="surrogateescape", newline="") as f: f.write(t[:a] + frame % new + t[b:])
                with open(p + ".gem", encoding="utf-8", errors="surrogateescape", newline="") as f: right = vdf(f.read())[0] == new
                if not right: os.remove(p + ".gem"); continue      # not understood: hands off
                os.replace(p + ".gem", p)
            good += 1
            if on: done[p] = [own, new, ours]
            else: drop(p + ".before-gem")
        except FileNotFoundError: good += not on
        except OSError as e: log("launch options:", repr(e))
    ok = good == len(l) and (bool(l) or not on)
    if (done if on else {}) != s.get("options") or s.get("options_in") != (on and ok): state(options=done if on else {}, options_in=on and ok)
    return ok


def steam_runs():
    if os.environ.get("GEM_STEAM"): return False                               # a test folder
    return b"steam.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq steam.exe"], capture_output=True, creationflags=HIDE).stdout if WIN else subprocess.run(["pgrep", "-x", "steam_osx" if MAC else "steam"], capture_output=True).returncode == 0


def steam_cmd(*a):
    steam = state()["steam"]; own = {**os.environ, VAR: REAL}
    c = [os.path.join(steam, "steam.exe")] if WIN else ["/Applications/Steam.app/Contents/MacOS/steam_osx"] if MAC else ["flatpak", "run", "com.valvesoftware.Steam"] if "/.var/app/" in steam else ["steam"]
    subprocess.Popen([*c, *a], env=own, **({} if WIN else {"start_new_session": True, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}))


def without_steam(do, why):
    """Does it while Steam is closed for a moment: only then can its settings be written. If Steam does not close, False, and nothing is done."""
    was = steam_runs()
    if was:
        print(f"Закрываю Steam на минуту: {why}…", flush=True)
        try: steam_cmd("-shutdown")
        except OSError as e: log("steam:", repr(e))
        for _ in range(50):
            if not steam_runs(): break
            time.sleep(.5)
        else: return False
        time.sleep(1)
    try: return do()
    finally:
        try: was and steam_cmd()
        except OSError as e: log("steam:", repr(e))


def places():
    s = state(); steam, dota = s["steam"], s["dota"]; return steam, dota, os.path.join(dota, "game", "dota_" + s["tongue"])


def packs(m=None):
    """The packs of a version for this computer: name -> folder."""
    return {p["name"]: os.path.join(PACKS, p["name"] + "-" + p["sha256"][:12]) for p in (m or load(LIST)).get("packs", ()) if p["os"] in ("", OS, OS.split("-")[0])}


def python(m=None, window=False):
    d = packs(m)["runtime"]; return [os.path.join(d, "pythonw.exe" if not window else "python.exe") if WIN else os.path.join(d, "bin", "python3"), "-X", "utf8"]


def env():
    steam, dota, _ = places(); d = packs(); cjk = [os.environ.get("WINDIR", "") + "/Fonts/msyh.ttc"] if WIN else ["/System/Library/Fonts/Hiragino Sans GB.ttc"] if MAC else glob.glob("/usr/share/fonts/**/NotoSansCJK-Regular.ttc", recursive=True)
    return {**os.environ, VAR: HOME, "GEM_STEAM_DIR": steam, "GEM_DOTA": dota, "GEM_LANG": state()["tongue"], "GEM_FONTS": d["fonts"], "GEM_CJK": (cjk or [""])[0], "GEM_LOWPOLY": d["lowpoly"], "GEM_ROOT": ROOT,
            "GEM_VERSION": load(LIST)["version"], "GEM_RUN": os.path.abspath(__file__), "GEM_USER": REAL, "GEM_PATH": os.pathsep.join(os.path.join(CODE, x) for x in ("panel", "shop", "draft"))}


def tools():
    """Our reader and writer of Valve's packages."""
    os.environ.update({k: v for k, v in env().items() if k.startswith("GEM_")}); sys.path.insert(0, os.path.join(CODE, "panel"))
    home, os.environ[VAR] = os.environ[VAR], HOME
    try: import skins
    finally: os.environ[VAR] = home
    return skins


def running(name="dota2.exe"):
    if os.environ.get("GEM_STEAM"): return False
    if POSIX: return subprocess.run(["pgrep", "-x", "dota2"], capture_output=True).returncode == 0
    return name.encode() in subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + name], capture_output=True, creationflags=HIDE).stdout


def stamp():
    """None while Steam is replacing the file, or when Dota has gone to another place."""
    try: s = os.stat(os.path.join(places()[1], "game", "dota", "pak01_dir.vpk")); return [int(s.st_mtime), s.st_size]
    except OSError: return None


def fits(sk, made=None):
    """Our package holds changed copies of the game's own menu and shop. Names those that are different in this Dota: then the package must stay out."""
    want = made if made is not None else load(os.path.join(packs()["dota"], "made-from.json"))
    pak = sk.Pak(os.path.join(places()[1], "game", "dota", "pak01_dir.vpk"), want.__contains__)
    return [p for p, crc in want.items() if p not in pak or pak.index[p][4] != crc]


def put(sk):
    """Our package, and English texts under the borrowed language's name. Called at the installation and after every update of Dota."""
    _, dota, out = places(); os.makedirs(out, exist_ok=True); other = fits(sk)
    if other:
        log("another version of Dota, switched off:", *other)
        for n in MINE[1:3]:
            if os.path.exists(os.path.join(out, n)): sk.settle(os.path.join(out, n))
    else:
        for n in MINE[1:3]: shutil.copyfile(os.path.join(packs()["dota"], n), os.path.join(out, n + ".tmp"))      # both are here before the first one is changed: a list without its contents breaks Dota's menu
        for n in MINE[2:0:-1]: sk.settle(os.path.join(out, n), os.path.join(out, n + ".tmp"))
    if state()["borrowed"]:
        t = state()["tongue"]; end = re.compile(r"_english\.(txt|vtt)$"); pak = sk.Pak(os.path.join(dota, "game", "dota", "pak01_dir.vpk"), end.search); files = {end.sub(rf"_{t}.\1", p): (pak, p) for p in pak.index}
        core = os.path.join(dota, "game", "core", "pak01_dir.vpk")
        if os.path.exists(core): c = sk.Pak(core, end.search); files.update({end.sub(rf"_{t}.\1", p): (c, p) for p in c.index if p not in pak})
        sk.pack(files, os.path.join(out, MINE[3]))
    state(stamp=stamp(), fits=not other); return not other


def busy():
    """Ports on which something answers though our program is not running."""
    out = []
    for p in PORTS:
        try: urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{p}/", timeout=2).close(); out.append(p)      # past the system's proxy: it would answer for everybody
        except urllib.error.HTTPError: out.append(p)
        except OSError: pass
    return out


def seed():
    """Pictures, tables and builds that the services start with. What is newer there already stays."""
    src = packs()["data"]; mark = os.path.basename(src)
    if state().get("seed") == mark: return
    for d, _, fs in os.walk(src):
        to = os.path.join(HOME, os.path.relpath(d, src)); os.makedirs(to, exist_ok=True)
        for f in fs:
            a, b = os.path.join(d, f), os.path.join(to, f)
            if not os.path.exists(b) or os.path.getmtime(b) < os.path.getmtime(a): shutil.copy2(a, b)
    state(seed=mark)


def foreign(sk, out):
    """Somebody else's mods (Minify writes the same name) under the name of our package."""
    p = os.path.join(out, MINE[1])
    if not os.path.exists(p): return False
    try: return not any("d2_overplus" in f for f in sk.Pak(p).index)
    except Exception: return True


def install():
    """Everything of the present version into Dota."""
    steam, dota, lang = find(); old = state()
    if not os.access(os.path.join(dota, "game"), os.W_OK): raise SystemExit("Нет права писать в папку Доты: " + dota)
    # Dota reads the folder of its language first; English has none, so it is started as another language with the English texts inside
    state(steam=steam, dota=dota, tongue="dutch" if lang == "english" else lang, borrowed=lang == "english")
    if old.get("tongue") not in (None, state()["tongue"]): take_out(old); state(options_in=False)      # look_after() puts the new language in when Steam is closed
    sk = tools()
    if foreign(sk, places()[2]): raise SystemExit("В Доте уже стоят моды Minify, а Gem ставится под тем же именем. Убери их (в Minify: Uninstall) и запусти установку снова.")
    seed(); ok = put(sk); cfg = os.path.join(dota, "game", "dota", GSI); os.makedirs(os.path.dirname(cfg), exist_ok=True); shutil.copyfile(os.path.join(packs()["dota"], "gsi.cfg"), cfg)
    fonts = os.path.join(REAL, *([".fonts"] if WIN or MAC else [".local", "share", "fonts"]), "dota-gem"); shutil.copytree(os.path.join(packs()["fonts"], "game"), fonts, dirs_exist_ok=True)
    log("installed", load(LIST)["version"], lang, "fits" if ok else "another version of Dota"); return ok


def before_gem():
    """The builds of December 2026 were called Overplus: their looks and settings come along, the program itself goes. Its files in Dota have our names."""
    old = os.path.join(os.path.dirname(ROOT), "Overplus")
    if not os.path.exists(os.path.join(old, "overplus.py")) or os.path.exists(HOME): return
    py = os.path.join(old, "python", "pythonw.exe" if WIN else "bin/python3"); subprocess.run([py, "-X", "utf8", os.path.join(old, "overplus.py"), "stop"], capture_output=True, timeout=60)
    for d in (".local", ".config"):
        if os.path.isdir(p := os.path.join(old, "home", d)): shutil.copytree(p, os.path.join(HOME, d), ignore=shutil.ignore_patterns("minify"))
    s = load(os.path.join(old, "state.json")); state(**{k: s[k] for k in ("steam", "dota", "tongue", "borrowed") if k in s})
    for p in (REAL + "/Library/LaunchAgents/local.overplus.plist", REAL + "/Desktop/Dota 2 Overplus.command", REAL + "/Desktop/Dota 2 Overplus.lnk", os.path.join(s.get("dota", ROOT), "game", "dota", "cfg/gamestate_integration/gamestate_integration_overplus.cfg")):
        if os.path.exists(p): os.remove(p)
    if WIN:
        import winreg
        for k, n in ((r"Software\Microsoft\Windows\CurrentVersion\Run", "Overplus"), (r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Overplus", None)):
            try:
                if n is None: winreg.DeleteKey(winreg.HKEY_CURRENT_USER, k)
                else:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, k, 0, winreg.KEY_SET_VALUE) as h: winreg.DeleteValue(h, n)
            except OSError: pass
    shutil.rmtree(os.path.join(REAL, ".fonts", "overplus"), ignore_errors=True); shutil.rmtree(old, ignore_errors=True); log("took over from Overplus")


def take_out(s):
    """Removes from Dota what we put there, nothing else."""
    out, left, add = os.path.join(s["dota"], "game", "dota_" + s["tongue"]), [], f'../dota_{s["tongue"]}_addons/hero_demo'
    try:
        with open(os.path.join(HOME, ".local", "share", "d2-overplus", "skins.json")) as f: st = json.load(f)
    except (OSError, ValueError): st = {}
    files = [*MINE, *(f if "/" in f else "resource/cursor/" + f for f in st.get("cursors", ())), *(f"maps/{t}.vpk" for t in st.get("maps") or ()), f"{add}/pak01_dir.vpk",
             *(os.path.relpath(p, out) for p in glob.glob(glob.escape(out) + "/maps/scenes/gem/*.vpk") + glob.glob(glob.escape(out) + "/maps/*.vpk") * ("maps" not in st and bool((st.get("applied") or {}).get("world/terrain"))))]
    for f in [x + e for x in files for e in ("", ".new", ".del", ".tmp")]:
        try: os.remove(os.path.join(out, f))
        except FileNotFoundError: pass
        except OSError: left.append(f)
    for d in ("layout/gem", "styles/gem"):                      # the player's own colours, see theme_css.own_files
        for f in glob.glob(glob.escape(out) + f"/panorama/{d}/*"):
            try: os.remove(f)
            except OSError: left.append(f)
    for d in ("panorama/layout/gem", "panorama/styles/gem", "panorama/layout", "panorama/styles", "panorama", "resource/cursor", "resource", "maps/scenes/gem", "maps/scenes", "maps", add, os.path.dirname(add), ""):
        try: os.rmdir(os.path.join(out, d))                     # only an empty one goes
        except OSError: pass
    return left


def grids(steam):
    """Takes the hero grids of draft/sync.py out of the player's file; the player's own stay."""
    for p in glob.glob(glob.escape(steam) + "/userdata/*/570/remote/cfg/hero_grid_config.json"):
        d = load(p); l = d.get("configs") or []; own = [c for c in l if not str(c.get("config_name", "")).startswith("D2PT ")]
        if len(own) < len(l): save(p, {**d, "configs": own})
    return True


def uninstall():
    s = state()
    if running(): raise SystemExit("Сначала закрой Доту.")
    if "dota" not in s: stop(); return agent(False)
    if not without_steam(lambda: options(False) and grids(s["steam"]), "возвращаю параметры запуска Доты"): raise SystemExit("Steam не закрылся. Закрой его сам и повтори удаление: пока ничего не тронуто.")
    stop(); agent(False)
    left = take_out(s); cfg = os.path.join(s["dota"], "game", "dota", "cfg", "autoexec.cfg")
    try: os.remove(os.path.join(s["dota"], "game", "dota", GSI))
    except OSError: pass
    try:
        with open(cfg, encoding="utf-8", errors="surrogateescape") as f: l = f.read().split("\n")
        if len(keep := [x for x in l if "// d2-overplus hotkey" not in x]) < len(l):
            with open(cfg, "w", encoding="utf-8", errors="surrogateescape") as f: f.write("\n".join(keep))
    except OSError: pass
    for p in glob.glob(glob.escape(os.path.join(s["dota"], "game", "dota", "itembuilds")) + "/default_*.txt"):      # our builds in the game's own guide files: Valve's come back
        try:
            with open(p, "rb") as f: ours = b'"author"\t\t"D2PT"' in f.read()
            was = os.path.join(HOME, ".local", "share", "d2pt-shop", "itembuilds-valve", os.path.basename(p))
            if ours: shutil.copyfile(was, p) if os.path.exists(was) else os.remove(p)
        except OSError: left.append(os.path.basename(p))
    for d in (".fonts", ".local/share/fonts"): shutil.rmtree(os.path.join(REAL, d, "dota-gem"), ignore_errors=True)
    if left: raise SystemExit("Не удалось удалить: " + ", ".join(left))
    if POSIX: shutil.rmtree(ROOT, ignore_errors=True); print("Gem удалён, Дота и параметры запуска как были.")      # on Windows the uninstaller does it: this Python is in use


# ---- starting with the computer ----

def launcher():
    """The one path that never changes: it starts whatever version root/entry names."""
    p = packs()
    with open(os.path.join(ROOT, "entry.tmp"), "w", newline="\n") as f: f.write(f'{os.path.basename(p["runtime"])} {os.path.basename(p["code"])}\n')
    os.replace(os.path.join(ROOT, "entry.tmp"), os.path.join(ROOT, "entry"))
    if WIN:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k: winreg.SetValueEx(k, "Gem", 0, winreg.REG_SZ, subprocess.list2cmdline([*python(), os.path.join(p["code"], "gem.py"), "run"]))
        return
    at = os.path.join(ROOT, "dota-gem")
    with open(at + ".tmp", "w") as f: f.write('#!/bin/sh\n# Gem for Dota 2: dota-gem update | restart | uninstall\nR=$(cd "$(dirname "$(readlink "$0" || echo "$0")")" && pwd); read -r PY CODE < "$R/entry"\n' + 'export GEM_ROOT="$R"\nexec "$R/packs/$PY/bin/python3" -X utf8 "$R/packs/$CODE/gem.py" "$@"\n')
    os.chmod(at + ".tmp", 0o755); os.replace(at + ".tmp", at)
    if not MAC:
        link = REAL + "/.local/bin/dota-gem"; os.makedirs(os.path.dirname(link), exist_ok=True)
        if not os.path.lexists(link) or os.path.islink(link):
            if os.path.lexists(link): os.remove(link)
            os.symlink(at, link)


def ctl(*a): return subprocess.run(["systemctl", "--user", *a], capture_output=True).returncode == 0


def agent(on):
    """The services start at login and again if they stop: launchd, systemd, or without it the desktop's autostart; on Windows the Run key, see launcher(). on None: stopped only for now."""
    at = os.path.join(ROOT, "dota-gem"); apart = {"creationflags": HIDE | 0x208} if WIN else {"start_new_session": True}      # 0x208: a group of its own, detached
    if WIN:
        if on is False:
            import winreg
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as k: winreg.DeleteValue(k, "Gem")
            except OSError: pass
        elif on: subprocess.Popen([*python(), os.path.join(packs()["code"], "gem.py"), "run"], cwd=ROOT, **apart)
        return
    if MAC:
        if os.path.exists(AGENT): subprocess.run(["launchctl", "unload", AGENT], capture_output=True)
        if on is False and os.path.exists(AGENT): os.remove(AGENT)
        if on:
            import plistlib
            os.makedirs(os.path.dirname(AGENT), exist_ok=True)
            with open(AGENT, "wb") as f: plistlib.dump({"Label": "local.dota-gem", "ProgramArguments": [at, "run"], "EnvironmentVariables": {"GEM_KEPT": "1"}, "RunAtLoad": True, "KeepAlive": {"SuccessfulExit": False}}, f)
            subprocess.run(["launchctl", "load", AGENT], capture_output=True)
        return
    if on is not True:
        ctl("stop", "dota-gem.service")
        if on is False:
            ctl("disable", "dota-gem.service"); [os.remove(p) for p in (UNIT, AUTO, REAL + "/.local/bin/dota-gem") if os.path.lexists(p)]; ctl("daemon-reload")
        return
    os.makedirs(os.path.dirname(UNIT), exist_ok=True)
    with open(UNIT, "w") as f: f.write(f'[Unit]\nDescription=Gem for Dota 2\n[Service]\nEnvironment=GEM_KEPT=1\nExecStart="{at}" run\nRestart=on-failure\nRestartSec=2\nNice=5\n[Install]\nWantedBy=default.target\n')
    if ctl("daemon-reload") and ctl("enable", "dota-gem.service") and ctl("restart", "dota-gem.service"): return
    os.remove(UNIT); os.makedirs(os.path.dirname(AUTO), exist_ok=True)
    with open(AUTO, "w") as f: f.write(f'[Desktop Entry]\nType=Application\nName=Gem for Dota 2\nExec="{at}" run\nNoDisplay=true\n')
    subprocess.Popen([at, "run"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **apart)


def end_ours():
    """Windows: ends every other program that runs out of our folder, also services whose parent is gone. By the path of the program, so never anybody else's Python."""
    k = ctypes.WinDLL("kernel32"); k.OpenProcess.restype = ctypes.c_void_p; k.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    for f in ("QueryFullProcessImageNameW", "TerminateProcess", "WaitForSingleObject", "CloseHandle"): getattr(k, f).argtypes = {"Q": [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_wchar_p, ctypes.c_void_p], "C": [ctypes.c_void_p]}.get(f[0], [ctypes.c_void_p, ctypes.c_uint32])
    home = os.path.normcase(os.path.realpath(PACKS)) + os.sep
    for _ in range(3):                                              # one that was just being started is found the next time
        ids = (ctypes.c_uint32 * 8192)(); size = ctypes.c_uint32(); k.K32EnumProcesses(ids, ctypes.sizeof(ids), ctypes.byref(size)); found = False
        for pid in ids[:size.value // 4]:
            if pid in (0, os.getpid()) or not (h := k.OpenProcess(0x101001, 0, pid)): continue      # may end it, wait for it, ask for its path
            path = ctypes.create_unicode_buffer(1024); n = ctypes.c_uint32(1024)
            if k.QueryFullProcessImageNameW(h, 0, path, ctypes.byref(n)) and os.path.normcase(path.value).startswith(home): found = True; k.TerminateProcess(h, 1); k.WaitForSingleObject(h, 5000)
            k.CloseHandle(h)
        if not found: return


def stop():
    if POSIX: agent(None)
    else: return end_ours()
    try:
        with open(PID) as f: pid = int(f.read())
        if b"gem.py run" in subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True).stdout:
            os.killpg(pid, 15)
            for _ in range(50):
                if subprocess.run(["ps", "-p", str(pid)], capture_output=True).returncode: break
                time.sleep(.1)
        os.remove(PID)
    except (OSError, ValueError): pass


def start():
    """Dota through Steam. Before our launch options are in Steam's settings they are given along."""
    s = state()
    steam_cmd("-applaunch", "570", *([] if s.get("options_in") else ["-gamestateintegration", *(["-language", s["tongue"]] if s["borrowed"] else [])]))


def restart():
    end = lambda hard: subprocess.run(["pkill", "-KILL" if hard else "-TERM", "-x", "dota2"] if POSIX else ["taskkill", *["/F"] * hard, "/IM", "dota2.exe"], capture_output=True, **QUIET)
    end(False)
    for i in range(40):
        if not running(): break
        if i == 16: end(True)
        time.sleep(.5)
    sk = tools(); late = time.time() + 15
    while not sk.swap(places()[2]) and time.time() < late: time.sleep(.5)
    time.sleep(3); start()                                          # Steam needs a moment to notice that the game has ended


# ---- new versions ----

def signed(text, sig, key=None):
    """Ed25519 (RFC 8032), checking only, in plain Python: the one thing that keeps a stranger's file from being started here."""
    p = 2 ** 255 - 19; d = -121665 * pow(121666, -1, p) % p; q = 2 ** 252 + 27742317777372353535851937790883648493
    def add(a, b):
        A, B, C, D = (a[1] - a[0]) * (b[1] - b[0]) % p, (a[1] + a[0]) * (b[1] + b[0]) % p, 2 * a[3] * b[3] * d % p, 2 * a[2] * b[2] % p; E, F, G, H = B - A, D - C, D + C, B + A
        return E * F % p, G * H % p, F * G % p, E * H % p
    def mul(s, a):
        o = (0, 1, 1, 0)
        while s:
            if s & 1: o = add(o, a)
            a = add(a, a); s >>= 1
        return o
    def point(b):
        y = int.from_bytes(b, "little"); odd = y >> 255; y &= (1 << 255) - 1; x2 = (y * y - 1) * pow(d * y * y + 1, -1, p) % p; x = pow(x2, (p + 3) // 8, p)
        if (x * x - x2) % p: x = x * pow(2, (p - 1) // 4, p) % p
        if y >= p or (x * x - x2) % p or (x == 0 and odd): raise ValueError("not a point")
        if x & 1 != odd: x = p - x
        return x, y, 1, x * y % p
    try:
        key, sig = bytes.fromhex(key or KEY), bytes.fromhex(sig.strip()); s = int.from_bytes(sig[32:], "little")
        if len(sig) != 64 or len(key) != 32 or s >= q: return False
        g = 4 * pow(5, -1, p) % p; h = int.from_bytes(hashlib.sha512(sig[:32] + key + text).digest(), "little") % q
        a, b = mul(s, point(g.to_bytes(32, "little"))), add(point(sig[:32]), mul(h, point(key)))
        return (a[0] * b[2] - b[0] * a[2]) % p == 0 and (a[1] * b[2] - b[1] * a[2]) % p == 0
    except ValueError: return False


def number(v): return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def feed(): return os.environ.get("GEM_FEED") or state().get("feed") or "https://github.com/tellaboutme/dota-gem/releases/latest/download/gem.json"


def fetch(url, to=None, tell=None):
    if not url.startswith(("https://", "http://127.0.0.1:")): raise ValueError("only https")
    for n in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "dota-gem"}), timeout=30) as r:
                if not to: return r.read(4 << 20)
                with open(to, "wb") as f:
                    while b := r.read(1 << 18):
                        f.write(b)
                        if tell: tell(len(b))
                return
        except OSError as e:
            if n == 2 or getattr(e, "code", 0) == 404: raise
            time.sleep(2 + 4 * n)


def latest():
    """The newest version's list, or an error. Nothing in it is believed before its signature is right."""
    text = fetch(feed())
    if not signed(text, fetch(feed() + ".sig").decode("ascii", "replace")): raise ValueError("the signature is wrong")
    m = json.loads(text); assert all(re.fullmatch(r"[a-z]+", p["name"]) and re.fullmatch(r"[0-9a-f]{64}", p["sha256"]) for p in m["packs"]) and {"runtime", "code", "data", "dota", "fonts", "lowpoly"} == set(packs(m)), "no version for " + OS
    return m


def get(m, tell=lambda done, all_: None):
    """Fetches the packs that are not here yet; most updates change only one or two."""
    os.makedirs(PACKS, exist_ok=True); here = packs(m); todo = [p for p in m["packs"] if p["name"] in here and here[p["name"]].endswith("-" + p["sha256"][:12]) and p["os"] in ("", OS, OS.split("-")[0]) and not os.path.isdir(here[p["name"]])]
    size, done = sum(p["size"] for p in todo) or 1, 0
    if shutil.disk_usage(PACKS).free < 6 * size: raise OSError("Мало места на диске: нужно ещё %d МБ" % (6 * size >> 20))
    def more(n): nonlocal done; done += n; tell(done, size)
    for p in todo:
        at = here[p["name"]]; f = at + ".part"; fetch(p["url"], f, more)
        with open(f, "rb") as b: right = hashlib.file_digest(b, "sha256").hexdigest() == p["sha256"]
        if not right: os.remove(f); raise ValueError(p["name"] + ": the file is damaged")
        shutil.rmtree(at + ".new", ignore_errors=True)
        with tarfile.open(f) as z: z.extractall(at + ".new", filter="data")
        os.replace(at + ".new", at); os.remove(f)
    tell(size, size); return len(todo)


def news(**k):
    d = {**load(NEWS), **k}; save(NEWS, d); return d


def look():
    """Is there a newer version, and does it suit the Dota that is here?"""
    m = latest(); have = load(LIST)["version"]; new = number(m["version"]) > number(have) and m["version"] != state().get("bad")
    if new and (off := fits(tools(), m["made"])) and state().get("fits"): log("version", m["version"], "is for another Dota:", len(off)); new = False      # Steam has not updated the game here yet
    d = load(NEWS)
    if not new: news(have=have, new="", state="")
    elif d.get("new") != m["version"] or d.get("state") not in ("load", "ready"): news(have=have, new=m["version"], state="new", pc=0, notes=m.get("notes", {}))
    return m if new else None


def bring():
    """The player pressed the button: fetches the version and leaves it ready. It is put in while Dota is closed."""
    try:
        m = latest(); assert number(m["version"]) > number(load(LIST)["version"]), "not newer"; news(new=m["version"], state="load", pc=0); last = [0]
        def tell(a, b):
            if (n := a * 100 // b) >= last[0] + 2: last[0] = n; news(pc=min(99, n))
        n = get(m, tell); save(LIST + ".next", m); news(state="ready", pc=100); log("fetched", m["version"], n, "packs")
    except Exception as e: log("update:", repr(e)); news(state="fail", pc=0)


def swap_in(m, before=None):
    """The list of the version in use. before: the one to go back to if this is cut short, see mend()."""
    if before: save(LIST + ".old", before)
    save(LIST, m)


def back(old):
    """The version before, with the looks and settings it had."""
    save(LIST, old)
    for f in glob.glob(glob.escape(os.path.join(ROOT, "before")) + "/*.json"): shutil.copy2(f, os.path.join(HOME, ".local", "share", "d2-overplus"))
    try: install()
    except (Exception, SystemExit) as e: log("back:", repr(e))
    drop(LIST + ".old")


def mend():
    """At the start: the computer was switched off in the middle of switch(), or of a download."""
    old = load(LIST + ".old")
    if old and os.path.basename(packs(old)["code"]) == os.path.basename(CODE): log("an update was cut short"); back(old); news(have=old["version"], state="new", pc=0)
    drop(LIST + ".old"); s = load(NEWS).get("state")
    if s == "load" or s == "ready" and not os.path.exists(LIST + ".next"): news(state="new", pc=0)


def switch():
    """The fetched version is tried while this one still watches: it goes into Dota, its services start and have to answer. Otherwise everything is as before. True: the new one takes over."""
    m = load(LIST + ".next"); old = load(LIST); drop(LIST + ".next"); d = packs(m)
    if not m or number(m["version"]) <= number(old["version"]) or not all(map(os.path.isdir, d.values())): news(state="fail"); return False
    keep = os.path.join(ROOT, "before"); shutil.rmtree(keep, ignore_errors=True); os.makedirs(keep)
    for f in glob.glob(glob.escape(os.path.join(HOME, ".local", "share", "d2-overplus")) + "/*.json"):
        if os.path.getsize(f) < 1 << 20: shutil.copy2(f, keep)      # the player's looks and settings, if the new version spoils them
    swap_in(m, old); p = None
    try: p = subprocess.Popen([*python(m), os.path.join(d["code"], "gem.py"), "check"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "GEM_ROOT": ROOT, "GEM_USER": REAL}, **(QUIET or {"start_new_session": True})); r = p.wait(240)
    except (OSError, subprocess.TimeoutExpired) as e:
        r = repr(e)
        if p: subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, **QUIET) if WIN else os.killpg(p.pid, 9)      # with the services it has started
    if r == 0:
        launcher(); drop(LIST + ".old"); state(bad=None); news(have=m["version"], new="", state="", pc=0); keepers = {*d.values(), *packs(old).values()}
        for x in glob.glob(glob.escape(PACKS) + "/*"):
            if x not in keepers: shutil.rmtree(x, ignore_errors=True) if os.path.isdir(x) else drop(x)
        log("now", m["version"]); return True
    log(m["version"], "did not start here, back to", old["version"], r); state(bad=m["version"]); back(old); news(have=old["version"], new="", state="fail", pc=0); return False


def check():
    """Run by the version before this one, see switch()."""
    install(); up = {}; os.makedirs(LOGS, exist_ok=True); e = env()
    try:
        for i, cmd in enumerate(SERVICES): up[i] = go(cmd, "check", e)
        late = time.time() + 90
        while len(busy()) < len(PORTS):
            if time.time() > late or any(p.poll() is not None for p in up.values()): raise SystemExit(f"services: {[p.poll() for p in up.values()]}, answered: {busy()}")
            time.sleep(1)
        if any(p.poll() is not None for p in up.values()): raise SystemExit("a service has ended")
    finally: end(up)


def update():
    """The same from the terminal."""
    if not (m := look()): return print("Стоит последняя версия:", load(LIST)["version"])
    print("Версия", m["version"] + ":", m.get("notes", {}).get("ru", "")); open(GO, "w").close(); print("Скачаю и поставлю, когда Дота будет закрыта.")


def setup():
    """The first installation, and an installation over an old one: the installer has brought only Python and this file."""
    if running(): raise SystemExit("Сначала закрой Доту.")
    find(); before_gem(); stop()
    try: fresh()
    except BaseException:
        if os.path.exists(os.path.join(ROOT, "entry")) and not busy(): agent(True)      # what was installed before goes on working
        raise


def fresh():
    if b := busy(): raise SystemExit(f"Порты {', '.join(map(str, b))} заняты другой программой (может быть, Gem уже запущен из исходников).")
    state(feed=os.environ.get("GEM_FEED")); print("Проверяю новую версию…", flush=True); m = latest(); last = [-10]
    def tell(a, b):
        if (n := a * 100 // b) >= last[0] + 10: last[0] = n; print(f"Скачиваю: {n}% из {b >> 20} МБ", flush=True)
    get(m, tell); drop(LIST + ".next"); drop(LIST + ".old"); save(LIST, m); news(have=m["version"], new="", state="", pc=0, notes={}); print("Ставлю в Доту…", flush=True)
    r = subprocess.run([*python(window=True), os.path.join(packs()["code"], "gem.py"), "install"], env={**os.environ, "GEM_ROOT": ROOT, "GEM_USER": REAL}).returncode
    if r not in (0, 3): sys.exit(1)
    launcher(); state(bad=None); through = without_steam(lambda: options(True), "вписываю параметры запуска"); agent(True)
    print("\nГотово, версия", m["version"] + ". Запускай Доту в Steam как обычно: панель открывается на клавишу", "] (ъ)" if MAC else "Insert", "или кнопкой Gem.")
    if not through: print("Параметры запуска пока не вписались: закрой Steam на минуту, они впишутся сами. Если Дота здесь ни разу не запускалась, запусти её один раз.")
    print("Картинки скинов готовятся ещё несколько минут.")


# ---- the program that is always there ----

def go(cmd, name, e):
    p = os.path.join(LOGS, name + ".log"); big = os.path.exists(p) and os.path.getsize(p) > 5e6
    with open(p, "w" if big else "a") as out: return subprocess.Popen([*(["nice", "-n", "5"] if POSIX else []), *python(), os.path.join(CODE, *cmd[0].split("/")), *cmd[1:]], env=e, stdout=out, stderr=out, cwd=ROOT, **({"creationflags": HIDE | 0x4000} if WIN else {}))      # 0x4000: below normal, the game goes first


def end(up):
    for p in up.values():
        if p.poll() is None: p.terminate()
    for p in up.values():
        try: p.wait(10)
        except subprocess.TimeoutExpired: p.kill()


def alone():
    """Only one of us may run. The one that hands over to this one needs a moment to end."""
    for _ in range(30):
        if POSIX:
            import fcntl
            f = open(os.path.join(ROOT, "lock"), "w")
            try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return f
            except OSError: f.close()
        else:
            k = ctypes.WinDLL("kernel32", use_last_error=True); h = k.CreateMutexW(None, False, "Gem-run")      # held until this process ends
            if ctypes.get_last_error() != 183: return h
            k.CloseHandle(h)
        time.sleep(1)


def run():
    lock = alone()
    if not lock: return
    if POSIX:
        try: os.setpgid(0, 0)                                       # stop() ends the whole group
        except OSError: pass
        import signal; signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    with open(PID, "w") as f: f.write(str(os.getpid()))
    os.makedirs(LOGS, exist_ok=True); mend(); log("start", load(LIST)["version"]); sk = tools(); up = {}
    try:
        while True:
            try: over = look_after(sk, up); break
            except OSError as e: log("once more:", repr(e)); time.sleep(5)      # an antivirus that holds a file must not end this program
    finally: end(up)                                                 # without this process nobody would stop them: an update could not replace their files
    if over:
        if os.environ.get("GEM_KEPT"): sys.exit(75)                  # launchd or systemd starts the launcher again, and that is the new version
        agent(True)


def look_after(sk, up):
    due, tried, e = [time.time() + 120, time.time() + 900], [0.0] * len(SERVICES), env(); job, queue = None, [["panel/skins.py", "update"]] if stale(sk) else []; ask, work, asked, slow = time.time() + 45, None, None, 0
    while True:
        for i, cmd in enumerate(SERVICES):
            if (i not in up or up[i].poll() is not None) and time.time() - tried[i] > 10:
                if i in up: log(cmd[0], "ended with", up[i].returncode)
                tried[i] = time.time(); up[i] = go(cmd, cmd[0].split("/")[1][:-3], e)
        for i, (every, cmds) in enumerate(JOBS):
            if time.time() > due[i]: due[i] = time.time() + every; queue += cmds
        if queue and (job is None or job.poll() is not None): job = up["job"] = go(queue.pop(0), "jobs", e)
        out = places()[2]
        if os.path.isdir(out): sk.swap(out)
        if (now := stamp()) and state().get("stamp") != now:       # Dota was updated
            time.sleep(60); log("Dota was updated")               # Steam is still writing
            try: ok = put(sk)
            except Exception as x: log("not yet:", repr(x)); continue      # a half-written archive: once more in a minute
            ask = 0; queue.append(["panel/skins.py", "update"])
            if not ok: threading.Thread(target=say, args=("Дота обновилась, и её меню изменилось. Панели пока выключены, чтобы ничего не сломать. Когда выйдет новая версия Gem, я спрошу, ставить ли её.",), daemon=True).start()
        now_and_then = time.time() > slow                          # asking the system for its programs costs time that the game needs
        if now_and_then: slow = time.time() + 20; options(True)      # also for an account that has come later
        idle = work is None or not work.is_alive()
        if os.path.exists(GO) and idle:
            with open(GO) as f: only = f.read() == "look"
            os.remove(GO)
            if only: ask = 0; news(state="")
            else: work = threading.Thread(target=bring, daemon=True); work.start()
        elif time.time() > ask and idle and load(NEWS).get("state") != "ready":
            ask = time.time() + (21600 if state().get("fits") else 600)      # without the panels in the game every hour counts
            try: m = look()
            except Exception as x: m = None; log("no news:", repr(x))
            if m and not state().get("fits") and asked != m["version"] and not fits(sk, m["made"]):      # the panel with the button is switched off: ask outside of the game
                asked = m["version"]; threading.Thread(target=lambda v=m["version"]: say(f"Вышла версия Gem {v} для новой Доты. Поставить?", True) and open(GO, "w").close(), daemon=True).start()
        elif os.path.exists(LIST + ".next") and idle and now_and_then and not running():
            end(up); up.clear(); job = None
            if switch(): return True
            tried = [0.0] * len(SERVICES)
        time.sleep(1)


def stale(sk):
    try: 
        with open(sk.CATALOG) as f: return json.load(f).get("sig") != sk.signature() or not os.path.exists(sk.PICS + "/index.json")
    except (OSError, ValueError): return True


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "run"
    try: print("Gem", flush=True)
    except (OSError, ValueError): sys.stdout = sys.stderr = open(os.devnull, "w")      # started without a terminal
    try:
        r = {"setup": setup, "install": install, "check": check, "run": run, "start": start, "restart": restart, "update": update, "stop": stop, "uninstall": uninstall}[what]()
        if what == "install" and not r: say("Gem установлен, но твоя версия Доты другая: панели в игре пока выключены.\nОбнови Доту в Steam. Если она свежая, подожди новую версию Gem: он сам о ней скажет."); sys.exit(3)
    except (SystemExit, Exception) as e:
        if isinstance(e, SystemExit) and (e.code is None or isinstance(e.code, int)): raise
        import traceback; log(what, "failed:", repr(e), "" if isinstance(e, SystemExit) else traceback.format_exc()[-1500:])
        if what not in ("run", "check"): say(str(e) if isinstance(e, SystemExit) else f"Ошибка: {e!r}\nПодробности: {LOGS}")
        sys.exit(1)
