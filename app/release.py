#!/usr/bin/env python3
"""Makes a release of Gem from the sources and Dota on this computer (Linux). Dota may run.
release.py build              packs for all systems into ~/.cache/dota-gem/out; nothing leaves the computer
release.py publish 1.2.0 "что нового" "what is new" [--test]      puts them on GitHub; --test: as a pre-release that nobody is offered
release.py patched            after an update of Dota: builds, runs the tests and tells the owner; never publishes
Needs in ~/.cache/dota-gem: Pythons and wheels (linux, mac, dl, wheels), NSIS and a wine folder for the Windows installer; Minify where panel/install.sh expects it."""
import ast, glob, hashlib, io, json, os, re, shutil, subprocess, sys, tarfile, time, urllib.request, zipfile

HERE = os.path.dirname(os.path.realpath(__file__)); TOP = os.path.dirname(HERE); H = os.path.expanduser("~"); SHARE, B = H + "/.local/share", os.environ.get("GEM_BUILD") or H + "/.cache/dota-gem"
OUT, DIST, GAME, APP = B + "/tree", B + "/out", SHARE + "/Steam/steamapps/common/dota 2 beta/game", SHARE + "/minify/current/app"
REPO = "tellaboutme/dota-gem"; SECRET = H + "/.config/dota-gem/release.key"
sys.path[:0] = [TOP + "/panel", HERE]
CODE = {"panel": "backdrop data gems hw lowpoly party refit render roles_model serve skins stratz_players theme_css themes view", "shop": "answers d2pt_shop pros stratz", "draft": "bulk draft dumps matrix sync"}
STORE = {"panel": "d2-overplus", "shop": "d2pt-shop", "draft": "d2pt-grids"}      # the folders of their data in ~/.local/share
DATA = ["d2pt-shop/constants", "d2pt-shop/icons", "d2pt-shop/itembuilds-valve", "d2pt-shop/answers.json", "d2pt-shop/neutrals.json", "d2pt-grids/matrix.json", "d2pt-grids/tiers.json",
        "d2-overplus/medals", "d2-overplus/heroes", "d2-overplus/items", "d2-overplus/skins-catalog.json", "d2-overplus/skins-masks.bin"]
FONTS = ["/usr/share/fonts/TTF/Rubik[wght].ttf", *(f"/usr/share/fonts/noto/NotoSans-{w}.ttf" for w in ("Regular", "Medium", "Bold")), *(f"/usr/share/fonts/noto/NotoSans{x}.ttf" for x in ("Math-Regular", "Symbols-Medium", "Symbols2-Regular", "Arabic-Medium", "Hebrew-Medium", "Devanagari-Medium", "Thai-Medium")), "/usr/share/fonts/inter/InterVariable.ttf"]
MODS = {"panel/mod/Gem", "shop/mod/D2PT Shop", "draft/mod/D2PT Draft"}


def run(cmd, **k): return subprocess.run(cmd, check=True, **k)


def change(path, *pairs):
    s = open(path).read()
    for a, b in pairs: assert s.count(a) == 1, (path, a); s = s.replace(a, b)
    open(path, "w").write(s)


