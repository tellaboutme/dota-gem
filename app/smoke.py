#!/usr/bin/env python3
"""The whole life of an installation on a made-up Steam: install, answer, update by the button, remove without a trace. For any system; .github/workflows/check.yml runs it on all of them.
smoke.py <address of gem.json> <installer: install.sh or Gem-Setup.exe>"""
import glob, json, os, shutil, struct, subprocess, sys, tempfile, time, urllib.error, urllib.request

FEED, HOW = sys.argv[1], os.path.abspath(sys.argv[2]); WIN, MAC = os.name == "nt", sys.platform == "darwin"; T = tempfile.mkdtemp(prefix="gem smoke "); STEAM, LIB = T + "/Steam", T + "/Игры и ещё"      # a space and Cyrillic: players have both
HOME = os.path.expanduser("~"); ROOT = os.path.join(os.environ["LOCALAPPDATA"], "Gem") if WIN else HOME + "/Library/Application Support/Gem" if MAC else (os.environ.get("XDG_DATA_HOME") or HOME + "/.local/share") + "/dota-gem"
DOTA = LIB + "/steamapps/common/dota 2 beta"; CONF = STEAM + "/userdata/4000000000/config/localconfig.vdf"
read = lambda p: json.load(open(p, encoding="utf-8")); made = json.loads(urllib.request.urlopen(FEED).read())


def vpk(path, files):
    """files: path -> bytes, or the bare sum of a file that only has to be in the list."""
    import zlib; tree, data, by = b"", b"", {}
    for p, v in files.items(): d, _, n = p.rpartition("/"); n, _, e = n.rpartition("."); by.setdefault(e, {}).setdefault(d or " ", {})[n] = v
    for e, ds in by.items():
        tree += e.encode() + b"\0"
        for d, ns in ds.items():
            tree += d.encode() + b"\0"
            for n, v in ns.items():
                crc, body = (v, b"") if isinstance(v, int) else (zlib.crc32(v), v); tree += n.encode() + b"\0" + struct.pack("<IHHIIH", crc, 0, 0x7fff, len(data), len(body), 0xffff); data += body
            tree += b"\0"
        tree += b"\0"
    tree += b"\0"; os.makedirs(os.path.dirname(path), exist_ok=True); open(path, "wb").write(struct.pack("<IIIIIII", 0x55aa1234, 2, len(tree), len(data), 0, 0, 0) + tree + data)


def steam():
    for d in (STEAM + "/steamapps", LIB + "/steamapps", DOTA + "/game/dota/cfg", os.path.dirname(CONF), STEAM + "/userdata/4000000000/570"): os.makedirs(d)
    w = lambda p, s: open(p, "w", encoding="utf-8", newline="").write(s)
    w(STEAM + "/steamapps/libraryfolders.vdf", '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n\t"1"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n}\n' % tuple(os.path.normpath(x).replace("\\", "\\\\") for x in (STEAM, LIB)))
    w(LIB + "/steamapps/appmanifest_570.acf", '"AppState"\n{\n\t"appid"\t\t"570"\n\t"UserConfig"\n\t{\n\t\t"language"\t\t"english"\n\t}\n}\n')
    w(CONF, '"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n\t\t\t\t"apps"\n\t\t\t\t{\n\t\t\t\t\t"570"\n\t\t\t\t\t{\n\t\t\t\t\t\t"LastPlayed"\t\t"1"\n\t\t\t\t\t\t"LaunchOptions"\t\t"-novid -map \\"x\\""\n\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n')
    vpk(DOTA + "/game/dota/pak01_dir.vpk", {**made["made"], "resource/localization/dota_english.txt": b'"lang" { "Language" "English" }'})


def there(): return {os.path.relpath(p, DOTA) for p in glob.glob(DOTA + "/**", recursive=True) if os.path.isfile(p)}


def answers():
    n = 0
    for p in (27140, 27120, 27130):
        try: urllib.request.urlopen(f"http://127.0.0.1:{p}/", timeout=3).close(); n += 1
        except urllib.error.HTTPError: n += 1
        except OSError: pass
    return n


