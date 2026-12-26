"""Everything at once, for Gem's switch: .venv/bin/python tools/make.py <out.vpk>. The ground and the list of things are made again only when Dota's map changed. Ends with an error, and writes nothing, when a check fails."""
import hashlib, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build as B, check
from props import *


def stamp(base): return hashlib.sha256(b"1" + b"".join(k.encode() + base.read(k) for k in sorted(base.index) if k.endswith((".vwnod_c", ".vents_c")))).hexdigest()


def run(*lines):
    for p in [subprocess.Popen(["bash", "-c", l], cwd=HERE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True) for l in lines]:
        err = p.communicate()[1]
        if p.returncode: sys.exit("could not read the new map: " + err[-300:])


if __name__ == "__main__":
    base, whole = paks(); f, now = SHARE + "made of", stamp(base); py = sys.executable
    if not (os.path.exists(f) and open(f).read() == now and os.path.exists(SHARE + "ground.npz")): run(f"{py} tools/ground.py", f"{py} tools/inventory.py && {py} tools/table.py && {py} tools/props.py && {py} tools/trees.py")
    land = dict(np.load(SHARE + "ground.npz")); new = B.build(base, whole, land); old, _ = read(base, whole); bad = [q for l in old for q in check.ground(old[l][0], land["T"][land["L"] == l], l)[0]] + check.bodies()[0]
    if bad: sys.exit("the map failed its checks: " + "; ".join(str(q)[:80] for q in bad[:4]))
    skins.pack(new, sys.argv[1]); open(f, "w").write(now)