def package(mac):
    """Only our three mods, compiled. Our Minify settings hold other people's mods too, so this is done in a copy, which writes into a stand-in for the game's folder: the real one is read-only for it, so Dota may run."""
    M = B + "/mf" + "-mac" * mac; shutil.rmtree(M, ignore_errors=True); os.makedirs(M); L = B + "/lib" + "-mac" * mac; shutil.rmtree(L, ignore_errors=True)
    run(["cp", "-a", "--reflink=auto", *[p for p in glob.glob(APP + "/*") if not re.search(r"/(mods|cache|logs|backup|vpk_build|minify_debug[^/]*)$", p)], M])
    for d in ("mods", "logs", "cache"): os.makedirs(f"{M}/{d}")
    shutil.copytree(APP + "/mods/#base", M + "/mods/#base")
    for m in MODS: shutil.copytree(f"{TOP}/{m}", f"{M}/mods/{os.path.basename(m)}")
    if mac: change(M + "/mods/Gem/files_uncompiled/panorama/scripts/d2_overplus.js", ('["INS",', '["]",'), ('["insert",', '["rbracket",'))      # a Mac keyboard has no Insert
    shutil.rmtree(M + "/config/rescomproot/content/dota_addons/minify/panorama", ignore_errors=True)
    json.dump({"#base": False, **{os.path.basename(m): True for m in MODS}}, open(M + "/config/mods.json", "w"))
    game = L + "/steamapps/common/dota 2 beta/game"; made = game + "/dota_dutch"; os.makedirs(made)
    for p in glob.glob(GAME + "/*"):
        if not os.path.basename(p).startswith("dota_dutch"): os.symlink(p, f"{game}/{os.path.basename(p)}")
    for p in glob.glob(SHARE + "/Steam/steamapps/*570*.acf"): shutil.copy(p, L + "/steamapps")
    c = M + "/config/minify_config.json"; s = json.load(open(c)); s.update(output_path=made, steam_library=L); json.dump(s, open(c, "w"), indent=2)
    real = GAME + "/dota_dutch/pak66_dir.vpk"; was = os.stat(real)
    r = subprocess.run(["bwrap", "--ro-bind", "/", "/", "--bind", B, B, "--tmpfs", "/tmp", "--dev", "/dev", "--unshare-pid", "--proc", "/proc", "--chdir", M, "./Minify", "patch"], capture_output=True, text=True, timeout=110)
    assert os.stat(real).st_mtime_ns == was.st_mtime_ns, "Minify wrote into the real game"
    if "Patch successful" not in r.stdout: sys.exit(r.stdout[-1500:])
    pak = f"{OUT}/dota-mac" if mac else f"{OUT}/dota"; os.makedirs(pak)
    for p in glob.glob(made + "/pak66*"): shutil.move(p, pak)
    import skins
    own = skins.Pak(pak + "/pak66_dir.vpk"); game = skins.Pak(GAME + "/dota/pak01_dir.vpk", own.index.__contains__)
    assert len(own.index) < 40 and all(p.startswith(("panorama/", "minify_", "steam.inf")) for p in own.index), "somebody else's files are in the package"
    json.dump({p: game.index[p][4] for p in sorted(own.index) if p in game}, open(pak + "/made-from.json", "w"), indent=1)
    shutil.copy(GAME + "/dota/cfg/gamestate_integration/gamestate_integration_d2pt_draft.cfg", pak + "/gsi.cfg")


def wheels(src, to):
    for w in glob.glob(src + "/*.whl"): zipfile.ZipFile(w).extractall(to)
    for d in ("numpy/tests", "numpy/*/tests", "numpy/f2py", "numpy/_core/include", "numpy/_core/lib"):
        for x in glob.glob(f"{to}/{d}"): shutil.rmtree(x)


def code():
    """Our programs. Paths of this computer become the places that gem.py names."""
    for d, names in CODE.items():
        os.makedirs(f"{OUT}/code/{d}")
        for n in names.split():
            s = open(f"{TOP}/{d}/{n}.py").read()
            s = s.replace('os.path.expanduser("~/.local/share/Steam/steamapps/common/dota 2 beta', 'os.path.expandvars("$GEM_DOTA').replace('os.path.expanduser("~/.local/share/Steam/userdata', 'os.path.expandvars("$GEM_STEAM_DIR/userdata')
            s = s.replace('"/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"', 'os.path.expandvars("$GEM_CJK")'); s = re.sub(r'(f?)"/usr/share/fonts/[^"]*/([^/"]+)"', r'os.path.expandvars(\1"$GEM_FONTS/\2")', s)
            assert "share/Steam" not in s and "/usr/share" not in s, n; compile(s, n, "exec"); open(f"{OUT}/code/{d}/{n}.py", "w").write(s)
    shutil.copy(TOP + "/draft/draft.html", OUT + "/code/draft"); [shutil.copy(p, OUT + "/code/panel") for p in glob.glob(TOP + "/panel/*.json")]; shutil.copytree(TOP + "/panel/assets", OUT + "/code/panel/assets")
    shutil.copy(HERE + "/gem.py", OUT + "/code"); change(OUT + "/code/gem.py", ("@KEY@", open(HERE + "/release.pub").read().strip()))


