"""docs/models/<n>.jpg: every new body beside Dota's, from the camera's side: .venv/bin/python tools/sheet.py [name]"""
import glob, sys
from look import *; from props import *
from PIL import ImageDraw
def small(T, C, box, flat=False):
    if not len(T): return Image.new("RGB", (220, 200), (20, 20, 24))
    a, b = box; mid = (a + b) / 2; r = np.linalg.norm(b - a); yaw = np.radians(35); R = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1]]); return view((T - mid) @ R.T, C * .9, (0, 0), (220, 200), wide=r * 1.12, z0=0, dist=r * 6)[0]
if __name__ == "__main__":
    base, whole = paks(); A = Paint(base, whole); want = sys.argv[1] if len(sys.argv) > 1 else "."; cells = []
    for f in sorted(glob.glob(SHAPES + "*.npz")):
        if not re.search(want, f.split("/")[-1]): continue
        z = np.load(f); path = str(z["model"]) + "_c"; m = Model(next(k.read(path) for k in (base, whole) if path in k)); keys = [k for k in z.files if k[0] == "T"]; sep = "_agg_prop_" in path
        old = {k: before(m.parts[int(k[1:])], A) for k in keys}; groups = [[k] for k in keys][:4] if sep else [keys]
        for g in groups:
            O = np.concatenate([old[k][0][old[k][2] > .4] for k in g]); Oc = np.concatenate([old[k][1][old[k][2] > .4] for k in g]); T = np.concatenate([z[k] for k in g]); C = np.concatenate([z["C" + k[1:]] for k in g])
            if not len(O): continue
            box = O.min((0, 1)), O.max((0, 1)); im = Image.new("RGB", (440, 200)); im.paste(small(O, Oc, box), (0, 0)); im.paste(small(T, C, box), (220, 0)); ImageDraw.Draw(im).text((5, 4), f"{f.split('/')[-1][:-4]} {g[0] if sep else ''}  {len(O)} > {len(T)}", fill=(255, 230, 90)); cells.append(im)
    os.makedirs(HERE + "/docs/models", exist_ok=True)
    for p in range(0, len(cells), 24):
        s = Image.new("RGB", (4 * 444, 6 * 204)); [s.paste(c, (i % 4 * 444, i // 4 * 204)) for i, c in enumerate(cells[p:p + 24])]; s.save(f"{HERE}/docs/models/{p // 24:02d}.jpg", quality=86)
    print(len(cells))
