#!/usr/bin/env python3
"""Merge D2PT's "Role Tier List" hero grids into Dota's hero_grid_config.json.

Only configs whose name starts with "D2PT " are replaced; the user's own grids stay.
Never writes while Dota runs (Steam Cloud / the game would overwrite the file).
Exit 0 = ok or nothing to do, 2 = Dota running (retry later), 1 = error.
"""
import glob, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.request

URL = "https://dota2protracker.com/meta-hero-grids/sync/preset/role-tier-list.json"
UA = "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0"
STATE = os.path.expanduser("~/.local/state/d2pt-grids"); os.makedirs(STATE, exist_ok=True)
MINE = re.compile(r"^D2PT ")

def log(m): print(time.strftime("%F %T"), m, flush=True)

def dota_on():
    if os.name != "nt": return subprocess.run(["pgrep", "-x", "dota2"], capture_output=True).returncode == 0
    return b"dota2.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq dota2.exe"], capture_output=True, creationflags=0x08000000).stdout

def main():
    cfgs = glob.glob(os.path.expanduser("~/.local/share/Steam/userdata/*/570/remote/cfg/hero_grid_config.json"))
    cfgs = [c for c in cfgs if os.path.getmtime(c) == max(map(os.path.getmtime, cfgs))] if cfgs else []
    if not cfgs:      # an account that never made a grid of its own has no such file yet
        dirs = glob.glob(os.path.expanduser("~/.local/share/Steam/userdata/[1-9]*/570/remote/cfg"))
        if not dirs: log("no Dota settings folder"); return 1
        cfgs = [os.path.join(max(dirs, key=os.path.getmtime), "hero_grid_config.json")]
    path = cfgs[0]
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    try: raw = urllib.request.urlopen(req, timeout=30).read()
    except OSError as e: log(f"D2PT does not answer: {e}"); return 1
    new = json.loads(raw)
    assert new.get("configs"), "preset has no configs"
    digest = hashlib.sha256(raw).hexdigest()
    last = os.path.join(STATE, "last.sha")
    cur = {k: v for k, v in new.items() if k != "configs"} | {"configs": []}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f: cur = json.load(f)
    here = any(MINE.match(c["config_name"]) for c in cur["configs"])      # Steam Cloud, or another account, may have brought a file without ours
    if here and os.path.exists(last) and open(last).read() == digest and "--force" not in sys.argv:
        log("preset unchanged"); return 0
    if dota_on() and "--now" not in sys.argv:
        log("Dota is running: will write after it closes"); return 2
    keep = [c for c in cur["configs"] if not MINE.match(c["config_name"])]
    if os.path.exists(path): shutil.copy(path, os.path.join(STATE, f"backup-{time.strftime('%Y%m%d-%H%M%S')}.json"))
    cur["configs"] = new["configs"] + keep
    with open(path + ".tmp", "w", encoding="utf-8") as f: json.dump(cur, f, ensure_ascii=False, indent=2)
    os.replace(path + ".tmp", path)
    with open(last, "w") as f: f.write(digest)
    log(f"wrote {len(new['configs'])} D2PT grids, kept {len(keep)} yours -> {path}")
    return 0

if __name__ == "__main__": sys.exit(main())