def fonts():
    os.makedirs(OUT + "/fonts")
    for f in FONTS: shutil.copy(f, OUT + "/fonts")
    shutil.copytree(SHARE + "/fonts/gem", OUT + "/fonts/game", ignore=shutil.ignore_patterns("made*"))


def rest():
    ai = os.path.expanduser("~/data/ai")      # masks of the icons that a patch has brought; without them an icon is whole, only tinted
    if os.path.exists(ai + "/venv/bin/python"): run([ai + "/venv/bin/python", TOP + "/panel/masks.py"], env={**os.environ, "HF_HUB_CACHE": ai + "/hf"})
    for d in DATA:
        s, t = f"{SHARE}/{d}", f"{OUT}/data/.local/share/{d}"; os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copytree(s, t) if os.path.isdir(s) else shutil.copy2(s, t)
    b = OUT + "/data/.local/share/minify/current/app/_internal/bin/blank-files"; os.makedirs(b); shutil.copy2(APP + "/_internal/bin/blank-files/blank.vpcf_c", b)
    fonts()
    # the LowPoly map goes along already made; the other side only checks that its Dota has the same map
    made = SHARE + "/d2-overplus/lowpoly.vpk"; run([TOP + "/lowpoly/.venv/bin/python", TOP + "/lowpoly/tools/make.py", made]); os.makedirs(OUT + "/lowpoly"); shutil.copy(made, OUT + "/lowpoly"); shutil.copy(SHARE + "/d2-lowpoly-map/made of", OUT + "/lowpoly/lowpoly.of")


SPARE = ("test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip", "pydoc_data", "lib2to3")


def runtime():
    """Python with numpy and Pillow for each system, as their makers publish them."""
    for a, src, w in (("linux-x86_64", "linux/cpython-*-x86_64-*.tar.gz", "linux/w"), ("macos-arm64", "mac/cpython-*-aarch64-*.tar.gz", "mac/w-arm64"), ("macos-x86_64", "mac/cpython-*-x86_64-*.tar.gz", "mac/w-x86_64")):
        t = f"{OUT}/runtime-{a}"; tarfile.open(glob.glob(f"{B}/{src}")[0]).extractall(t + ".t", filter="tar"); os.rename(t + ".t/python", t); os.rmdir(t + ".t"); lib = t + "/lib/python3.14"; wheels(f"{B}/{w}", lib + "/site-packages")
        for x in (t + "/include", t + "/share", *(f"{lib}/{x}" for x in SPARE), *glob.glob(t + "/lib/tcl*"), *glob.glob(t + "/lib/tk*"), *glob.glob(t + "/lib/libtcl*"), *glob.glob(t + "/lib/libtk*"), *glob.glob(lib + "/lib-dynload/_tkinter*"), *glob.glob(lib + "/site-packages/pip*")):
            shutil.rmtree(x) if os.path.isdir(x) and not os.path.islink(x) else os.path.lexists(x) and os.remove(x)
    t = OUT + "/runtime-windows-x86_64"; zipfile.ZipFile(sorted(glob.glob(B + "/dl/python-*-embed-amd64.zip"))[-1]).extractall(t); wheels(B + "/wheels", t + "/Lib/site-packages")
    with open(glob.glob(t + "/python3*._pth")[0], "a") as f: f.write("\nLib\\site-packages\nimport site\n")
    with open(t + "/Lib/site-packages/gem.pth", "w") as f: f.write('import os, sys; sys.path[:0] = [p for p in os.environ.get("GEM_PATH", "").split(os.pathsep) if p]\n')      # this Python does not look in the folder of the program it runs


MADE = {"cache.db", "settings.json", "skins.json", "state.json", "bar.json", "gem.json", "stratz.token", "rank.json"}      # made there, or mine: never sent