def wait(what, f, sec):
    t = time.time()
    while not f():
        if time.time() - t > sec or os.path.exists(ROOT + "/update.json") and '"fail"' in open(ROOT + "/update.json", encoding="utf-8").read(): raise SystemExit(f"NO: {what} after {sec} s\n" + logs())
        time.sleep(1)
    print(f"ok {what} ({time.time() - t:.0f} s)", flush=True)


def logs(): return "\n".join(f"--- {os.path.basename(p)}\n" + open(p, encoding="utf-8", errors="replace").read()[-2500:] for p in glob.glob(glob.escape(ROOT) + "/logs/*.log"))


def do(c, sec=420, **k):
    t = time.time(); r = subprocess.run(c, env={**os.environ, "GEM_STEAM": STEAM, "GEM_FEED": FEED, "GEM_QUIET": "1"}, timeout=sec, **k); print(f"{c[-1]}: exit {r.returncode} ({time.time() - t:.0f} s)", flush=True)
    if r.returncode: raise SystemExit("NO: exit code\n" + logs())


def gem(a):      # what the player's own computer starts: root/entry
    rt, code = open(ROOT + "/entry").read().split(); return [f"{ROOT}/packs/{rt}/python.exe" if WIN else f"{ROOT}/packs/{rt}/bin/python3", "-X", "utf8", f"{ROOT}/packs/{code}/gem.py", a]


assert not os.path.exists(ROOT), "Gem is installed here: this test would remove it"
steam(); before, conf = there(), open(CONF, newline="").read()
do([HOW, "/S"] if WIN else ["bash", HOW]); out = DOTA + "/game/dota_dutch/"
wait("the three services answer", lambda: answers() == 3, 60)
assert {"pak66_dir.vpk", "pak66_000.vpk", "pak67_dir.vpk"} <= set(os.listdir(out)), os.listdir(out)
assert '-novid -map \\"x\\" -language dutch -gamestateintegration"' in open(CONF).read(), open(CONF).read()
assert read(ROOT + "/state.json")["fits"] and read(ROOT + "/gem.json")["version"] == made["version"]; print("ok it is in Dota and in Steam's launch options")

# as if an older version stood here: its code is another pack, its number is lower
do(gem("stop")); m = read(ROOT + "/gem.json"); m["version"] = "0.0.1"; code = next(p for p in m["packs"] if p["name"] == "code"); now = f"{ROOT}/packs/code-{code['sha256'][:12]}"; code["sha256"] = "0" * 64
os.rename(now, ROOT + "/packs/code-" + "0" * 12); json.dump(m, open(ROOT + "/gem.json", "w")); rt = open(ROOT + "/entry").read().split()[0]; open(ROOT + "/entry", "w").write(f"{rt} code-{'0' * 12}\n")
run = subprocess.Popen(gem("run"), env={k: v for k, v in os.environ.items() if k != "GEM_KEPT"}, **({"creationflags": 0x208} if WIN else {"start_new_session": True})); wait("the old version runs", lambda: answers() == 3, 60)
open(ROOT + "/update.go", "w").write("look"); wait("it sees the new version", lambda: read(ROOT + "/update.json").get("state") == "new", 60)
open(ROOT + "/update.go", "w").close(); wait("the button brings it", lambda: read(ROOT + "/gem.json")["version"] == made["version"] and not read(ROOT + "/update.json").get("state") and os.path.isdir(now), 200)
wait("the new version has taken over", lambda: run.poll() is not None and answers() == 3 and "0" * 12 not in open(ROOT + "/entry").read(), 60)

if WIN: do([ROOT + "/uninstall.exe", "/S", "_?=" + ROOT.replace("/", "\\")])
else: do(["bash", HOW, "uninstall"])
wait("nothing answers", lambda: answers() == 0, 20)
left = there() - before; assert not left and before <= there(), left
assert open(CONF, newline="").read() == conf, "launch options are not as they were"
rest = [f for f in (os.listdir(ROOT) if os.path.isdir(ROOT) else []) if f != "uninstall.exe"]; assert not rest, rest
shutil.rmtree(T, ignore_errors=True); print("ok removed without a trace\nALL OK")
