"""The LowPoly map. On this computer it is made by ../lowpoly (own models, own ground, own checks). In a release it comes ready, in the folder GEM_LOWPOLY, and is used only with the Dota map it was made from."""
import hashlib, os, shutil, subprocess
HOME = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "lowpoly"); PYTHON = HOME + "/.venv/bin/python"; READY = os.environ.get("GEM_LOWPOLY")
FORMAT = 3                                  # raise it when the look changes: the map is made again


def stamp(base): return hashlib.sha256(b"1" + b"".join(k.encode() + base.read(k) for k in sorted(base.index) if k.endswith((".vwnod_c", ".vents_c")))).hexdigest()      # the same as in ../lowpoly/tools/make.py


def make(out):
    """Writes the files that differ from Dota's own map to the package `out`. A map that fails its checks is not written: an error instead. The service and the installer may do it at the same time: each writes its own file, then puts it in place."""
    import skins
    new = f"{out}.{os.getpid()}"
    if READY:
        with open(READY + "/lowpoly.of") as f: want = f.read()
        if stamp(skins.Pak(skins.GAME + "/dota/maps/dota.vpk")) != want: raise RuntimeError("Valve has changed the map: a new LowPoly map is needed")
        shutil.copyfile(READY + "/lowpoly.vpk", new); return skins.settle(out, new)
    if not os.path.exists(PYTHON): raise RuntimeError("the LowPoly project is not on this computer")
    r = subprocess.run([PYTHON, HOME + "/tools/make.py", new], capture_output=True, text=True, timeout=600, env={**os.environ, "OMP_NUM_THREADS": "1"})
    if r.returncode: raise RuntimeError("LowPoly map: " + (r.stdout + r.stderr).strip()[-250:])
    skins.settle(out, new)