def whole():
    """Everything our programs import, and every file they name that stands beside them or in our data folders, has come along."""
    lost = []
    for d in CODE:
        at, new = f"{TOP}/{d}", f"{OUT}/code/{d}"
        for f in glob.glob(new + "/*.py"):
            t = ast.parse(open(f).read()); names = {a.name for n in ast.walk(t) if isinstance(n, ast.Import) for a in n.names} | {n.module for n in ast.walk(t) if isinstance(n, ast.ImportFrom)}
            lost += [f"{d}/{os.path.basename(f)} imports {n}" for n in names if n and any(os.path.exists(f"{TOP}/{x}/{n}.py") for x in CODE) and not any(os.path.exists(f"{OUT}/code/{x}/{n}.py") for x in CODE)]
            for s in {n.value for n in ast.walk(t) if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.search(r"\w\.(json|npz|npy|png|bin|so|pyd|dll|vpcf_c|html)$", n.value)}:
                s = s.removeprefix("~").lstrip("/")
                for a, b in ((at, new), (H, OUT + "/data"), *((f"{SHARE}/{x}", f"{OUT}/data/.local/share/{x}") for x in (STORE[d], "d2pt-shop/constants"))):
                    if os.path.basename(s) not in MADE and os.path.isfile(f"{a}/{s}") and not os.path.exists(f"{b}/{s}"): lost.append(f"{d}/{os.path.basename(f)} reads {a}/{s}")
    os.environ.update(GEM_FONTS=OUT + "/fonts", GEM_CJK=""); src = open(OUT + "/code/panel/render.py").read(); names = re.search(r"^FALLBACK = .*$", src, re.M)[0] + "\n" + re.search(r"^FONTS = .*$", src, re.M)[0]; v = {"os": os}; exec(names, v)
    lost += ["font " + f for f in (*v["FALLBACK"], *v["FONTS"]) if f and "%s" not in f and not os.path.isfile(f)]
    assert not lost, "not in the build: " + "; ".join(lost)


def private():
    """Nothing of mine may leave this computer: accounts, names, the token, paths."""
    me = {os.path.basename(p) for p in glob.glob(SHARE + "/Steam/userdata/[1-9]*")}; bad = [H, os.path.basename(H) + "@", *me, *(str(int(m) + 76561197960265728) for m in me)]
    t = H + "/.config/d2-overplus/stratz.token"; bad += [open(SECRET).read().strip()]; bad += [open(t).read().strip()] if os.path.exists(t) else []
    for d, _, fs in os.walk(OUT):
        for f in fs:
            p = os.path.join(d, f); assert not re.search(r"\.token|\.db$|\.log|events|skins\.json$|settings\.json$|state\.json$", f) or "/tree/runtime-" in p, p
            if not "/tree/runtime-" in p:
                b = open(p, "rb").read()
                for x in bad: assert x.encode() not in b, (p, "holds something private")


def pack(name, sort, keep_time=False):
    """One folder as an archive that comes out the same as long as its contents are the same: only then does an update leave it out. (its sum, its path)"""
    src, new = f"{OUT}/{name}", f"{DIST}/{name}.{sort}"
    def fix(i):
        i.uid = i.gid = 0; i.uname = i.gname = ""; i.mode = 0o755 if i.mode & 0o100 or i.isdir() else 0o644
        i.mtime = int(i.mtime) if keep_time and i.isfile() else 1_000_000_000; return i
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as z:
        for d, ds, fs in os.walk(src):
            ds[:] = sorted(x for x in ds if x != "__pycache__")
            for f in sorted(fs + [x for x in ds if os.path.islink(f"{d}/{x}")]): z.add(f"{d}/{f}", os.path.relpath(f"{d}/{f}", src), recursive=False, filter=fix)
            ds[:] = [x for x in ds if not os.path.islink(f"{d}/{x}")]
    r = subprocess.run(["gzip", "-9n"] if sort == "tgz" else ["xz", "-6", "-T0", "--block-size=33554432"], input=raw.getvalue(), capture_output=True, check=True).stdout      # tgz: what install.sh itself unpacks, xz is not everywhere
    open(new, "wb").write(r); return hashlib.sha256(r).hexdigest(), new


