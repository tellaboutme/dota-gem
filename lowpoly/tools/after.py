"""The new map from the game's camera, with trees and camps: .venv/bin/python tools/after.py out.jpg x,y [x,y ...]"""
import json, sys
from look import *; from props import *
z = np.load(SHARE + "scene.npz"); S, C = z["T"].astype(float), z["C"].astype(float); ents = json.load(open(HERE + "/data/entities.json")); land = np.load(SHARE + "ground.npz"); ims = []
for a in sys.argv[2:]:
    x, y = map(float, a.split(",")); g = (np.abs(S.mean(1)[:, :2] - (x, y)) < (3200, 2600)).all(1); T, c = [S[g]], [C[g]]
    for e in ents:
        f = SHAPES + e["model"].split("/")[-1][:-5] + ".npz"
        if e["model"] and isinstance(e["origin"], list) and abs(e["origin"][0] - x) < 2600 and abs(e["origin"][1] - y) < 2300 and e["lump"] == "default_ents" and os.path.exists(f):
            q = np.load(f); s = np.array(e["scale"] if isinstance(e["scale"], list) else [1, 1, 1], float); r = np.radians(e["angles"][1]) if isinstance(e["angles"], list) else 0; R = np.array([[np.cos(r), -np.sin(r), 0], [np.sin(r), np.cos(r), 0], [0, 0, 1]])
            for k in (["T0"] if "tree" in e["class"] else [k for k in q.files if k[0] == "T"]): T.append(q[k] * s @ R.T + e["origin"]); c.append(q["C" + k[1:]])
    ims.append(view(np.concatenate(T), np.concatenate(c), (x, y), (1200, 675), wide=2500)[0])
s = Image.new("RGB", (2400, 675 * ((len(ims) + 1) // 2))); [s.paste(im, (i % 2 * 1200, i // 2 * 675)) for i, im in enumerate(ims)]; s.resize((1600, s.size[1] * 2 // 3)).save(sys.argv[1], quality=88)
