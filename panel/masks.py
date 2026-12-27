"""Where the thing is on every picture of the skins, for cut() in skins.py. Runs on the maker's computer only (BiRefNet, MIT; torch, transformers, einops, kornia, timm); the result goes along with a release.
masks.py [seconds] = the masks that are missing. It can be stopped at any time and goes on where it was."""
import json, os, signal, sys, time, zlib; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, skins
from PIL import Image
PX, KEEP = 640, 400


def todo():
    """Pictures on a known backdrop: checksum -> name."""
    P = skins.Pics(); P.open(); c = skins.catalog(); want = {}
    for g in (*(h["items"] for h in c["heroes"].values()), *(l for w, l in c["world"].items() if w != "terrain"), *({s: v for s, v in h["slots"].items()} for h in c["heroes"].values())):
        for x in g.values():
            p = skins.picture_of(x["img"]) if x["img"] else ""
            if p in P.pak and "/loading_screens/" not in p: want[str(P.pak.index[p][4])] = p
    return P, want


def save(have, want):
    """Only what the game still shows is kept."""
    at, blob = {}, []; n = 0
    for k in have:
        if k in want: at[k] = [n, len(have[k])]; blob.append(have[k]); n += len(have[k])
    f = skins.Masks.FILE; open(f + ".tmp", "wb").write(json.dumps(at, separators=(",", ":")).encode() + b"\n" + b"".join(blob)); os.replace(f + ".tmp", f); return len(at)


def pack(p):
    assert np.isfinite(p).all()
    v = np.round(np.asarray(Image.fromarray((p * 255).astype(np.uint8)).resize((128, 84), Image.BOX), np.float32) / 17).astype(np.uint8).ravel(); return zlib.compress((v[::2] << 4 | v[1::2]).tobytes(), 9)


def main(limit=1e9):
    end = [time.time() + limit]; signal.signal(signal.SIGTERM, lambda *a: end.__setitem__(0, 0)); P, want = todo(); M = skins.Masks(); have = {}
    if M.at:
        with open(M.FILE, "rb") as f: b = f.read()[M.start:]
        have = {k: b[a:a + n] for k, (a, n) in M.at.items()}
    left = [k for k in want if k not in have]; print(len(want), "pictures,", len(left), "without a mask", flush=True)
    if not left: return
    import torch; from transformers import AutoModelForImageSegmentation
    kind = torch.float32; dev = "cuda" if torch.cuda.is_available() else "cpu"      # half precision gives NaN on a GTX 16xx
    net = AutoModelForImageSegmentation.from_pretrained("ZhengPeng7/BiRefNet", trust_remote_code=True, dtype=kind).to(dev).eval(); mean, std = (torch.tensor(v, device=dev, dtype=kind).view(3, 1, 1) for v in ((.485, .456, .406), (.229, .224, .225)))
    t, n = time.time(), 0
    for k in left:
        if time.time() > end[0]: break
        two = skins.backdrop(skins.texture(P.pak.read(want[k])), P.back)
        if two is None: have[k] = b""; continue      # a scene of its own: no need to look again
        x = np.array(Image.fromarray(two[0].astype(np.uint8)).resize((PX, PX), Image.BICUBIC)); x = torch.from_numpy(x).to(dev).permute(2, 0, 1).to(kind) / 255
        with torch.inference_mode(): have[k] = pack(net(((x - mean) / std)[None])[-1].sigmoid()[0, 0].float().cpu().numpy())
        n += 1
        if n % KEEP == 0: save(have, want)
        if n in (5, 20) or n % 200 == 0: print(n, "of", len(left), round((time.time() - t) / n, 2), "s each", flush=True)
    print("masks", save(have, want), "| made", n, "| bytes", os.path.getsize(skins.Masks.FILE), flush=True)


if __name__ == "__main__": main(*map(float, sys.argv[1:]))