def build():
    import concurrent.futures as cf
    t = time.time(); shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT); shutil.rmtree(DIST, ignore_errors=True); os.makedirs(DIST)
    for c in ("panel/gen_mod.py", "shop/gen_tables.py", "draft/gen_draft.py"): run([sys.executable, f"{TOP}/{c}"], stdout=subprocess.DEVNULL)
    run(["node", TOP + "/panel/test/undeclared.js", *(f for m in MODS for f in glob.glob(f"{TOP}/{m}/**/*.js", recursive=True))], stdout=subprocess.DEVNULL)      # one such name stops a whole mod in the game
    with cf.ThreadPoolExecutor(4) as x:
        for f in [x.submit(package, False), x.submit(package, True), x.submit(rest), x.submit(runtime)]: f.result()
    code(); whole(); private(); print("made", round(time.time() - t), "s")
    want = [(n, "tgz" if n == "code" or n.startswith("runtime-") else "txz", n == "data") for n in sorted(os.listdir(OUT))]
    with cf.ThreadPoolExecutor(3) as x: done = dict(zip([w[0] for w in want], x.map(lambda w: pack(*w), want)))
    json.dump({"dota": json.load(open(OUT + "/dota/made-from.json")), "packs": {n: [s, os.path.basename(p), os.path.getsize(p)] for n, (s, p) in done.items()}, "sources": sources()}, open(DIST + "/build.json", "w"), indent=1)
    for n, (s, p) in done.items(): print(f"{n:22} {os.path.getsize(p) / 1e6:6.1f} MB  {s[:12]}")
    print("all", round(time.time() - t), "s")


def sources():
    """What a build was made from, so that publish does not send an old one."""
    h = hashlib.sha256()
    for p in sorted(f for d in (*(f"{TOP}/{x}/*.py" for x in ("panel", "shop", "draft")), TOP + "/panel/*.json", *(f"{TOP}/{m}/**" for m in ("panel/mod-src", "shop/src", "draft/mod-src")), HERE + "/gem.py", HERE + "/release.pub", TOP + "/draft/draft.html", TOP + "/panel/assets/**", *(f"{TOP}/lowpoly/{x}" for x in ("tools/*.py", "data/*", "shapes/*"))) for f in glob.glob(d, recursive=True) if os.path.isfile(f)): h.update(p[len(TOP):].encode() + open(p, "rb").read())
    s = os.stat(GAME + "/dota/pak01_dir.vpk"); return h.hexdigest() + f":{s.st_size}"


def sign(b):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    import gem; k = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(open(SECRET).read().strip())); s = k.sign(b).hex()
    assert gem.signed(b, s, open(HERE + "/release.pub").read().strip()), "release.pub is not the pair of the key"; return s


def listing(ver, notes, tag, old, base=None):
    """The list of packs of a version, one on a line: install.sh reads it with grep. What has not changed keeps its address in an older release."""
    b = json.load(open(DIST + "/build.json")); had = {p["sha256"]: p["url"] for p in old.get("packs", ())}; rows, send = [], []
    for n, (s, f, size) in b["packs"].items():
        name, _, os_ = n.partition("-"); url = had.get(s) or f"{base or f'https://github.com/{REPO}/releases/download/{tag}'}/{f}"
        if s not in had: send.append(f"{DIST}/{f}")
        for o in {"dota": ("windows", "linux"), "dota-mac": ("macos",)}.get(n, (os_,)): rows.append({"name": name, "os": o, "sha256": s, "size": size, "url": url})
    m = {"version": ver, "date": time.strftime("%Y-%m-%d"), "notes": notes}; j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    text = j(m)[:-1] + ',\n"made":' + j(b["dota"]) + ',\n"packs":[\n' + ",\n".join(map(j, rows)) + "\n]}\n"; json.loads(text); return text.encode(), send


def windows(m):
    """Gem-Setup.exe: Python and our code; the rest is fetched by gem.py setup, the same way as an update."""
    t = B + "/exe"; shutil.rmtree(t, ignore_errors=True); os.makedirs(t + "/packs")
    for p in json.loads(m)["packs"]:
        if p["name"] in ("code", "runtime") and p["os"] in ("", "windows-x86_64"): shutil.copytree(f"{OUT}/{p['name']}{'-' * bool(p['os'])}{p['os']}", f"{t}/packs/{p['name']}-{p['sha256'][:12]}", ignore=shutil.ignore_patterns("__pycache__")); open(f"{t}/{p['name']}.nsh", "w").write(f'!define {p["name"].upper()} "{p["name"]}-{p["sha256"][:12]}"\n')
    import render
    render.gem((209, 32, 106), 256).convert("RGBA").save(t + "/gem.ico", sizes=[(s, s) for s in (16, 32, 48, 128, 256)]); shutil.copy(HERE + "/gem.nsi", t)
    run(["wine", glob.glob(B + "/nsis/*/makensis.exe")[0], "/V2", "gem.nsi"], cwd=t, env={**os.environ, "WINEPREFIX": B + "/wine", "WINEDEBUG": "-all"}); return t + "/Gem-Setup.exe"


def live():
    try: return json.loads(urllib.request.urlopen(f"https://github.com/{REPO}/releases/latest/download/gem.json", timeout=30).read())
    except urllib.error.HTTPError as e:
        if e.code == 404: return {}
        raise


def publish(ver, ru, en, test=False):
    assert re.fullmatch(r"\d+\.\d+\.\d+", ver), "a version is 1.2.3"
    if not os.path.exists(DIST + "/build.json") or json.load(open(DIST + "/build.json"))["sources"] != sources(): print("the build is old: making it again"); build()
    old, tag = live(), "v" + ver; num = lambda v: tuple(map(int, v.split("."))); assert not old or num(ver) > num(old["version"]), f"{old['version']} is already out"
    assert not subprocess.run(["git", "-C", TOP, "status", "--porcelain"], capture_output=True, text=True).stdout, "commit the changes first"
    run(["git", "-C", TOP, "push", "origin", "HEAD"])
    text, send = listing(ver, {"ru": ru, "en": en}, tag, old); open(DIST + "/gem.json", "wb").write(text); open(DIST + "/gem.json.sig", "w").write(sign(text)); exe = windows(text)
    run(["gh", "release", "create", tag, "-R", REPO, "--draft", "--title", "Gem " + ver, "--notes", f"{ru}\n\n{en}", "--target", subprocess.run(["git", "-C", TOP, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), *["--prerelease"] * test])
    run(["gh", "release", "upload", tag, *send, exe, DIST + "/gem.json.sig", DIST + "/gem.json", "-R", REPO, "--clobber"]); print("sent", len(send) + 3, "files", sum(map(os.path.getsize, (*send, exe))) >> 20, "MB", flush=True)      # gh sends several at a time
    run(["gh", "release", "edit", tag, "-R", REPO, "--draft=false", *([] if test else ["--latest"])]); print("out:", tag)      # seen by the others only now, with all its files


def patched():
    """A new Dota: is a new version needed at all, and does it build and pass?"""
    import gem, skins
    for n in range(5):                                             # just after a release GitHub may say that there is none
        if old := live(): break
        time.sleep(60)
    else: raise SystemExit("no release to compare with")
    pak = skins.Pak(GAME + "/dota/pak01_dir.vpk", old.get("made", {}).__contains__)
    if all(p in pak and pak.index[p][4] == c for p, c in old["made"].items()): return print("the released version suits this Dota")
    tell = lambda head, text: subprocess.run(["notify-send", "-a", "Gem", "-u", "critical", head, text])
    try: build(); run(["bash", TOP + "/panel/test/run.sh"], timeout=600)
    except Exception as e: tell("Gem: сборка под новую Доту не удалась", repr(e)[:200]); raise
    v = old.get("version", "1.0.0").split("."); v[2] = str(int(v[2]) + 1)
    tell("Gem: версия под новую Доту готова", f"Тесты прошли. Выпустить: cd ~/Projects/dota-gem && app/release.py publish {'.'.join(v)} \"Обновление под новую Доту\" \"Update for the new Dota\"")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--test"]
    {"build": build, "patched": patched, "publish": lambda: publish(*a[1:4], test="--test" in sys.argv)}[a[0] if a else "build"]()
